"""Exercise each command's help and every required or value-taking option."""
from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
import os
from pathlib import Path
import subprocess
import tempfile

from probraw.cli import build_parser

ROOT = Path(__file__).resolve().parents[2]
BIN = Path(os.getenv("PROBRAW_NATIVE_CLI", ROOT / "rust/app/target/debug" /
                     ("probraw-local.exe" if os.name == "nt" else "probraw-local"))).resolve()


def inputs():
    parser = build_parser()
    for name, child in parser._subparsers._group_actions[0].choices.items():
        yield [name, "-h"]
        yield [name, "--help"]
        if any(a.required for a in child._actions):
            yield [name]
        yield [name, "--not-a-probraw-option"]
        for action in child._actions:
            if not action.option_strings or action.dest == "help":
                continue
            flag = action.option_strings[0]
            if action.nargs == 0:
                yield [name, flag + "=1"]
            else:
                yield [name, flag]
                if action.choices or action.type in (int, float):
                    yield [name, flag, "inválido"]
                if action.nargs == 4:
                    yield [name, flag, "a,b", "0,1", "1,1", "1,0"]


def main():
    os.environ["COLUMNS"] = "80"
    parser = build_parser()
    failures = []
    with tempfile.TemporaryDirectory(prefix="probraw-cli-") as directory:
        for count, args in enumerate(inputs(), 1):
            out, err = StringIO(), StringIO()
            with redirect_stdout(out), redirect_stderr(err):
                try:
                    parser.parse_args(args)
                except SystemExit as ex:
                    status = ex.code
                else:
                    raise AssertionError(f"Review valid invocation {args}")
            actual = subprocess.run([BIN, *args], capture_output=True, cwd=directory, timeout=20,
                                    env=dict(os.environ, PROBRAW_NATIVE_ONLY="1", PROBRAW_HOME=directory),
                                    creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
            expected = (status, out.getvalue().replace("\n", os.linesep).encode(),
                        err.getvalue().replace("\n", os.linesep).encode())
            if expected != (actual.returncode, actual.stdout, actual.stderr):
                failures.append((args, status, actual.returncode))
        assert not list(Path(directory).iterdir())
    print("Exact argument diagnostics and help:", count-len(failures), "/", count)
    if failures:
        raise SystemExit(str(failures[:8]))


if __name__ == "__main__":
    main()
