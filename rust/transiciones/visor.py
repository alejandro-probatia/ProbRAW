"""Rebuild the visual comparison using only verified, complete screenshots."""

import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
sys.path.insert(0, str(RUST))
from recuperacion import visor as prior
from recuperacion.visor import read, viewer

RELEASE = RUST / "target/transiciones-pqxihanc"
HTML = "ProbRAW-zoom.html"
NAMES = {
    1: ("limpias", "Cambio de fotografía"),
    3: ("ajustes", "Color y espera"),
    4: ("zoom", "DNG 720 × 480"),
    5: ("grande", "DNG 1440 × 960"),
    6: ("detalle", "Editar tras ampliar"),
    7: ("raster", "TIFF 1147 × 773"),
}
LABELS = {
    "primera": "Primera foto sin ajustes",
    "pausa": "Pausa inicial",
    "espera": "Esperar",
    "otra": "Otra foto sin ajustes",
    "editada": "Abrir una foto con ajustes",
    "volver": "Volver a la primera foto",
    "reposo": "En reposo",
    "base": "Abrir foto",
    "color": "Editar el color",
    "real": "Primer clic en 1:1",
    "segunda": "Segundo clic en 1:1",
    "encajar": "Encajar",
    "otraReal": "Volver a 1:1",
    "realReapertura": "Volver a 1:1 tras reabrir",
    "guardar": "Revelar y guardar",
    "editar": "Ajustar de nuevo a 1:1",
    "revisar": "Esperar tras el ajuste",
    "acercar": "Ampliar al 125 %",
    "nuevo": "Ajustar tras encajar",
    "final": "Repetir el zoom 1:1",
    "salida": "Revelar la foto",
    "estable": "Esperar tras el cambio",
    **{f"espera{i}": f"Espera {i} de 12" for i in range(1, 13)},
}


def records():
    for system, platform, base in [
        ("windows", "Windows", ""),
        ("linux", "Ubuntu", "ubuntu/"),
    ]:
        folder = HERE / "results" / system
        for i in (7, 5, 4, 6, 1, 3):
            name, title = NAMES[i]
            series = read(folder / (name + ".json"))
            for key, _, _ in series["run"]["plan"][0]:
                shot = series["steps"][key]["window"]
                yield (
                    f"{platform} · {title}",
                    "1440x960",
                    LABELS[key],
                    base + f"caso{i}/0/{{}}-{key}.png",
                    shot["python"],
                    shot["rust"],
                    shot["different"],
                )
    # The charts, stable layouts and the session use the established labels.
    # Their capture paths and signed inventories belong to this edition.
    original = prior.HERE
    try:
        prior.HERE = HERE
        for title, size, label, path, *hashes in prior.records():
            yield (title, size, label, path.replace("ensayo5/", "caso2/"), *hashes)
    finally:
        prior.HERE = original


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar Python sin -O")
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("folder", type=Path)
    args.add_argument("out", nargs="?", type=Path, default=RELEASE / HTML)
    opts = args.parse_args()
    viewer.create(opts.folder, opts.out, records())
