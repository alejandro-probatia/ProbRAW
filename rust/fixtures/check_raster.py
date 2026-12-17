"""Check native raster output against the installed reference, including multiple strips."""
from pathlib import Path
import subprocess
import sys
import tempfile
import numpy as np
import tifffile
from probraw.core.models import Recipe
from probraw.core.utils import write_tiff16, _quantize_float_to_uint16_tiled
from probraw.raw.pipeline import render_recipe_output_array

ROOT = Path(__file__).resolve().parents[1]
CORE = ROOT / "core-rs"


def main():
    subprocess.run(["cargo", "build", "--locked", "--example", "raster"], check=True, cwd=CORE)
    probe = CORE / "target/debug/examples" / ("raster.exe" if sys.platform == "win32" else "raster")
    generators = [
        np.arange(65536 * 3, dtype=np.uint16).reshape(256, 256, 3),
        np.random.default_rng(421).integers(0, 65536, size=(423, 721, 3), dtype=np.uint16),
        np.zeros((301, 150, 3), dtype=np.uint16),
    ]
    failures = []
    for data in generators:
        with tempfile.TemporaryDirectory(prefix="probraw-native-") as work:
            folder = Path(work)
            source = data.astype(np.float32) / np.float32(65535)
            profile = b"ICC sample\0" * 23
            write_tiff16(folder/"input.tif", source, icc_profile=profile)
            subprocess.run([probe, folder], check=True)
            for codec in ("none", "zip", "lzw", "zstd"):
                target = folder/"expected.tif"
                write_tiff16(target, source, icc_profile=profile, compression=codec)
                actual = folder/f"rs-{codec}.tif"
                exact = target.read_bytes() == actual.read_bytes()
                diff = np.count_nonzero(tifffile.imread(actual) != data)
                print(data.shape, codec, "exact bytes", exact, "changed samples", diff)
                if not exact or diff:
                    failures.append((data.shape, codec))
            for name, curve, ev in [("srgb","srgb",0.5),("gamma","gamma:2.2",0.),("ev","linear",-1.25)]:
                expected = _quantize_float_to_uint16_tiled(render_recipe_output_array(
                    source, Recipe(tone_curve=curve, exposure_compensation=ev)))
                actual = np.fromfile(folder/f"{name}.bin", dtype="<u2").reshape(expected.shape)
                err = np.abs(expected.astype(np.int32) - actual.astype(np.int32))
                print(data.shape, name, "changed samples", np.count_nonzero(err), "max error", err.max())
                if err.any():
                    failures.append((data.shape, name))
    if failures:
        raise SystemExit(f"Strict comparison failed: {failures}")


if __name__ == "__main__":
    main()
