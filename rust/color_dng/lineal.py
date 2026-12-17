"""Comparar el RGB de cámara y la salida ProPhoto lineal de una consola nativa."""

import json
import os
import subprocess
import sys
import tempfile
from dataclasses import replace
from hashlib import sha256
from pathlib import Path

import numpy as np
import tifffile

ROOT = Path.cwd()
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "rust/functional/closure")]
from sensor import make_dng

from probraw.core.models import Recipe
from probraw.core.recipe import save_recipe


def run(base, name):
    cli = Path(os.environ["PROBRAW_NATIVE_CLI"]).resolve(strict=True)
    info = {"cli": sha256(cli.read_bytes()).hexdigest()}
    recipe = Recipe(**json.loads((base / "receta.json").read_bytes()))
    recipe = replace(
        recipe, exposure_compensation=0.0, output_linear=True, tone_curve="linear"
    )
    with tempfile.TemporaryDirectory() as temp:
        d = Path(temp)
        raw = d / "A.dng"
        make_dng(raw)
        spec = d / "receta.json"
        save_recipe(recipe, spec)
        # Supply byte-identical input JSON on both platforms.
        spec.write_bytes(spec.read_bytes().replace(b"\r\n", b"\n"))
        env = dict(
            os.environ,
            PROBRAW_NATIVE_ONLY="1",
            PROBRAW_HOME=str(d / "home"),
            RUST_ANYTHING_FALLBACK_LOG=str(d / "trace"),
        )
        cmd = [
            cli,
            "develop",
            raw,
            "--recipe",
            d / "receta.json",
            "--out",
            d / "prophoto.tiff",
            "--audit-linear",
            d / "sensor.tiff",
        ]
        p = subprocess.run(
            cmd,
            capture_output=True,
            timeout=120,
            check=False,
            env=env,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        assert p.returncode == 0, p.stderr[-250:]
        assert not (d / "trace").exists() or not (d / "trace").stat().st_size
        info["exit"] = p.returncode
        info["input"] = sha256(raw.read_bytes()).hexdigest()
        info["recipe"] = sha256((d / "receta.json").read_bytes()).hexdigest()
        for key in ("sensor", "prophoto"):
            f = d / (key + ".tiff")
            data = tifffile.imread(f)
            assert data.shape == (480, 720, 3) and data.dtype == np.uint16
            np.save(base / name / (key + "_cli.npy"), data, allow_pickle=False)
            info[key] = {
                "tiff": sha256(f.read_bytes()).hexdigest(),
                "rgb": sha256(data.tobytes()).hexdigest(),
            }
    (base / name / "cli.json").write_text(
        json.dumps(info, indent=2) + "\n", encoding="utf8", newline="\n"
    )
    print(name, info["sensor"]["rgb"][:12], info["prophoto"]["rgb"][:12])


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O.")
    run(Path(sys.argv[1]), sys.argv[2])
