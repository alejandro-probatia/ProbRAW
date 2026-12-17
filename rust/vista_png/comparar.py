"""Compare all three tabs, charts and complete windows of the PNG journeys."""

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
sys.path.insert(0, str(RUST))
from monitor import comparador as viewer

RELEASE = RUST / "target/vista-png-zgjoapml"
HTML = "ProbRAW-PNG.html"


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

        labels = {
            "abrir": "Abrir TIFF",
            "vacia": "Sin una imagen abierta",
            "cancelar": "Cancelar el diálogo",
            "menu": "Guardar desde el menú",
            "atajo": "Guardar con Ctrl+S",
            "extension": "Nombre sin extensión",
            "mayusculas": "Tildes, eñe y mayúsculas",
            "sustituir": "Cambiar .jpeg por .png",
            "recorte": "DNG con recorte y giro",
            "previa": "Guardar el DNG sin editar",
            "ajustar": "Brillo, contraste y saturación",
            "real": "Ver a escala 1:1",
            "ampliada": "Ampliar",
            "girar": "Girar a la derecha",
            "seleccion": "Cambiar de imagen y guardar de inmediato",
            "completa": "Guardar tras la carga",
            "volver": "Volver al DNG",
            "reabrir": "Recuperar a escala 1:1",
            "rechazar": "Rechazar sustitución",
            "aceptar": "Aceptar sustitución",
            "cambio": "Destino existente tras cambiar la extensión",
            "error": "Destino que es un directorio",
            "png": "Abrir una foto PNG",
            "original": "Intento de sobrescribir el original",
            "grande": "TIFF de 1440 × 960",
            "reducida": "Ajuste interactivo",
            "detalle": "Guardar con zoom 1:1",
            "interrumpir": "Otra selección durante la espera",
            "elegida": "Guardar la última selección",
            "comparar": "Volver a pulsar 1:1 en la foto pequeña",
            "regresar": "Cambiar del PNG pequeño al TIFF grande",
            "comprobar": "Volver a pulsar 1:1 en el TIFF grande",
        }
        for group, caption in (
            ("dialogo", "Guardar como"),
            ("edicion", "Color y zoom"),
            ("destino", "Sustituciones"),
            ("rapida", "Cambios rápidos"),
        ):
            result = read(folder / (group + ".json"))["current"]
            for key, shot in result["windows"].items():
                yield (
                    f"{platform} · {caption}",
                    "1440x960",
                    labels[key],
                    base + "caso-" + group + "/{}-" + key + ".png",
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
