"""Compare native QA directly against cli.main, with no delegation to Python."""
from contextlib import chdir, redirect_stderr, redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from probraw.cli import main

ROOT = Path(__file__).resolve().parent
TARGET = Path(os.getenv("CARGO_TARGET_DIR", ROOT.parent / "qa-rs" / "target"))
EXAMPLE = (TARGET / "debug/examples" / ("qa.exe" if os.name == "nt" else "qa")).resolve()


def run(executable, args, files):
    with TemporaryDirectory(prefix="probraw-qa-") as tmp, chdir(tmp):
        for name, data in files.items():
            file = Path(name)
            file.parent.mkdir(exist_ok=True, parents=True)
            file.write_bytes(data.encode())
        if executable:
            result = subprocess.run(
                [executable, *args], capture_output=True, timeout=15,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
            )
            channels = result.returncode, result.stdout, result.stderr
        else:
            with redirect_stdout(StringIO(newline=None)) as out, redirect_stderr(StringIO(newline=None)) as err:
                code = main(["compare-qa-reports", *args])
            channels = code, *(s.getvalue().replace("\n", os.linesep).encode() for s in (out, err))
        disk = {p.as_posix(): p.read_bytes() if p.is_file() else None for p in Path(".").rglob("*")}
        return *channels, disk


def variants():
    cases = (ROOT / "cli.jsonl").read_text(encoding="utf-8").splitlines()
    for line in cases:
        case = json.loads(line)
        if case["args"][:1] == ["compare-qa-reports"]:
            yield case["name"], case["args"][1:], case.get("files", {})
    r = ROOT.parent / "qa-rs" / "tests"
    pair = {f"s/{name}.json": (r / f"{name}.json").read_text(encoding="utf8") for name in ("initial", "current")}
    yield "out-first", ["--out", "informes/a/b.json", *pair], pair
    yield "out-inline", [*pair, "--out=abc.json"], pair
    yield "three", [*pair, "s/initial.json", "--out", "z.json"], pair
    yield "missing", [*pair, "dir/not_found.json", "--out=out.json"], pair
    yield "missing-quote", ["file'no.json", "b.json"], {}
    yield "argparse-marker", ["--", "-a.json", "-b.json"], {"-a.json": "{}", "-b.json": "{}"}
    yield "syntax", ["x.json", "y.json"], {"x.json": '{"a": 1}\n{}'}
    yield "non-object", ["x.json", "y.json"], {"x.json": "null"}
    yield "non-array", ["x.json", "y.json"], {"x.json": '{"training_captures": 123}'}
    # Compare CPython float boundary values, status insertion order and escaping.
    files = {}
    for i, value in enumerate((1e-5, -2.523e-5, 1e-6, 1e-7, 1e-4, 1e16, 1e17, -0.0, 1e-300, 4.2, 0.05)):
        files[f"sesión {i}/qa.session.json"] = json.dumps({
            "status": "Cámara 📷\t⚙\u007f", "checks": [{"passed": False, "id": "🚫"}],
            "validation_error_summary": {"mean_delta_e2000": value, "max_delta_e2000": value},
        })
    yield "numbers", [*files, "--out", "decimales.json"], files


if __name__ == "__main__":
    binary = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else EXAMPLE
    native = 0
    for name, args, files in variants():
        reference = run(None, args, files)
        actual = run(binary, args, files)
        for key, expected, observed in zip(("exit", "stdout", "stderr", "files"), reference, actual, strict=True):
            if expected != observed:
                raise AssertionError(f"{name} {key}: {str(expected)[:300]!r} != {str(observed)[:300]!r}")
        native += 1
    print(f"{native} native invocations match Python including file bytes")
    for reason, a, b in (
        ("overflow", '{"validation_error_summary":{"mean_delta_e2000":1e308}}',
         '{"validation_error_summary":{"mean_delta_e2000":-1e308}}'),
        ("integer", '{"validation_capture_quality":{"capture_count":123456789012345678901}}', "{}"),
        ("nonfinite", '{"validation_error_summary":{"mean_delta_e2000":"NaN"}}', "{}"),
    ):
        files = {"base": a, "next": b}
        rc, out, err, after = run(binary, [*files, "--out", "sub/out"], files)
        if (rc, out, err, after) != (125, b"", b"", {k: v.encode() for k, v in files.items()}):
            raise AssertionError(f"{reason} should decline before any output")
    print("3 unsupported numeric cases return before side effects")
