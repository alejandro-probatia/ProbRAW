"""Compara el NPZ completo que usa el análisis de nitidez a resolución nativa."""

import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
from casos import ROOT, dump, sha

SOURCE = ROOT / "testdata/raw/batch/AMG_20190709_TRASIEGO_0004.NEF"
CASES = {
    "sensor": None,
    "lineal": {"exposure_compensation": -1.25, "wb_multipliers": [1.25, 1.0, 1.5, 1.0]},
    "correccion": {
        "libraw_chromatic_aberration_red": 1.001,
        "libraw_chromatic_aberration_blue": 0.999,
        "false_color_suppression_steps": 1,
    },
    "srgb": {
        "output_linear": False,
        "output_space": "srgb",
        "tone_curve": "srgb",
        "exposure_compensation": 0.5,
    },
    "gamma": {"tone_curve": "gamma:2.2", "output_linear": False},
}


def diff(a, b):
    with (
        np.load(a, allow_pickle=False) as left,
        np.load(b, allow_pickle=False) as right,
    ):
        la, rb = left["image"], right["image"]
        return {
            "shape": list(la.shape),
            "meta": left["meta"].tobytes() == right["meta"].tobytes(),
            "different": int(np.count_nonzero(la.view("u4") != rb.view("u4"))),
            "max": float(np.abs(la - rb).max()),
        }


def run():
    target = Path(sys.argv[1]).resolve()
    target.mkdir(parents=True)
    cli = Path(os.environ["PROBRAW_NATIVE_CLI"]).resolve(strict=True)
    env = dict(
        os.environ,
        PYTHONPATH=str(ROOT / "src"),
        PYTHONDONTWRITEBYTECODE="1",
        PYTHONUTF8="1",
        PROBRAW_HOME=str(target / "app"),
        PROBRAW_SETTINGS_DIR=str(target / "settings"),
        PROBRAW_NATIVE_ONLY="1",
        QT_QPA_PLATFORM="offscreen",
        ICC_DETERMINISTIC="1",
        ICC_ENABLE_ROTATION="0",
        OPENBLAS_NUM_THREADS="1",
    )
    for k in tuple(env):
        if k.startswith("RUST_ANYTHING_"):
            env.pop(k, None)
    data = {
        "cli": sha(cli.read_bytes()),
        "input": sha(SOURCE.read_bytes()),
        "tests": {},
    }
    for name, recipe in CASES.items():
        req = target / (name + ".json")
        dump(
            req,
            {
                "path": str(SOURCE),
                "source_key": "medición-α",
                "display_dimensions": [1381, 920],
                "display_roi": [527, 487, 50, 37],
                "padding": 4,
                "recipe": recipe,
            },
        )
        if len(sys.argv) > 2:
            prev = Path(sys.argv[2]).resolve()
            if (prev / (name + ".json")).read_bytes() != req.read_bytes():
                raise ValueError("Solicitud distinta")
        pair = data["tests"][name] = {}
        for kind, launch in [
            ("python", [sys.executable, "-m", "probraw.cli"]),
            ("rust", [cli]),
        ]:
            path = target / (kind + "-" + name + ".npz")
            if kind == "python" and len(sys.argv) > 2:
                path.write_bytes((prev / path.name).read_bytes())
                pair[kind] = json.loads((prev / "result.json").read_bytes())["tests"][
                    name
                ][kind]
                if pair[kind]["npz"] != sha(path.read_bytes()):
                    raise ValueError("NPZ antiguo modificado")
                continue
            result = subprocess.run(
                launch + ["mtf-roi-worker", req, path],
                env=env,
                cwd=target,
                capture_output=True,
                check=False,
                timeout=240,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            pair[kind] = {
                "code": result.returncode,
                "stdout": sha(result.stdout),
                "stderr": sha(result.stderr),
                "npz": sha(path.read_bytes()) if path.exists() else None,
            }
            if result.returncode:
                print(kind, name, result.returncode, result.stderr[-150:], flush=True)
        if pair["python"]["npz"] and pair["rust"]["npz"]:
            pair["comparison"] = diff(
                target / ("python-" + name + ".npz"), target / ("rust-" + name + ".npz")
            )
        print(name, pair["python"] == pair["rust"], pair.get("comparison"), flush=True)
        dump(target / "result.json", data)
    if data["input"] != sha(SOURCE.read_bytes()):
        raise ValueError("Original modificado")
    return int(
        any(
            p["python"]["code"] != 0 or p["python"] != p["rust"]
            for p in data["tests"].values()
        )
    )


if __name__ == "__main__":
    raise SystemExit(run())
