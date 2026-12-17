"""Compare live MTF actions and panel sizes with disposable input photographs."""

import argparse
import json
import os
import sys
import tempfile
from pathlib import Path

import numpy as np
import tifffile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from monitor import ejecutar as launch

from probraw.session import create_session

A = "Borde.tiff"
B = "Otra.tiff"
ORG = "01_ORG/" + A
PRE = b"existing file\x00"
CSV = "02_DRV/ensayo.csv"


def step(label, button=None, **args):
    if button is not None:
        args["button"] = button
    return {"label": label, **args}


def cases():
    first = [
        step("abrir", photo=A),
        step("real", actual=True, pitch=4.0),
        step("elegir", 0),
        step("medir", drag=True),
    ]
    return {
        "mapeo": [*first, step("copiar", 4)],
        "panel": [
            step("inicio"),
            step("archivo", photo=A),
            *(
                step("ancho" + str(w), width=w)
                for w in [280, 370, 480, 660, 930, 371, 281]
            ),
        ],
        "medida": [
            step("sinroi", 1),
            step("sinauto", 2),
            step("sincopia", 4),
            step("sincsv", 5),
            step("limpio", 6),
            *first,
            step("recalcular", 1),
            step("copiar", 4),
            step("exportar", 5, path=CSV),
            step("lsf", tab=1),
            step("mtf", tab=2),
            step("ca", tab=3),
            step("metricas", tab=4),
            step("contexto", tab=5),
            step("ampliar", 3),
            step("esf", tab=0),
            step("optimizar", 2),
            step("optima", 4),
            step("ajustar", edit={"ca_red": -11, "noise_luma": 16, "noise_color": 12}),
            step("editar", 4),
            step("datos", 5, path="02_DRV/edición ñ.csv"),
            step("borrar", 6),
            step("final", 5),
        ],
        "destino": [
            *first,
            step("cancelar", 5),
            step("rechazar", 5, path="02_DRV/existe.csv"),
            step("aceptar", 5, path="02_DRV/existe.csv", confirm=True),
            step("original", 5, path=ORG, confirm=True),
        ],
        "cambio": [
            *first,
            step("antes", 4),
            step("inmediata", 5, photo=B, immediate=True, path=CSV),
            step("luego", 4),
            step("volver", photo=A),
            step("recuperar", 4),
        ],
    }


def fixture(root, large):
    src = root / "01_ORG"
    dest = root / "02_DRV"
    src.mkdir(parents=True)
    dest.mkdir()
    (root / ".qa-monitor").touch()
    create_session(root, name="Nitidez", queue=[], state={})
    height, width = (480, 720) if large else (320, 480)
    y, x = np.indices((height, width), dtype=np.float64)
    edge = x - width / 2 + (y - height / 2) * 0.12
    for name, g in ((A, 1.4), (B, 1.95)):
        arr = np.stack(
            [
                0.18 + 0.64 / (1.0 + np.exp(-(edge - shift) / g))
                for shift in (-0.4, 0.0, 0.25)
            ],
            axis=-1,
        )
        folder = src / name
        tifffile.imwrite(
            folder,
            np.rint(arr * 65535).astype("uint16"),
            photometric="rgb",
            metadata=None,
        )
        os.utime(folder, ns=(1797336000000000000,) * 2)
    (dest / "existe.csv").write_bytes(PRE)
    return {f: launch.sha(f) for f in src.iterdir() if f.is_file()}


def run(out, kind, sides):
    launch.HERE = HERE
    launch.PROBE = HERE.parent / "target/functional-desktop/release" / launch.PROBE.name
    out = out.resolve()
    out.mkdir(parents=True)
    steps = cases()[kind]
    assert len({x["label"] for x in steps}) == len(steps)
    result = {
        "plan": steps,
        "cli": launch.sha(launch.CLI),
        "desktop": launch.sha(Path(os.environ["PROBRAW_NATIVE_GUI"])),
        "probe": launch.sha(launch.PROBE),
    }
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        work = Path(tmp).resolve()
        for side in sides:
            root = work / "Ensayo"
            original = fixture(root, kind in ("mapeo", "panel"))
            if os.environ.get("TEST_INLINE"):
                (root / ".qa-sync").touch()
            (root / ".qa-mtf").write_text(
                json.dumps(steps, ensure_ascii=False), encoding="utf-8"
            )
            states = launch.launch(work, root, out, side)
            assert all(x["label"] in states for x in steps)
            result[side] = {
                "states": launch.clean(states, work),
                "changed": [
                    path.name
                    for path, h in original.items()
                    if not path.exists() or launch.sha(path) != h
                ],
                "originals": {path.name: h for path, h in original.items()},
                "outputs": {
                    f.name: launch.sha(f)
                    for f in (root / "02_DRV").iterdir()
                    if f.is_file()
                },
            }
            print(
                side, result[side]["changed"], list(result[side]["outputs"]), flush=True
            )
            root.rename(work / ("run-" + side))
            (out / "ensayo.json").write_text(
                json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
            )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O")
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("out", type=Path)
    args.add_argument("kind", choices=cases())
    args.add_argument("--side", choices=("python", "rust"))
    options = args.parse_args()
    run(
        options.out,
        options.kind,
        [options.side] if options.side else ["python", "rust"],
    )
