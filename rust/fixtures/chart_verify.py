"""Compare the native direct CLI and the actual Python commands byte for byte.

cargo build --manifest-path rust/chart-rs/Cargo.toml --example chart
python rust/fixtures/chart_verify.py
"""

from __future__ import annotations

import contextlib
import io
import json
import os
from pathlib import Path
import random
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
EXE = ROOT / "rust/chart-rs/target/debug/examples" / ("chart.exe" if os.name == "nt" else "chart")
os.environ.update(ICC_DETERMINISTIC="1", ICC_ENABLE_ROTATION="0")

from probraw.cli import main as cli


def native(args):
    result = subprocess.run(
        [EXE, *args], capture_output=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)
    )
    return result.returncode, result.stdout, result.stderr


def check(name, args, files=None):
    for fname, text in (files or {}).items():
        Path(fname).write_text(text, encoding="utf8")
    out = Path(args[args.index("--out") + 1])
    if out.exists():
        out.unlink()
    stdout, stderr = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
        code = cli(args)
    encode = lambda stream: stream.getvalue().replace("\n", os.linesep).encode("utf8")
    expected = [code, encode(stdout), encode(stderr), out.read_bytes() if out.exists() else None]
    if out.exists():
        out.unlink()
    actual = [*native(args), out.read_bytes() if out.exists() else None]
    if actual != expected:
        print(name, "expected", code, expected[2], "actual", actual[0], actual[2])
        for e, a in zip(expected[1:], actual[1:]):
            if e != a and e and a:
                i = next((i for i, (x, y) in enumerate(zip(e, a)) if x != y), min(len(e), len(a)))
                print("byte", i, e[max(i-25,0):i+80], a[max(i-25,0):i+80])
        raise AssertionError(name)
    print(f"{name}  code={code}, {len(actual[1])} bytes stdout")
    return code


def verify():
    ramp = Path("rust/fixtures/images/ramp.tiff")
    ramp.parent.mkdir(parents=True)
    shutil.copy(ROOT / ramp, ramp)
    cases = {c["name"]: c for c in map(json.loads, (ROOT / "rust/fixtures/cli.jsonl").read_text(encoding="utf8").splitlines())}
    for name in ("manual-chart", "tiff-manual-chart", "manual-it8", "sample-patch", "sample-reject-illuminant"):
        case = cases[name]
        check(name, case["args"], case.get("files"))

    sample = cases["sample-patch"]
    payload = json.loads(sample["files"]["ref.json"])
    for key, value in (("observer","10"),("chart_name","ColorChecker"),("patches",[]),
                       ("patches", [{"patch_id":"P01","reference_lab":[110,0,-161]}]),
                       ("patches", payload["patches"]*2)):
        assert check(f"invalid-{key}", sample["args"], {"ref.json": json.dumps({**payload, key:value})}) == 2
    check("unreadable-detection", [s if s!="det.json" else "missing.json" for s in sample["args"]])
    check("missing-with-prefix", [s if s!="det.json" else "./missing.json" for s in sample["args"]])
    for trim in [-0.0, 0.0000098123478, 0.01234567, 0.35]:
        assert check(f"trim-{trim}",sample["args"]+["--recipe","trim.json"],
                     {"ref.json":json.dumps({**payload,"illuminant":"\x1cD50\x1e","observer":"\x1f2 deg "}),
                      "trim.json": json.dumps({"sampling_trim_percent":trim})})==0

    # Exercise both slopes and half-pixel rounding on the entire ramp.
    rng=random.Random(20261214)
    detection_payload=json.loads(sample["files"]["det.json"])
    patch=detection_payload["patches"][0]
    patches=[]
    for _ in range(512):
        area=[{"x":x+rng.randrange(11)/2,"y":y+rng.randrange(7)/2}
              for x,y in [(0,0),(18,0),(18,12),(0,12)]]
        patches.append({**patch,"sample_region":area})
    assert check("convex512",sample["args"],
                 {**sample["files"],"det.json":json.dumps({**detection_payload,"patches":patches})})==0
    board = str(ROOT / "testdata/charts/synthetic_colorchecker.tiff")
    reference = str(ROOT / "testdata/references/colorchecker24_colorchecker2005_d50.json")
    recipe = str(ROOT / "testdata/recipes/scientific_recipe.yml")
    detection = ["detect-chart",board,"--out","board.json","--manual-corners","720,480","720,0","0,0","0,480"]
    assert check("board-shuffled", detection)==0
    sampling = ["sample-chart",board,"--detection","board.json","--reference",reference,"--out","board-sample.json"]
    assert check("board-trimmed", sampling)==0
    assert check("board-bundled", [s if s!=reference else "colorchecker2005_d50.json" for s in sampling])==0
    assert check("board-recipe", sampling+["--recipe", recipe])==0
    assert check("board-median", sampling+["--recipe", "median.json"],
                 {"median.json": json.dumps({"sampling_strategy":"median","sampling_reject_saturated":False})})==0
    assert check("board-one-reference", [s if s!=reference else "ref.json" for s in sampling],sample["files"])==0

    sentinel = Path("board.json").read_bytes()
    for args in [detection[:4],detection+["--preview","preview.png"],detection[:-1]+["7,480"]]:
        assert native(args)==(125,b"",b"")
        assert Path("board.json").read_bytes()==sentinel and not Path("preview.png").exists()
    print("3 unsupported calls delegated without writes")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp, contextlib.chdir(tmp):
        verify()

