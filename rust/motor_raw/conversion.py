"""Independent check of the linear conversion, using unconverted camera samples."""

import ctypes as c
import hashlib
import json
import os
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
import tifffile

from probraw.core.recipe import load_recipe, save_recipe

RUST = Path(__file__).resolve().parents[1]
RAW = RUST.parent / "testdata/raw/batch/AMG_20190709_TRASIEGO_0004.NEF"
SOURCE = "6fcf5d4079368f7a2ac1c4c9b7638b524bcfe83c8209a2a91d3afed5d12e8cc7"
CLI = Path(os.environ["PROBRAW_NATIVE_CLI"]).resolve()
SPEC = RUST.parent / "testdata/recipes/scientific_recipe.yml"
# LibRaw-0.18.7/internal/dcraw_common.cpp, convert_to_rgb, output_color 1,2,4.
# Source archive SHA-256 48df2d804a15596ee1c3ec35a88ab51a4f81526582ca9a88981cfdb3f2128e85.
OUTPUTS = {
    "prophoto_rgb": [
        [0.529317, 0.330092, 0.140588],
        [0.098368, 0.873465, 0.028169],
        [0.016879, 0.117663, 0.865457],
    ],
    "srgb": np.eye(3).tolist(),
    "adobe_rgb": [[0.715146, 0.284856, 0], [0, 1, 0], [0, 0.041166, 0.958839]],
}


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def calibration(path):
    # Read only the camera metadata. Neither the ProbRAW C++ adapter nor
    # LibRaw's postprocess is used to compute the expected linear pixels.
    folder = CLI.parent / "native/raw_color"
    dll = folder / "raw_r.dll"
    assert (
        sha(dll) == "a3fd9dbe6a86d4e069e897026242b8e1abb5636d7ba651612a9631c92022053d"
    )
    assert (
        sha(folder / "vcomp140.dll")
        == "55aba23cdcd6484fbb06f4155b8ca75adfce7a881f10afd0c49457165e677164"
    )
    lib = c.CDLL(str(dll), winmode=0x900)

    def symbol(name, result, *args):
        func = getattr(lib, "libraw_" + name)
        func.argtypes = args
        func.restype = result
        return func

    assert symbol("versionNumber", c.c_int)() == 0x1602
    p = c.c_void_p
    init = symbol("init", p, c.c_uint)
    close = symbol("close", None, p)
    get = symbol("get_rgb_cam", c.c_float, p, c.c_int, c.c_int)
    handle = init(0)
    assert handle
    try:
        assert symbol("open_wfile", c.c_int, p, c.c_wchar_p)(handle, str(path)) == 0
        matrix = np.asarray(
            [[get(handle, i, j) for j in range(4)] for i in range(3)], dtype=np.float32
        )
        assert np.all(matrix[:, 3] == 0) and np.linalg.matrix_rank(matrix) == 3
        return matrix[:, :3]
    finally:
        close(handle)


def run(exe, args, folder):
    fallback = folder / "fallback"
    env = dict(
        os.environ,
        PROBRAW_NATIVE_ONLY="1",
        PROBRAW_HOME=str(folder / "home"),
        RUST_ANYTHING_FALLBACK_LOG=str(fallback),
    )
    proc = subprocess.run(
        [exe, *args],
        env=env,
        capture_output=True,
        check=False,
        timeout=360,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    assert not fallback.exists() or not fallback.stat().st_size
    assert proc.returncode == 0, (proc.returncode, proc.stderr[:180])
    return json.loads(proc.stdout)


def conversion(camera, output, matrix, space):
    # The legacy implementation accumulates the coefficient products in a
    # float destination after each double product, then applies it to the
    # 16-bit RGB using single-precision multiplication and summation.
    weights = np.asarray(OUTPUTS[space], dtype=np.float64)
    transform = np.zeros((3, 3), dtype=np.float32)
    for channel in range(3):
        transform[:, :] = (
            transform + weights[:, channel, None] * matrix[None, channel, :]
        )
    assert output.shape == camera.shape and camera.dtype == output.dtype == np.uint16
    changed = peak = 0
    expected_hash = hashlib.sha256()
    for i in range(0, len(camera), 64):
        rgb = camera[i : i + 64].astype(np.float32)
        values = np.zeros_like(rgb)
        for channel in range(3):
            values += rgb[:, :, channel, None] * transform[:, channel]
        wanted = np.clip(values, 0, 65535).astype(np.uint16)
        expected_hash.update(wanted)
        diff = np.abs(wanted.astype(np.int32) - output[i : i + 64])
        changed += int(np.count_nonzero(diff))
        peak = max(peak, int(diff.max()))
    return {
        "different": changed,
        "max": peak,
        "expected": expected_hash.hexdigest(),
        "actual": hashlib.sha256(np.ascontiguousarray(output)).hexdigest(),
        "samples": camera.size,
    }


def exercise(dest, method="amaze"):
    assert sha(RAW) == SOURCE
    dest.mkdir(parents=True)
    matrix = calibration(RAW)
    report = {
        "cli": sha(CLI),
        "source": SOURCE,
        "rgb_cam": matrix.tolist(),
        "method": method,
    }
    recipe = replace(load_recipe(SPEC), demosaic_algorithm=method, use_cache=False)
    for space in OUTPUTS:
        spec = dest / (space + ".json")
        save_recipe(replace(recipe, output_space=space), spec)
        out = dest / (space + ".tiff")
        audit = dest / "camera.tiff"
        args = ["develop", RAW, "--recipe", spec, "--out", out]
        if not audit.exists():
            args += ["--audit-linear", audit]
        record = run(CLI, args, dest)
        if "camera" not in report:
            report["camera"] = sha(audit)
            camera = tifffile.imread(audit)
            report["shape"] = list(camera.shape)
            print("source", report["camera"], camera.shape, flush=True)
        values = conversion(camera, tifffile.imread(out), matrix, space)
        values["tiff"] = sha(out)
        values["trace"] = record["develop"].get("libraw_execution")
        report[space] = values
        print(
            space, values["different"], values["max"], values["actual"][:18], flush=True
        )
        (dest / "conversion.json").write_text(
            json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n"
        )
    assert sha(RAW) == SOURCE
    return report


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Sin -O")
    value = exercise(Path(sys.argv[1]), *sys.argv[2:])
    if any(value[k]["different"] for k in OUTPUTS):
        raise SystemExit(1)
