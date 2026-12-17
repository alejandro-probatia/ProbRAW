"""Differential projection tests for the full Rust CLI and real OpenCV/NumPy."""

from contextlib import chdir, redirect_stdout
from io import StringIO
import os
from pathlib import Path
import random
import shutil
import tempfile

import chart_verify as baseline


ROOT = baseline.ROOT
CLI = Path(os.getenv("PROBRAW_NATIVE_CLI", ROOT / "rust/app/target/debug" /
                     ("probraw-local.exe" if os.name == "nt" else "probraw-local"))).resolve()


def cases():
    rng = random.Random(20261214)
    for chart in ("colorchecker24", "it8"):
        yield chart, ["20,10", "670,10", "670,435", "20,435"]
        yield chart, ["0,480", "707,39", "720,401", "13,0"]
        yield chart, ["0,0", "720,0", "720,480", "7,480"]
        yield chart, ["32.5,24", "619.125,33", "613.25,345", "5,365"]
        for i in range(256):
            scale = (1, 4, 20, 0.05)[(i // 2) % 4]
            box = [(30, 25), (520, 25), (520, 360), (30, 360)]
            pts = []
            for x, y in box:
                a = (x + rng.random() * 105) * scale
                b = (y + rng.random() * 83) * scale
                pts.append(f"{a:.0f},{b:.0f}" if i % 2 else f"{a!r},{b!r}")
            rng.shuffle(pts)
            yield chart, pts


def verify():
    # A private copy allows other tests to rebuild the CLI on Windows.
    baseline.EXE = Path.cwd() / CLI.name
    shutil.copyfile(CLI, baseline.EXE)
    baseline.EXE.chmod(0o700)
    os.environ.update(PROBRAW_NATIVE_ONLY="1", RUST_ANYTHING_FALLBACK_LOG="fallback.log")
    ramp = str(ROOT / "rust/fixtures/images/ramp.tiff")
    destination = Path("result.json")
    command = ["detect-chart", ramp, "--out", str(destination)]
    for i, (chart, points) in enumerate(cases(), 1):
        args = [*command, "--chart-type", chart, "--manual-corners", *points]
        with redirect_stdout(StringIO()) as log:
            try:
                assert baseline.check(str(i), args) == 0
            except AssertionError as error:
                raise AssertionError((chart, points, log.getvalue())) from error
        if i % 50 == 0:
            print(i, "exact")
    print(i, "complete manual detections exact, including homographies, polygons and sample regions")
    assert Path("fallback.log").read_bytes() == b""
    sentinel = destination.read_bytes()
    for points in (["0,0"] * 4, ["10,10", "10,10", "20,20", "30,30"]):
        code, stdout, stderr = baseline.native([*command, "--manual-corners", *points])
        assert code == 125 and stdout == b"" and stderr.startswith(b"ProbRAW:")
        assert destination.read_bytes() == sentinel
    print("Two degenerate cases delegated before writes")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp, chdir(tmp):
        verify()
