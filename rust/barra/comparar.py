"""Compare all three tabs, charts and complete windows of the short screen checks."""

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
sys.path.insert(0, str(RUST))
from monitor import comparador as viewer

RELEASE = RUST / "target/barra-x7501ddg"
HTML = "ProbRAW-barra.html"


def read(file):
    return json.loads(file.read_bytes())


def records():
    for system, platform, base in [
        ("windows", "Windows", ""),
        ("linux", "Ubuntu", "ubuntu/"),
    ]:
        folder = HERE / "results" / system
        windows = read(folder / "visual.json")
        for size in windows:
            for key, row in windows[size]["windows"].items():
                yield (
                    f"{platform} · Escritorio",
                    size,
                    key,
                    base + system + "/" + size + "/{}-" + key + ".png",
                    row["python_sha256"],
                    row["rust_sha256"],
                    row["different_pixels"],
                )

        extra = read(folder / "pares.json")
        for sub, version in (("caso", "Barra del visor"), ("base", "Barra anterior")):
            for label, pair in extra[sub].items():
                width = read(
                    folder / ("ahora.json" if sub == "caso" else "anterior.json")
                )["rust"]["states"][label]["width"]
                name = f"Visor de {width} px"
                if label == "z1":
                    name += " · 6400 %"
                if label == "z6":
                    name += " · 5 %"
                yield (
                    f"{platform} · {version}",
                    "1800x1020",
                    name,
                    base + sub + "/{}-" + label + ".png",
                    pair["python"],
                    pair["rust"],
                    pair["different"],
                )

        tests = read(folder / "actual.json")
        for key, title in [
            ("auto", "Carta completa"),
            ("rotation", "Corrección automática"),
            ("manual", "Esquinas manuales"),
            ("correct-manual", "Esquinas con corrección"),
            ("plain", "Carta invertida sin corrección"),
            ("flip", "Carta invertida"),
            ("flip-manual", "Carta invertida con esquinas"),
            ("skew", "Perspectiva"),
            ("lattice", "Detección de los 24 parches"),
            ("rotated", "Parches en orden inverso"),
            ("grid", "Parches con separación estrecha"),
            ("inverse", "Separación estrecha en orden inverso"),
            ("it8", "Carta IT8 con 120 parches"),
        ]:
            name = "ext-chart-" + key
            pair = tests[name]
            yield (
                f"{platform} · Cartas",
                "720x480",
                title,
                base + "consola/" + name + "/{}/overlay.png",
                pair["python"]["outputs"]["overlay.png"],
                pair["rust"]["outputs"]["overlay.png"],
                0,
            )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O")
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("folder", type=Path)
    args.add_argument("out", nargs="?", type=Path, default=RELEASE / HTML)
    opts = args.parse_args()
    viewer.create(opts.folder, opts.out, records())
