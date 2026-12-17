"""Run complete native and Python commands in fresh directories (no GUI or timestamp service)."""

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
IMAGE = "rust/fixtures/images/ramp.tiff"


def trials():
    yield "version", None, ["--ver"]
    yield "root_help", None, ["--h"]
    yield "help", None, ["develop", "--he"]
    yield "ambiguity", None, ["auto-profile-batch", "--p"]
    yield "root_error", None, ["--bad", "raw-info", "missing.nef"]
    yield "no_command", None, ["--bad"]
    yield "separator", None, ["raw-info", "--", "--absent.nef"]
    yield (
        "coordinate",
        None,
        ["detect-chart", "--manual-corners", "1,2", "2,3", "-5,1", "9,1"],
    )
    yield (
        "linear",
        "tiff-linear",
        ["develop", IMAGE, "--rec", "r.yml", "--o", "imagen.tiff", "--a", "audit.tiff"],
    )
    yield (
        "equal_sign",
        "tiff-exposure",
        ["develop", IMAGE, "--rec=r.json", "--ou=imagen.tiff", "--aud=audit.tiff"],
    )
    yield (
        "out_first",
        "tiff-linear",
        ["develop", "--r", "r.yml", "--o", "imagen.tiff", "--", IMAGE],
    )
    yield (
        "multiple",
        "tiff-linear",
        ["develop", "--r", "no.yml", "--rec", "r.yml", IMAGE, "--o", "imagen.tiff"],
    )
    yield (
        "manual",
        None,
        [
            "detect-chart",
            IMAGE,
            "--o",
            "out.json",
            "--m",
            "0,0",
            "23,0",
            "23,15",
            "0,15",
        ],
    )
    yield (
        "qa",
        "qa-unicode",
        ["compare-qa-reports", "a.json", "b.json", "--o", "informe.json"],
    )
    yield (
        "qa_equals",
        "qa-unicode",
        ["compare-qa-reports", "--o=informe.json", "--", "a.json", "b.json"],
    )
    yield (
        "calibration",
        "neutrals-4",
        [
            "build-develop-profile",
            "samples.json",
            "--r",
            "r.json",
            "--o",
            "p.json",
            "--c",
            "cal.json",
        ],
    )
    yield (
        "chart",
        "sample-patch",
        [
            "sample-chart",
            "--d",
            "det.json",
            "--o",
            "samples.json",
            "--ref",
            "ref.json",
            IMAGE,
        ],
    )
    yield (
        "invalid_extra",
        "tiff-linear",
        ["develop", IMAGE, "--r", "r.yml", "--o", "imagen.tiff", "--unexpected"],
    )
    yield (
        "syntax_before_write",
        None,
        ["check-amaze", "--o", "unwanted.json", "--unknown"],
    )
    yield "missing_required", "tiff-linear", ["develop", IMAGE, "--o", "unwanted.tiff"]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def snapshot(folder):
    return {
        f.relative_to(folder).as_posix(): sha(f)
        for f in folder.rglob("*")
        if f.is_file()
    }


def run(folder, cmd, args, fixture):
    work = folder / "work"
    image = work / IMAGE
    image.parent.mkdir(parents=True)
    image.write_bytes((FIXTURES / "images/ramp.tiff").read_bytes())
    for name, value in fixture.get("files", {}).items():
        target = work / name
        assert target.resolve().is_relative_to(work)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(value, encoding="utf-8", newline="\n")
    before = snapshot(work)
    env = dict(
        os.environ,
        PROBRAW_HOME=str(folder / "home"),
        PROBRAW_SETTINGS_DIR=str(folder / "settings"),
        PROBRAW_NATIVE_ONLY="1",
        RUST_ANYTHING_FALLBACK_LOG=str(folder / "events"),
        COLUMNS="80",
        ICC_DETERMINISTIC="1",
        OPENBLAS_NUM_THREADS="1",
        OMP_NUM_THREADS="1",
    )
    proc = subprocess.run(
        [*cmd, *args],
        cwd=work,
        env=env,
        capture_output=True,
        timeout=60,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    after = snapshot(work)
    assert all(after.get(k) == v for k, v in before.items())
    if len(cmd) == 1:
        assert not (folder / "events").read_bytes()
    return dict(
        exit=proc.returncode,
        stdout=hashlib.sha256(proc.stdout).hexdigest(),
        stderr=hashlib.sha256(proc.stderr).hexdigest(),
        outputs={k: v for k, v in after.items() if k not in before},
    )


def main(folder):
    folder.mkdir(parents=True, exist_ok=False)
    cli = Path(os.environ["PROBRAW_NATIVE_CLI"]).resolve(strict=True)
    records = dict(
        platform=sys.platform,
        python=sys.version.split()[0],
        cli_sha256=sha(cli),
        tests={},
    )
    fixtures = {
        r["name"]: r
        for r in map(
            json.loads,
            (FIXTURES / "cli.jsonl").read_text(encoding="utf-8").splitlines(),
        )
    }
    changed = 0
    for name, fixture, args in trials():
        row = {"args": args}
        for key, cmd in [
            ("python", [sys.executable, "-m", "probraw"]),
            ("rust", [cli]),
        ]:
            with tempfile.TemporaryDirectory(dir=folder) as temp:
                row[key] = run(
                    Path(temp), cmd, args, fixtures[fixture] if fixture else {}
                )
        records["tests"][name] = row
        keys = [key for key, v in row["rust"].items() if v != row["python"][key]]
        changed += bool(keys)
        print(
            name,
            row["python"]["exit"],
            row["rust"]["exit"],
            list(row["rust"]["outputs"]),
            keys,
            flush=True,
        )
        (folder / "processes.json").write_text(
            json.dumps(records, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
            newline="\n",
        )
    assert sha(cli) == records["cli_sha256"]
    print(len(records["tests"]), "process pairs", changed, "different")
    return int(bool(changed))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Sin -O")
    raise SystemExit(main(Path(sys.argv[1]).resolve()))
