"""Compare status, both streams and every output byte against probraw.cli."""
from __future__ import annotations

from contextlib import chdir, redirect_stdout, redirect_stderr
from copy import deepcopy
from difflib import unified_diff
from io import StringIO
import json
import os
from pathlib import Path
import random
import subprocess
import tempfile

from calibration_inputs import ROOT, scenarios


CRATE = ROOT / "rust/app"
EXE = CRATE / "target/release" / ("probraw-local.exe" if os.name == "nt" else "probraw-local")


def cases():
    for name, data, base in scenarios():
        if name == "neutrals-0":
            template = deepcopy(data)
        yield name, data, base, "cal.json"
        if name in {"base", "dim", "short"}:
            yield f"{name}-yaml", data, base, "subdir/cal.YML"
    rng = random.Random(81552)
    for i in range(100):
        data = deepcopy(template)
        data["chart_name"] = "carta de prueba áéíóú"
        for patch in data["samples"]:
            patch["measured_rgb"] = [rng.uniform(0.025, 0.67) for _ in range(3)]
            patch["reference_lab"][0] = rng.uniform(29.5, 95.0)
        base = {"wb_multipliers": [rng.uniform(0.55, 1.5) for _ in range(4)],
                "exposure_compensation": rng.uniform(-2.0, 1.0)}
        yield f"generated-{i}", data, base, "cal.yml" if i % 2 else "cal.json"


def main():
    os.environ["ICC_DETERMINISTIC"] = "1"
    from probraw.cli import main as original

    subprocess.run(["cargo", "build", "--locked", "--release", "--bin", "probraw-local"],
                   cwd=CRATE, check=True)
    total = files = errors = failed = 0
    for name, data, base, out in cases():
        total += 1
        args = ["--recipe", "r.json", "--out", "profile.json", "--calibrated-recipe", out]
        args.insert(len(args) if name == "neutral-options-first" else 0, "samples.json")
        with tempfile.TemporaryDirectory(prefix="calibration-") as tmp:
            results = []
            for label in ["python", "native"]:
                dest = Path(tmp) / label
                dest.mkdir()
                with chdir(dest):
                    Path("samples.json").write_text(json.dumps(data), encoding="utf-8")
                    Path("r.json").write_text(json.dumps(base), encoding="utf-8")
                    if label == "python":
                        stdout = StringIO(newline=os.linesep)
                        stderr = StringIO(newline=os.linesep)
                        with redirect_stdout(stdout), redirect_stderr(stderr):
                            code = original(["build-develop-profile", *args])
                        streams = (code, stdout.getvalue().encode(), stderr.getvalue().encode())
                    else:
                        log = Path(tmp) / "fallback.log"
                        env = dict(os.environ, RUST_ANYTHING_FALLBACK_LOG=str(log))
                        native = subprocess.run([EXE, "build-develop-profile", *args],
                                                env=env, capture_output=True)
                        if not log.is_file() or log.read_bytes():
                            raise AssertionError(f"native path not taken: {name}")
                        streams = (native.returncode, native.stdout, native.stderr)
                    outputs = {p: p.read_bytes() for p in Path(".").rglob("*")
                               if p.is_file() and p.name not in {"samples.json", "r.json"}}
                    results.append((streams, outputs))
            files += len(results[0][1])
            errors += results[0][0][0] != 0
            if results[0] != results[1]:
                failed += 1
                if failed <= 4:
                    print(name, "different return, stream or file")
                    print("".join(unified_diff(*(
                        value[0][1].decode().splitlines(True) for value in results
                    ), n=0))[:500])
                    print([value[0][2][:120] for value in results])
                    print([p for p, b in results[0][1].items() if b != results[1][1].get(p)])
    print(f"{total} cases, {errors} error cases, {files} files, {failed} differences")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
