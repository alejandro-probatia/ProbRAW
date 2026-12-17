"""Diagnóstico adicional de la diferencia RGB observada en el control de geometría."""

import hashlib
import json
import sys
import tempfile
from pathlib import Path

import numpy as np
import tifffile

ROOT = Path.cwd()
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "rust/functional/closure")]
from sensor import make_dng

from probraw.core.models import Recipe
from probraw.raw import pipeline as pp


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def run(output, system, control_version):
    import rawpy

    base = ROOT / "rust/recorte/results"
    control = read(base / system / "casos/nuevointerior100/resultado.json")
    dest = output / ("referencia" if control_version else system)
    dest.mkdir(parents=True, exist_ok=True)
    params = read(output / "receta.json")
    recipe = Recipe(**params)
    assert (
        params["exposure_compensation"] == -0.25
        and params["demosaic_algorithm"] == "dcb"
    )
    checks = {
        "rawpy": rawpy.__version__,
        "libraw": list(rawpy.libraw_version),
        "numpy": np.__version__,
        "hashes": {},
    }

    def stage(key, array):
        checks["hashes"][key] = digest(array.tobytes())
        np.save(dest / (key + ".npy"), array, allow_pickle=False)

    with tempfile.TemporaryDirectory() as tmp:
        dng = Path(tmp) / "muestra.dng"
        make_dng(dng)
        checks["dng"] = digest(dng.read_bytes())
        assert checks["dng"] == control["originals"]["01_ORG/01_Muestra.dng"]
        for label, space in (("sensor", "camera_raw"), ("prophoto", "prophoto_rgb")):
            kwargs = pp._build_libraw_postprocess_kwargs(
                recipe, half_size=False, output_color_space=space
            )
            with pp.open_rawpy(dng, unpack=True) as raw:
                if label == "sensor":
                    stage("mosaic", raw.raw_image_visible.copy())
                    checks["camera_whitebalance"] = list(raw.camera_whitebalance)
                developed = raw.postprocess(**kwargs)
                stage(label, developed)
            if label == "prophoto":
                linear = pp.develop_standard_linear_array(dng, recipe)
                stage("linear", linear)
                stage("exposure", linear * (2.0**recipe.exposure_compensation))
                result = pp.render_recipe_output_array(linear, recipe)
                stage("gamma", result)
                expected = tifffile.imread(
                    base / "tiff" / (control["outputs"]["entera"]["tiff"] + ".tiff")
                )
                # The fixture sets the exposure in the recipe before gamma and an
                # independent brightness adjustment on the desktop after gamma.
                adjusted = result * np.float32(2.0**-0.25)
                stage("brightness", adjusted)
                saved = np.rint(adjusted * 65535).astype(np.uint16)
                stage("rounded", saved)
                stage("tiff", expected)
                diff = np.abs(saved.astype(np.int32) - expected)
                checks["different_saved"] = int(np.any(diff != 0, axis=2).sum())
                checks["max_saved"] = int(diff.max())
    (dest / "control.json").write_text(
        json.dumps(checks, indent=2) + "\n", encoding="utf8"
    )
    print(system, checks["libraw"], checks["different_saved"], checks["max_saved"])


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O.")
    assert sys.argv[2] in ("windows", "linux")
    run(Path(sys.argv[1]), sys.argv[2], len(sys.argv) > 3)
