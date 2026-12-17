"""Compare pointer, keyboard and wheel events in two independent offscreen Qt processes."""

import argparse
import os
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
sys.path[:0] = [str(RUST), str(RUST.parent / "src")]
from camara.recoger import changes
from reinicio import inicio

ACTIONS = [
    ["inicio", "fit"],
    ["tecla_igual", "equal"],
    ["tecla_mas", "plus"],
    ["tecla_menos", "minus"],
    ["boton_mas", "in"],
    ["boton_menos", "out"],
    ["encajar", "fit"],
    ["rueda", "wheel"],
    ["rueda_doble", "wheel"],
    ["retroceso", "back"],
    ["escala_real", "actual"],
    ["ampliacion", "in", 4],
    ["arrastre", "drag"],
    ["punto_fijo", "wheel"],
    ["borde", "edge"],
    ["espacio", "space"],
    ["mano", "hold"],
    ["movimiento", "release"],
    ["herramienta", "unspace"],
    ["texto", "text"],
    ["recuperar", "fit"],
    ["menor", "out", 20],
    ["restaurar", "fit"],
    ["anterior_rejilla", "in", 9],
    ["rejilla", "in", 2],
    ["rejilla_alta", "in", 3],
    ["maximo", "in", 12],
    ["ajustar_maximo", "drag"],
    ["ajustar_minimo", "out", 47],
    ["centrar", "fit"],
    ["comparar", "compare"],
    ["par", "in", 4],
    ["par_rueda", "leftwheel"],
    ["par_arrastrar", "leftdrag"],
    ["resultado", "compare"],
    ["ampliar_solo", "in"],
    ["giro", "rotate"],
    ["giro_rejilla", "in", 12],
    ["giro_arrastre", "drag"],
    ["final", "fit"],
]


def run(out):
    inicio.HERE = HERE
    inicio.PROBE = (
        RUST / "target/functional-zoom/release" / ("probraw-desktop" + inicio.EXT)
    )
    cli = Path(os.environ["PROBRAW_NATIVE_CLI"]).resolve(strict=True)
    desktop = Path(os.environ["PROBRAW_NATIVE_GUI"]).resolve(strict=True)
    out.mkdir(parents=True)
    y, x = np.indices((503, 707))
    image = np.stack(
        (
            (x * 13 + y * 3) % 256,
            (y * 11 + x // 17) % 256,
            ((x // 7 + y // 5) % 2) * 182 + 30,
        ),
        axis=2,
    ).astype("uint8")
    Image.fromarray(image).save(out / "entrada.png")
    inicio.store(out / "pasos.json", ACTIONS)
    result = {
        "cli": inicio.sha(cli),
        "desktop": inicio.sha(desktop),
        "probe": inicio.sha(inicio.PROBE),
        "input": inicio.sha(out / "entrada.png"),
        "steps": inicio.sha(out / "pasos.json"),
    }
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        work = Path(tmp).resolve()
        home = work / "Cuenta"
        home.mkdir()
        (home / ".qa-reinicio").touch()
        (work / "temp").mkdir()
        for side in ("python", "rust"):
            settings = work / ("config-" + side)
            settings.mkdir()
            result[side] = inicio.launch(work, home, out, side, "zoom", settings, cli)
            assert result["input"] == inicio.sha(out / "entrada.png")
    result["screens"] = {}
    result["differences"] = {}
    for name, *_ in ACTIONS:
        ref = result["python"][name]
        port = result["rust"][name]
        for k in ("solo", "antes", "despues"):
            if k in ref and k in port:
                key = name + "-" + k
                result["screens"][key] = inicio.compare_image(out, key)
        errors = list(changes(ref, port))
        if errors:
            result["differences"][name] = errors
        screens = [
            v["pixels"]
            for k, v in result["screens"].items()
            if k.startswith(name + "-")
        ]
        print(name, ref["label"], port["label"], screens, errors[:4])
    inicio.store(out / "zoom.json", result)
    return int(
        bool(result["differences"])
        or any(v["pixels"] != 0 for v in result["screens"].values())
    )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O")
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("out", type=Path)
    raise SystemExit(run(args.parse_args().out.resolve()))
