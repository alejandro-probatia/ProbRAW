import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

from PIL import Image, features

root = Path.cwd()
tmp = Path(sys.argv[1])
tmp.mkdir(parents=True)
env = dict(
    os.environ,
    PYTHONPATH=str(root / "src"),
    PYTHONDONTWRITEBYTECODE="1",
    PYTHONUTF8="1",
    PROBRAW_HOME=str(tmp / "app"),
    PROBRAW_SETTINGS_DIR=str(tmp / "settings"),
    PROBRAW_NATIVE_ONLY="1",
    QT_QPA_PLATFORM="offscreen",
    ICC_DETERMINISTIC="1",
    ICC_ENABLE_ROTATION="0",
    OPENBLAS_NUM_THREADS="1",
)
for k in ("RUST_ANYTHING_MODE", "RUST_ANYTHING_FALLBACK_LOG"):
    env.pop(k, None)
print("jpeg", features.version_feature("libjpeg_turbo"), flush=True)
rows = {}
for kind in ("python", "rust"):
    base = tmp / kind
    base.mkdir()
    (base / "in").mkdir()
    f = "in/carta.JPG"
    Image.open(root / "testdata/charts/synthetic_colorchecker.tiff").convert(
        "RGB"
    ).save(base / f, quality=95, subsampling=0)
    (base / "s.json").write_text(
        json.dumps(
            {"output_space": "srgb", "output_linear": False, "tone_curve": "srgb"}
        )
    )
    (base / "r.json").write_text("{}")
    (base / "bad.jpg").write_bytes(b"image invalid bytes")
    (base / "roi.json").write_text(
        json.dumps(
            {
                "display_roi": [7, 9, 65, 58],
                "display_dimensions": [720, 480],
                "padding": 4,
            }
        )
    )
    launch = (
        [sys.executable, "-m", "probraw.cli"]
        if kind == "python"
        else [env["PROBRAW_NATIVE_CLI"]]
    )
    rows[kind] = {}
    for name, args in [
        (
            "individual",
            [
                "develop",
                f,
                "--recipe",
                "r.json",
                "--out",
                "out.tif",
                "--audit-linear",
                "lin.tiff",
            ],
        ),
        ("invalido", ["develop", "bad.jpg", "--recipe", "r.json", "--out", "bad.tif"]),
        (
            "lote",
            [
                "batch-develop",
                "in",
                "--recipe",
                "s.json",
                "--out",
                "lote",
                "--workers",
                "1",
                "--no-c2pa",
            ],
        ),
        (
            "carta",
            [
                "detect-chart",
                f,
                "--out",
                "chart.json",
                "--preview",
                "overlay.png",
                "--manual-corners",
                "0,0",
                "719,0",
                "719,479",
                "0,479",
            ],
        ),
        ("raw-info", ["raw-info", f]),
    ]:
        result = subprocess.run(
            launch + args,
            env=env,
            cwd=base,
            capture_output=True,
            check=False,
            timeout=60,
        )
        print(
            kind,
            name,
            result.returncode,
            result.stderr[-124:],
            len(result.stdout),
            flush=True,
        )
        rows[kind][name] = [
            result.returncode,
            hashlib.sha256(result.stdout).hexdigest(),
            hashlib.sha256(result.stderr).hexdigest(),
        ]
    if kind == "rust":
        dest = base / "desktop"
        dest.mkdir()
        result = subprocess.run(
            [
                env["PROBRAW_NATIVE_GUI"],
                "--check-offscreen",
                base / f,
                root / "testdata/recipes/scientific_recipe.yml",
                dest,
            ],
            env=env,
            cwd=base,
            capture_output=True,
            check=False,
            timeout=60,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        print(
            kind,
            "desktop",
            result.returncode,
            result.stderr[-150:],
            len(result.stdout),
            flush=True,
        )
        rows[kind]["desktop"] = [result.returncode]
(tmp / "record.json").write_text(json.dumps(rows, indent=2))
