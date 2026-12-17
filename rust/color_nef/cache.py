"""Verify old cache isolation, reference outputs and AMaZE on one Windows NEF."""

import argparse
import json
import os
from dataclasses import replace
from pathlib import Path
import shutil
import subprocess
import tempfile

from lineal import RUST, SOURCE, launch, load_recipe, save_recipe
from probraw.raw.pipeline import develop_standard_linear_array, render_recipe_output_array, write_tiff16


def hashes(folder):
    return {p.name: launch.sha(p) for p in folder.rglob("*") if p.is_file()}


def run(old, dest):
    assert os.name == "nt" and not dest.exists()
    recipe = load_recipe(RUST.parent / "testdata/recipes/scientific_recipe.yml")
    path = RUST.parent / "testdata/raw/batch/AMG_20190709_TRASIEGO_0004.NEF"
    assert launch.sha(path) == SOURCE
    record = dict(old=launch.sha(old), cli=launch.sha(launch.CLI), source=SOURCE)
    with tempfile.TemporaryDirectory(dir=dest.parent) as folder:
        tmp = Path(folder)
        source = tmp / "Cámara.NEF"
        shutil.copyfile(path, source)
        env = dict(os.environ, PROBRAW_NATIVE_ONLY="1", PROBRAW_HOME=str(tmp / "home"),
                   RUST_ANYTHING_FALLBACK_LOG=str(tmp / "fallback"))
        store = tmp / "cache"

        def native(tag, settings, program=launch.CLI):
            output = tmp / (tag + ".tiff")
            spec = tmp / (tag + ".json")
            save_recipe(settings, spec)
            command = [program, "develop", source, "--recipe", spec, "--out", output]
            if settings.use_cache:
                command.extend(["--cache-dir", store])
            proc = subprocess.run(
                command, capture_output=True, timeout=360, env=env, check=False,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
            assert proc.returncode == 0, (tag, proc.returncode, proc.stderr[:150])
            record[tag] = launch.sha(output)
            print(tag, record[tag][:16], flush=True)
            return record[tag]

        pro = replace(recipe, output_space="prophoto_rgb", use_cache=True)
        broken = native("old_color", pro, old)
        earlier = hashes(store)
        assert earlier
        fixed = native("corrected", pro)
        after = hashes(store)
        assert earlier.items() < after.items()
        assert broken != fixed
        assert native("warm", pro) == fixed and after == hashes(store)
        record["cache"] = [len(earlier), len(after), len(hashes(store))]
        for name in ("srgb", "adobe_rgb"):
            settings = replace(recipe, output_space=name)
            linear = develop_standard_linear_array(source, settings)
            ref = tmp / ("ref-" + name + ".tiff")
            write_tiff16(ref, render_recipe_output_array(linear, settings))
            del linear
            record["ref_" + name] = launch.sha(ref)
            assert native(name, settings) == record["ref_" + name] != broken

        amaze = replace(recipe, demosaic_algorithm="amaze")
        camera = native("amaze_camera", amaze)
        assert camera == native("amaze_previous", amaze, old)
        assert native("amaze_prophoto", replace(amaze, output_space="prophoto_rgb")) not in (
            camera, fixed, broken
        )
        assert launch.sha(path) == launch.sha(source) == SOURCE
        assert not (tmp / "fallback").exists() or not (tmp / "fallback").stat().st_size
    with dest.open("x", encoding="utf8", newline="\n") as f:
        json.dump(record, f, indent=2)
        f.write("\n")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Sin -O")
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("baseline", type=Path)
    ap.add_argument("dest", type=Path)
    args = ap.parse_args()
    run(args.baseline.resolve(strict=True), args.dest.resolve())
