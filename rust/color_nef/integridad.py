"""Check the extracted Windows executable with and without its calibration reader."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from lineal import RUST, SOURCE, launch, load_recipe, replace, save_recipe


def check(pkg, destination):
    assert os.name == "nt" and not destination.exists()
    source = RUST.parent / "testdata/raw/batch/AMG_20190709_TRASIEGO_0004.NEF"
    assert launch.sha(source) == SOURCE
    recipe = replace(
        load_recipe(RUST.parent / "testdata/recipes/scientific_recipe.yml"),
        output_space="prophoto_rgb",
    )
    exe = pkg / "probraw.exe"
    result = {"cli": launch.sha(exe), "source": SOURCE}
    with tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
        run = Path(tmp)
        local = run / "Paquete á"
        missing = run / "Parcial"
        shutil.copytree(pkg, local)
        shutil.copytree(pkg, missing, ignore=shutil.ignore_patterns("raw_color"))
        assert not (missing / "native/raw_color").exists()
        path = run / "Cámara.NEF"
        shutil.copyfile(source, path)
        spec = run / "ajustes.json"
        save_recipe(recipe, spec)
        for folder, label in [(local, "ok"), (missing, "missing")]:
            assert launch.sha(folder / exe.name) == result["cli"]
            env = dict(
                os.environ, PROBRAW_NATIVE_ONLY="1", PROBRAW_HOME=str(run / "home"),
                PATH=os.pathsep.join([os.environ["WINDIR"], os.environ["WINDIR"] + "/System32"]),
                RUST_ANYTHING_FALLBACK_LOG=str(run / "trace")
            )
            output = run / (label + ".tiff")
            proc = subprocess.run(
                [folder / exe.name, "develop", path, "--recipe", spec, "--out", output],
                env=env, cwd=run, capture_output=True, timeout=180,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
            result[label] = dict(exit=proc.returncode, tiff=launch.sha(output) if output.exists() else None)
            print(label, result[label], flush=True)
            assert proc.returncode == (0 if label == "ok" else 125), proc.stderr[:180]
            assert output.exists() == (label == "ok")
        assert launch.sha(source) == launch.sha(path) == SOURCE
        assert not (run / "trace").exists() or not (run / "trace").stat().st_size
    with destination.open("x", encoding="utf8", newline="\n") as f:
        json.dump(result, f, indent=2)
        f.write("\n")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Sin -O")
    check(Path(sys.argv[1]).resolve(strict=True), Path(sys.argv[2]).resolve())
