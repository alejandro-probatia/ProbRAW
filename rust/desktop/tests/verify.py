"""Differential test of the Widgets editor. No visible windows or user settings."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
import os
import shutil
import subprocess
import sys
import tempfile

import numpy as np
from PIL import Image

DESKTOP = Path(__file__).resolve().parents[1]
ROOT = DESKTOP.parents[1]
TARGET = Path(os.getenv("CARGO_TARGET_DIR", DESKTOP / "target")).resolve()
EXT = ".exe" if os.name == "nt" else ""
EXE = Path(os.getenv("PROBRAW_NATIVE_GUI", TARGET / "debug" / f"probraw-desktop{EXT}"))
CLI = Path(os.getenv("PROBRAW_NATIVE_CLI", ROOT / "rust/app/target/debug" / f"probraw-local{EXT}"))
sys.path.insert(0, str(ROOT / "src"))

from probraw.core.recipe import load_recipe, save_recipe
from probraw.core.utils import read_image, write_tiff16
from probraw.display_color import rgb_float_to_u8
from probraw.raw.pipeline import develop_controlled, develop_scene_linear_array, render_recipe_output_array


def gui_env(directory):
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen", PROBRAW_SETTINGS_DIR=str(directory),
               PROBRAW_HOME=str(directory / "home"),
               PROBRAW_PERFORMANCE_CONFIG=str(directory / "performance.json"),
               XDG_CONFIG_HOME=str(directory / "config"), XDG_CACHE_HOME=str(directory / "cache"),
               ICC_ENABLE_ROTATION="0", TEMP=str(directory), TMP=str(directory), TMPDIR=str(directory),
               PROBRAW_NATIVE_CLI=str(CLI.resolve()), PROBRAW_NATIVE_ONLY="1", ICC_DETERMINISTIC="1")
    env["PATH"] = os.pathsep.join(
        d for d in env["PATH"].split(os.pathsep) if d and not shutil.which("python", path=d)
    )
    assert not shutil.which("python", path=env["PATH"])
    return env


def verify(name, image, directory, *, balance=False):
    recipe = ROOT / "testdata/recipes/scientific_recipe.yml"
    snapshot = image.read_bytes()
    env = gui_env(directory)
    result = subprocess.run(
        [EXE, "--check-balance-offscreen" if balance else "--check-offscreen", image, recipe, directory],
        timeout=300 if balance else 180,
        cwd=directory, env=env, capture_output=True,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    if result.returncode:
        raise RuntimeError((result.returncode, result.stderr))
    assert image.read_bytes() == snapshot
    settings = replace(load_recipe(recipe), exposure_compensation=-1.25, tone_curve="srgb")
    if balance:
        settings = replace(settings, wb_multipliers=[1.25, 1.0, 1.5, 1.0])
    save_recipe(settings, directory / "esperada.json")
    original = develop_scene_linear_array(image, settings)
    rendered = render_recipe_output_array(original, settings)
    develop_controlled(image, settings, directory / "esperada.tiff")
    expected = {
        "original.rgb": rgb_float_to_u8(original).tobytes(),
        "ajustada.rgb": rgb_float_to_u8(rendered).tobytes(),
        "ajustes.json": (directory / "esperada.json").read_bytes(),
        "resultado.tiff": (directory / "esperada.tiff").read_bytes(),
    }
    errors = []
    for filename, data in expected.items():
        content = (directory / filename).read_bytes()
        if content != data:
            n=min(len(content),len(data))
            count = int(np.count_nonzero(np.frombuffer(content,np.uint8,n)!=np.frombuffer(data,np.uint8,n))) + abs(len(content)-len(data))
            errors.append(f"{filename} differs in {count}/{len(data)} bytes")
    print(name, original.shape, errors or "all 4 files matched byte for byte")
    return len(errors)


def main():
    errors = 0
    inputs = [("ramp",ROOT / "rust/fixtures/images/ramp.tiff"),
              ("synthetic",ROOT / "testdata/charts/synthetic_colorchecker.tiff"),
              ("odd-width",None)]
    if "--nef" in sys.argv:
        inputs.append(("nef",ROOT / "testdata/raw/batch/AMG_20190709_TRASIEGO_0004.NEF"))
    inputs.extend([("png",None),("zip",None),("lzw",None),("zstd",None)])
    for name, source in inputs:
        with tempfile.TemporaryDirectory(dir=TARGET) as temp:
            folder = Path(temp)
            if source is None:
                source = folder / "carta de prueba ñ.tiff"
                pixels = read_image(inputs[0][1])[:15,:23,:]
                if name=="png":
                    source = source.with_suffix(".png")
                    Image.fromarray((pixels*255).astype(np.uint8)).save(source)
                else:
                    write_tiff16(source,pixels,compression=None if name=="odd-width" else name)
            errors += verify(name, source, folder)
    if "--balance" in sys.argv:
        for name, source in inputs:
            if name in {"ramp", "nef"}:
                with tempfile.TemporaryDirectory(dir=TARGET) as temp:
                    errors += verify(name+"-wb", source, Path(temp), balance=True)
    return int(errors > 0)


if __name__ == "__main__":
    raise SystemExit(main())

