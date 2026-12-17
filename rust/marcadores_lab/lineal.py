"""Compute the patch medians on the full-resolution camera and ProPhoto TIFFs."""

import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import tifffile

RECIPE = {
    "white_balance_mode": "camera_metadata",
    "output_space": "prophoto_rgb",
    "output_linear": True,
    "tone_curve": "linear",
    "profiling_mode": False,
}
NEF = "6fcf5d4079368f7a2ac1c4c9b7638b524bcfe83c8209a2a91d3afed5d12e8cc7"


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def patches(image):
    result = []
    for x, y, r in [(4144, 2760, 8), (2144, 1760, 2), (6144, 3560, 0)]:
        tile = image[y - r : y + r + 1, x - r : x + r + 1]
        assert tile.shape == (2 * r + 1, 2 * r + 1, 3)
        rgb16 = np.median(tile, axis=(0, 1)).astype(np.uint16)
        result.append(
            {
                "x": x,
                "y": y,
                "count": tile.shape[0] * tile.shape[1],
                "rgb16": rgb16.tolist(),
                "rgb": (rgb16.astype(np.float32) / 65535).tolist(),
            }
        )
    return result


def measure(cli, raw):
    assert sha(raw) == NEF
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        recipe = root / "receta.json"
        recipe.write_text(json.dumps(RECIPE), encoding="ascii")
        audit = root / "camara.tiff"
        out = root / "lineal.tiff"
        trace = root / "delegations"
        env = {
            k: v
            for k, v in os.environ.items()
            if not k.startswith(("PROBRAW_", "PYTHON", "ICC_", "RUST_ANYTHING_"))
        }
        env.update(
            PROBRAW_HOME=tmp,
            PROBRAW_SETTINGS_DIR=tmp,
            HOME=tmp,
            USERPROFILE=tmp,
            ICC_DETERMINISTIC="1",
            PROBRAW_NATIVE_ONLY="1",
            RUST_ANYTHING_FALLBACK_LOG=str(trace),
        )
        p = subprocess.run(
            [
                cli,
                "develop",
                raw,
                "--recipe",
                recipe,
                "--out",
                out,
                "--audit-linear",
                audit,
            ],
            cwd=root,
            env=env,
            capture_output=True,
            check=False,
            timeout=180,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        assert p.returncode == 0 and (not trace.exists() or not trace.stat().st_size), (
            p.stderr[-380:]
        )
        assert sha(raw) == NEF
        native = collect(out, audit)
        import rawpy

        from probraw.core.recipe import load_recipe
        from probraw.raw.pipeline import develop_controlled

        ref, cam = root / "beta.tiff", root / "original.tiff"
        # Mirror the GUI's recipe with the original implementation as a separate control.
        develop_controlled(raw, load_recipe(recipe), ref, cam)
        assert sha(raw) == NEF
        return {
            "source": NEF,
            "recipe": RECIPE,
            "cli": sha(cli),
            "rust": native,
            "beta": collect(ref, cam),
            "libraw": list(rawpy.libraw_version),
            "rawpy": rawpy.__version__,
        }


def collect(out, audit):
    def read(path):
        image = tifffile.imread(path)
        assert image.shape == (5520, 8288, 3) and image.dtype == np.uint16
        return {"sha256": sha(path), "patches": patches(image)}

    return {"prophoto": read(out), "camera": read(audit)}


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 4:
        raise SystemExit("CLI ORIGINAL SALIDA")
    cli, nef, dest = (Path(v).resolve() for v in sys.argv[1:])
    result = measure(cli, nef)
    with dest.open("x", encoding="utf8", newline="\n") as f:
        json.dump(result, f, indent=2)
        f.write("\n")
    for engine in ["beta", "rust"]:
        for space, frame in result[engine].items():
            print(
                engine, space, frame["sha256"], [p["rgb16"] for p in frame["patches"]]
            )
