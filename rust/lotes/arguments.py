"""Differential checks of the ProbRAW command grammar against the Python parser."""

import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def sha(data):
    return hashlib.sha256(data).hexdigest()


def cases(root):
    for line in [
        "",
        "--",
        "-v",
        "--h",
        "--help",
        "-h",
        "--help=x",
        "--version",
        "--ver",
        "--version=x",
        "--v=x",
        "--unknown",
        "--unknown --help",
        "--unknown --version",
        "--unknown raw-info",
        "--unknown raw-info absent",
        "--unknown cmd",
        "--unknown raw-info --help",
        "-hxyz",
        "-h=foo",
        "-h=",
        "-hvv",
        "-hh",
        "-- -h",
        "raw-info --",
        "raw-info -- abc def",
        "raw-info -- é ñ",
        "raw-info --input",
        "check-amaze -- --help",
        "check-amaze --",
        "mtf-roi-worker one",
        "compare-qa-reports --",
        "auto-profile-batch --workers -1e2",
        "auto-profile-batch --workers -1",
        "auto-profile-batch --profile-artifacts=x --pr",
        "auto-profile-batch --help --pr",
        "auto-profile-batch --min-confidence -.3",
        "develop --o --h",
        "develop --help --o",
        "detect-chart --manual-corners=1",
        "detect-chart --manual-corners bad 2,3 4,5 6,7",
        "detect-chart --manual-corners bad --help",
        "detect-chart --manual-corners 1,2 2,3 -5,1 9,1",
        "batch-develop --workers 2 --workers invalid",
        "batch-develop --workers -1.0",
        "batch-develop --workers 2__3",
        "tune-performance --mode invalid --help",
        "develop --reci=x --o=z --unknown x",
        "--unknown raw-info absent --extra",
        "--unknown -- raw-info",
        "-- -v",
        "-bogus --unknown",
        "bad-command",
        "unknown --help",
        "check-amaze --he=foo",
        "check-amaze -hfoo",
        "raw-info --help=",
        "auto-profile-batch --=foo",
    ]:
        yield line.split()
    for name, p in root._subparsers._group_actions[0].choices.items():
        for flag in [
            [],
            ["--he"],
            ["--help"],
            ["--help=bad"],
            ["--unknown"],
            ["--extra", "--help"],
            ["--", "--extra", "one", "two"],
        ]:
            yield [name, *flag]
        options = [a for a in p._actions if a.option_strings and a.dest != "help"]
        prefixes = set()
        for a in options:
            f = a.option_strings[0]
            if a.nargs != 0:
                yield [name, f]
                yield [name, f, "--help"]
            if a.nargs == 0 or a.choices or a.type:
                yield [name, f + "=unrecognized"]
            for i in range(3, len(f)):
                abbr = f[:i]
                matches = [
                    x.option_strings[0]
                    for x in options
                    if x.option_strings[0].startswith(abbr)
                ]
                if len(matches) > 1:
                    if tuple(matches) not in prefixes:
                        yield [name, abbr]
                        yield [name, abbr + "=a"]
                        yield [name, "--help", abbr]
                        prefixes.add(tuple(matches))
                else:
                    yield [name, abbr] if a.nargs != 0 else [name, abbr + "=a"]
                    break


def reference(root, args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            root.parse_args(args)
        except SystemExit as exc:
            return dict(
                exit=exc.code,
                stdout=sha(out.getvalue().replace("\n", os.linesep).encode()),
                stderr=sha(err.getvalue().replace("\n", os.linesep).encode()),
            )
    # Never execute business operations when building the diagnostic matrix.
    return None


def matrix(root):
    for argv in cases(root):
        yield 80, argv
    for width in (20, 54, 79, 81, 120, 1000):
        for name in (None, *root._subparsers._group_actions[0].choices):
            start = [name] if name else []
            yield width, [*start, "--help"]
            yield width, [*start, "--desconocido"]


def main(folder):
    folder.mkdir(parents=True, exist_ok=False)
    cli = Path(os.environ["PROBRAW_NATIVE_CLI"]).resolve(strict=True)
    records = dict(
        platform=sys.platform,
        python=sys.version.split()[0],
        cli_sha256=sha(cli.read_bytes()),
        tests=[],
    )
    with tempfile.TemporaryDirectory(dir=folder) as temp:
        t = Path(temp)
        os.environ.update(
            PROBRAW_HOME=str(t / "home"),
            PROBRAW_SETTINGS_DIR=str(t / "settings"),
            PROBRAW_NATIVE_ONLY="1",
            COLUMNS="80",
            RUST_ANYTHING_FALLBACK_LOG=str(t / "events"),
        )
        from probraw.cli import build_parser

        root = build_parser()
        seen = set()
        for width, argv in matrix(root):
            signature = (width, *argv)
            if signature in seen:
                continue
            seen.add(signature)
            os.environ["COLUMNS"] = str(width)
            ref = reference(root, argv)
            if ref is None:
                continue
            result = subprocess.run(
                [cli, *argv], capture_output=True, timeout=10, cwd=t
            )
            actual = dict(
                exit=result.returncode,
                stdout=sha(result.stdout),
                stderr=sha(result.stderr),
            )
            records["tests"].append(
                dict(columns=width, args=argv, python=ref, rust=actual)
            )
        assert not (t / "events").read_bytes()
    assert sha(cli.read_bytes()) == records["cli_sha256"]
    (folder / "arguments.json").write_text(
        json.dumps(records, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    diffs = [row for row in records["tests"] if row["python"] != row["rust"]]
    print(
        "commands",
        len(root._subparsers._group_actions[0].choices),
        "cases",
        len(records["tests"]),
        "differences",
        len(diffs),
        "125",
        sum(row["rust"]["exit"] == 125 for row in records["tests"]),
    )
    for row in diffs[:10]:
        print(row["columns"], row["args"], row["python"]["exit"], row["rust"]["exit"])
    return int(bool(diffs))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Sin -O")
    raise SystemExit(main(Path(sys.argv[1]).resolve()))
