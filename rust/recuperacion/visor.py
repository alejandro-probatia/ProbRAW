"""Assemble the viewer comparison with the same RGB reader as the earlier edition."""

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
sys.path.insert(0, str(RUST))
from monitor import comparador as viewer

RELEASE = RUST / "target/recuperacion-63kq_dq0"
HTML = "ProbRAW-recuperacion.html"


def read(file):
    return json.loads(file.read_bytes())


def records():
    for system, platform, base in [
        ("windows", "Windows", ""),
        ("linux", "Ubuntu", "ubuntu/"),
    ]:
        folder = HERE / "results" / system
        windows = read(folder / "visual.json")
        for size in viewer.SIZES:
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

        recovery = read(folder / "sesion.json")
        labels = {
            "abrir": "Abrir la sesión",
            "una": "Primera foto",
            "cambioA": "Editar la primera foto",
            "guardarA": "Guardar la primera edición",
            "dos": "Segunda foto",
            "cambioB": "Editar la segunda foto",
            "guardarB": "Guardar la segunda edición",
            "reinicio": "Reabrir en otro proceso",
            "volverB": "Recuperar la segunda foto",
            "salidaB": "Exportar la segunda foto",
            "volverA": "Recuperar la primera foto",
            "salidaA": "Exportar la primera foto",
            "nueva": "Fotografía sin editar",
            "salidaC": "Exportar sin ajustes previos",
        }
        for index, phase in enumerate(recovery["run"]["plan"]):
            for key, _, _ in phase:
                shot = recovery["steps"][key]["window"]
                yield (
                    f"{platform} · Recuperación",
                    "1440x960",
                    labels[key],
                    base + "ensayo5/" + str(index) + "/{}-" + key + ".png",
                    shot["python"],
                    shot["rust"],
                    shot["different"],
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
