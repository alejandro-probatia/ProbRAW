"""Use the original beta to check the unconverted camera-space audit."""

import json
import sys
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

import rawpy
from conversion import RAW, SOURCE, SPEC, sha

from probraw.core.recipe import load_recipe
from probraw.raw.pipeline import develop_controlled


def compare(dest):
    assert sha(RAW) == SOURCE
    recipe = replace(load_recipe(SPEC), demosaic_algorithm="amaze", use_cache=False)
    with TemporaryDirectory(dir=dest.parent) as tmp:
        original = Path(tmp) / "beta.tiff"
        develop_controlled(RAW, recipe, original)
        camera = dest / "camera.tiff"
        report = {
            "source": SOURCE,
            "rawpy": rawpy.__version__,
            "libraw": list(rawpy.libraw_version),
            "camera": sha(camera),
            "python": sha(original),
            "size": original.stat().st_size,
        }
        print(report)
        assert report["camera"] == report["python"] and sha(RAW) == SOURCE
        with (dest / "beta.json").open("x", encoding="utf-8", newline="\n") as file:
            json.dump(report, file, indent=2)
            file.write("\n")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Sin -O")
    compare(Path(sys.argv[1]).resolve())
