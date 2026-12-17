"""Compare the full export-cgats CLI with Python at the same observed UTC time."""
from __future__ import annotations

from contextlib import chdir, redirect_stdout, redirect_stderr
from datetime import datetime, timezone
from difflib import unified_diff
from io import StringIO
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
from unittest.mock import patch

os.environ["ICC_DETERMINISTIC"] = "1"
from probraw.cli import main as original
from probraw.profile import builder
from cgats_inputs import ROOT, scenarios


CRATE = ROOT / "rust/app"
EXE = CRATE / "target/release" / ("probraw-local.exe" if os.name == "nt" else "probraw-local")


def cases():
    for i, (name, data) in enumerate(scenarios()):
        output = "./prueba áé/ejemplo.ti3"
        args = ["samples.json", "--out", output]
        if i % 3 == 1:
            args = ["--out", output, "samples.json"]
        elif i % 3 == 2:
            args = ["samples.json", f"--out={output}"]
        yield name, data, args, Path(output)
        if name == "colorimetry":
            reduced = dict(data)
            del reduced["strategy"]
            yield "default-strategy", reduced, args, Path(output)
    fixture = (ROOT / "rust/fixtures/cli.jsonl").read_text(encoding="utf-8")
    for line in fixture.splitlines():
        case = json.loads(line)
        if case["name"] == "no-lab-reference":
            yield case["name"], json.loads(case["files"]["samples.json"]), case["args"][1:], Path("export.ti3")


def main():
    subprocess.run(["cargo", "build", "--locked", "--release", "--bin", "probraw-local"],
                   cwd=CRATE, check=True)
    compare(EXE)


def compare(executable):
    total = errors = files = failed = 0
    for name, dataset, args, dest in cases():
        total += 1
        with tempfile.TemporaryDirectory(prefix="cgats-") as tmp:
            native = Path(tmp) / "native"
            python = Path(tmp) / "python"
            log = Path(tmp) / "fallback.log"
            for folder in (native, python):
                folder.mkdir()
                (folder / "samples.json").write_text(json.dumps(dataset), encoding="utf-8")
            before = datetime.now(timezone.utc)
            proc = subprocess.run([executable, "export-cgats", *args], cwd=native, capture_output=True,
                                  env=dict(os.environ, RUST_ANYTHING_FALLBACK_LOG=str(log)))
            after = datetime.now(timezone.utc)
            if not log.exists() or log.read_bytes():
                raise AssertionError(f"native path not taken: {name}")
            stamp = before
            if proc.returncode == 0:
                text = (native / dest).read_bytes().decode("ascii")
                raw = re.search(r'^CREATED "(.+?)"\r?$', text, flags=re.M)[1]
                stamp = datetime.fromisoformat(raw)
                if not before <= stamp <= after or raw != stamp.astimezone(timezone.utc).isoformat():
                    raise AssertionError(f"CREATED is not the UTC export time: {raw}")
                files += 1
            else:
                errors += 1

            class Clock:
                @staticmethod
                def now(tz=None):
                    return stamp.astimezone(tz)

            stdout = StringIO(newline=os.linesep)
            stderr = StringIO(newline=os.linesep)
            with chdir(python), patch.object(builder, "datetime", Clock):
                with redirect_stdout(stdout), redirect_stderr(stderr):
                    status = original(["export-cgats", *args])

            def outputs(folder):
                return {p.relative_to(folder): p.read_bytes() if p.is_file() else None
                        for p in folder.rglob("*")}

            expected = status, stdout.getvalue().encode(), stderr.getvalue().encode(), outputs(python)
            actual = proc.returncode, proc.stdout, proc.stderr, outputs(native)
            if expected != actual:
                failed += 1
                print(name, expected[:3], actual[:3])
                print("".join(unified_diff(*(
                    result[3].get(dest, b"").decode().splitlines(True) for result in [expected, actual]
                ), n=0))[:600])
    print(f"{total} cases, {errors} errors, {files} complete TI3 files, {failed} differences")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
