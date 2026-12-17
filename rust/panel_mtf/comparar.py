"""Compare all three tabs, charts and complete windows of the MTF journeys."""

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
sys.path.insert(0, str(RUST))
from monitor import comparador as viewer

RELEASE = RUST / "target/panel-mtf-zicg5wz0"
HTML = "ProbRAW-MTF.html"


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
            "inicio": "Abrir Nitidez",
            "archivo": "Seleccionar el archivo",
            "sinroi": "Actualizar sin región",
            "sinauto": "Nitidez automática sin región",
            "sincopia": "Copiar sin medición",
            "sincsv": "Exportar sin medición",
            "limpio": "Limpiar sin medición",
            "abrir": "Seleccionar el TIFF",
            "real": "Píxeles reales y tamaño de píxel",
            "elegir": "Activar selección de borde",
            "medir": "Arrastrar sobre el borde central",
            "recalcular": "Actualizar medición",
            "copiar": "Copiar las seis curvas",
            "exportar": "Guardar la medición",
            "lsf": "Función de dispersión lineal",
            "mtf": "Transferencia de modulación",
            "ca": "Aberración cromática lateral",
            "metricas": "Tabla de resultados",
            "contexto": "Menú contextual",
            "ampliar": "Ampliar gráficas",
            "esf": "Función de dispersión del borde",
            "optimizar": "Nitidez automática",
            "optima": "Copiar tras la optimización",
            "ajustar": "Ajustar ruido y aberración cromática",
            "editar": "Copiar tras el ajuste",
            "datos": "Exportar con tildes y eñe",
            "borrar": "Borrar la medición",
            "final": "Intentar exportar después de limpiar",
            "cancelar": "Cancelar el diálogo",
            "rechazar": "Conservar el archivo existente",
            "aceptar": "Confirmar la sustitución",
            "original": "Proteger el TIFF original",
            "antes": "Copiar la medición actual",
            "inmediata": "Cambiar de imagen y exportar de inmediato",
            "luego": "Copiar en la nueva imagen",
            "volver": "Volver a la primera fotografía",
            "recuperar": "Comprobar la medición recuperada",
            "ancho280": "Panel de 280 píxeles",
            "ancho281": "Panel de 281 píxeles",
            "ancho370": "Panel de 370 píxeles",
            "ancho371": "Panel de 371 píxeles",
            "ancho480": "Panel de 480 píxeles",
            "ancho660": "Panel de 660 píxeles",
            "ancho930": "Panel de 930 píxeles",
        }
        for group, caption in (
            ("panel", "Anchura de Nitidez"),
            ("medida", "Medir y exportar"),
            ("mapeo", "Borde en el TIFF de 720 píxeles"),
            ("destino", "Sustituciones"),
            ("cambio", "Cambio de fotografía"),
        ):
            result = read(folder / (group + ".json"))["current"]
            for step in result["plan"]:
                key = step["label"]
                shot = result["windows"][key]
                yield (
                    f"{platform} · {caption}",
                    "x".join(map(str, shot["sizes"][0])),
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
