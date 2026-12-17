"""Compare full windows, isolated image viewports and reference chart overlays."""

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
sys.path.insert(0, str(RUST))
from escala import pantallas
from monitor import comparador as viewer

HTML = "ProbRAW-navegacion.html"
RELEASE = RUST / "target/navegacion-0ff322lr"


def read(path):
    return json.loads(path.read_bytes())


def records():
    for system, platform, base in (
        ("windows", "Windows", ""),
        ("linux", "Ubuntu", "ubuntu/"),
    ):
        folder = HERE / "results" / system
        for size, layout in read(folder / "visual.json").items():
            for name, pair in layout["windows"].items():
                yield (
                    f"{platform} · Escritorio",
                    size,
                    name,
                    base + system + "/" + size + "/{}-" + name + ".png",
                    pair["python_sha256"],
                    pair["rust_sha256"],
                    pair["different_pixels"],
                )
        names = (
            "Cambio inmediato",
            "Arrastre y zoom",
            "Controles a 75 ms",
            "Grupo a 75 ms",
            "Controles sin pausa",
            "Cambio a 140 ms",
            "Grupo sin pausa",
            "Cambio a 500 ms",
        )
        for index, caption in enumerate(names):
            case = read(folder / f"serie{index}.json")
            for field, kind, suffix in [
                ("screens", "Ventana", ""),
                ("photos", "Imagen", "-solo"),
            ]:
                for label, _, _ in case["steps"]:
                    pair = case[field][label]
                    size = "×".join(map(str, pair["dimensions"]))
                    yield (
                        f"{platform} · {kind} · {caption}",
                        size,
                        label,
                        base + "export" + str(index) + "/{}-" + label + suffix + ".png",
                        pair["python"],
                        pair["rust"],
                        pair["pixels"],
                    )
        tests = read(folder / "actual.json")
        for key in sorted(k for k in tests if k.startswith("ext-chart-")):
            pair = tests[key]
            if "overlay.png" not in pair["rust"]["outputs"]:
                continue
            yield (
                f"{platform} · Cartas",
                "720x480",
                key[10:].replace("-", " "),
                base + "consola/" + key + "/{}/overlay.png",
                pair["python"]["outputs"]["overlay.png"],
                pair["rust"]["outputs"]["overlay.png"],
                0,
            )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Sin -O")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    opts = parser.parse_args()
    pantallas.HERE = HERE
    pantallas.render(RELEASE / pantallas.HTML, opts.source)
    viewer.create(opts.source, RELEASE / HTML, records())
