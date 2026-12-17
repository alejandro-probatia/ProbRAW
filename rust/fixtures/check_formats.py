"""Exercise decoding through the native CLI, including compressed TIFF round trips."""
from contextlib import chdir, redirect_stdout, redirect_stderr
from io import StringIO
import os
from pathlib import Path
import subprocess
import tempfile

import numpy as np
from PIL import Image
import tifffile
from probraw.cli import main as oracle

ROOT = Path(__file__).resolve().parents[2]
CLI = Path(os.getenv("PROBRAW_NATIVE_CLI", ROOT / "rust/app/target/debug" /
                     ("probraw-local.exe" if os.name == "nt" else "probraw-local"))).resolve()


def images():
    rng = np.random.default_rng(1297)
    for dtype in ["uint8", "uint16", "float32"]:
        for channels in [1, 3, 4]:
            size = (31, 93) + (() if channels == 1 else (channels,))
            array = (rng.uniform(-0.25, 1.25, size).astype(dtype) if dtype == "float32" else
                     rng.integers(0, np.iinfo(dtype).max + 1, size, dtype=dtype))
            for codec in [None, "deflate", "lzw", "zstd"]:
                dest = Path(f"entrada ñ {dtype}-{channels}-{codec}.tif")
                tifffile.imwrite(dest, array, rowsperstrip=8, compression=codec, metadata=None,
                                 photometric="minisblack" if channels == 1 else "rgb")
                yield dest
    for mode in ["L", "LA", "RGB", "RGBA", "P", "1"]:
        dest = Path(f"imagen-{mode}.png")
        data = Image.fromarray(rng.integers(0, 256, (38, 49, 3), dtype="uint8")).convert(mode)
        data.save(dest)
        yield dest


def check(path):
    src = path.read_bytes()
    args = ["develop", str(path), "--recipe", "r.json", "--out", "out.tif", "--audit-linear", "audit.tif"]
    out, err = StringIO(), StringIO()
    targets = [Path("out.tif"), Path("audit.tif")]
    with redirect_stdout(out), redirect_stderr(err):
        assert oracle(args) == 0, err.getvalue()
    expected = [p.read_bytes() for p in targets]
    for p in targets:
        p.unlink()
    native = subprocess.run([CLI, *args], capture_output=True, timeout=40,
                            env=dict(os.environ, PROBRAW_NATIVE_ONLY="1"),
                            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
    assert path.read_bytes() == src
    if native.returncode == 125:
        assert not any(p.exists() for p in targets)
        return False
    assert native.returncode == 0 and not native.stderr, (path, native.stderr)
    assert native.stdout == out.getvalue().replace("\n", os.linesep).encode(), path
    for p, ref in zip(targets, expected, strict=True):
        assert p.read_bytes() == ref, (path, p)
        p.unlink()
    return True


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="probraw-formats-") as root, chdir(root):
        os.environ.update(ICC_DETERMINISTIC="1", PROBRAW_HOME=str(Path.cwd()))
        Path("r.json").write_text('{"tone_curve":"srgb","exposure_compensation":-1.25}')
        samples = list(images())
        failed = [p.name for p in samples if not check(p)]
        print("Native decoding and exact exports:", len(samples)-len(failed), "/",len(samples))
        if failed:
            raise SystemExit(f"Unhandled formats: {failed[:4]}")
