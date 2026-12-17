"""Trace cross-platform drift upstream of the ICC tag, with a fixed linear recipe."""

import hashlib
import json
import os
import subprocess
import sys
import tempfile
from dataclasses import replace
from pathlib import Path

import numpy as np
import rawpy
import tifffile
from probraw.core.recipe import load_recipe, save_recipe
from probraw.raw.pipeline import develop_controlled

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "reducida"))
from medir import RUST, SOURCE, launch


def pixels(a):
    assert a.dtype == np.uint16
    return [list(a.shape), hashlib.sha256(np.ascontiguousarray(a)).hexdigest()]


def trace(dest):
    assert not dest.exists()
    root = RUST.parent
    source = root / "testdata/raw/batch/AMG_20190709_TRASIEGO_0004.NEF"
    spec = root / "testdata/recipes/scientific_recipe.yml"
    assert launch.sha(source) == SOURCE
    item = dict(source=SOURCE, spec=launch.sha(spec), cli=launch.sha(launch.CLI),
                rawpy=rawpy.__version__, libraw=list(rawpy.libraw_version))
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        work = Path(tmp)
        raw = work / "A.NEF"
        raw.write_bytes(source.read_bytes())
        with rawpy.imread(str(raw)) as frame:
            item["mosaic"] = pixels(frame.raw_image_visible)
            matrix = frame.rgb_xyz_matrix
            item["rank"] = int(np.linalg.matrix_rank(matrix))
            item["empty"] = not bool(np.any(matrix))
        recipe = replace(load_recipe(spec), output_space="prophoto_rgb")
        save_recipe(recipe, work / "linear.json")
        item["recipe"] = launch.sha(work / "linear.json")
        develop_controlled(raw, recipe, work / "ref.tiff", work / "raw.tiff")
        env = dict(os.environ, PROBRAW_NATIVE_ONLY="1", PROBRAW_HOME=str(work / "home"),
                   RUST_ANYTHING_FALLBACK_LOG=str(work / "fallback"))
        process = subprocess.run(
            [launch.CLI, "develop", raw, "--recipe", work / "linear.json",
             "--out", work / "out.tiff", "--audit-linear", work / "audit.tiff"],
            capture_output=True, check=False, timeout=200, env=env,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        assert process.returncode == 0, process.stderr[-300:]
        assert not (work / "fallback").exists() or not (work / "fallback").stat().st_size
        for key, ref, rust in [("camera", "raw", "audit"), ("prophoto", "ref", "out")]:
            a = work / (ref + ".tiff")
            b = work / (rust + ".tiff")
            entry = {"python": launch.sha(a), "rust": launch.sha(b)}
            print(key,entry["python"][:14],entry["rust"][:14], flush=True)
            assert entry["python"] == entry["rust"]
            with tifffile.TiffFile(b) as data:
                assert 34675 not in data.pages[0].tags
                entry["rgb"] = pixels(data.pages[0].asarray())
            item[key] = entry
        assert launch.sha(source) == launch.sha(raw) == SOURCE
    print(item["libraw"], item["mosaic"][0], item["mosaic"][1][:12],
          item["camera"]["rgb"][1][:12], item["prophoto"]["rgb"][1][:12])
    with dest.open("x", encoding="utf8", newline="\n") as f:
        json.dump(item, f, indent=2)
        f.write("\n")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Sin -O")
    trace(Path(sys.argv[1]).resolve())
