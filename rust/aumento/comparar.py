"""Assemble the viewer comparison with the same RGB reader as the earlier edition."""

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
sys.path.insert(0, str(RUST))
from monitor import comparador as viewer

RELEASE = RUST / "target/aumento-qr4nws2w"
HTML = "ProbRAW-aumento.html"


def read(file):
    return json.loads(file.read_bytes())


def records():
    for system, platform, base in [
        ("windows", "Windows", ""),
        ("linux", "Ubuntu", "ubuntu/"),
    ]:
        folder = HERE / "results" / system
        zoom = read(folder / "zoom.json")
        for key, row in zoom["screens"].items():
            width, height = row["dimensions"][0]
            yield (
                f"{platform} · Visor",
                f"{width}x{height}",
                key,
                base + "final/{}-" + key + ".png",
                row["python"],
                row["rust"],
                row["pixels"],
            )
        if system == "linux":
            for key, row in read(folder / "pantalla.json")["screens"].items():
                yield (
                    "Ubuntu X11 · Visor y duración",
                    "1440x900",
                    key,
                    "ubuntu/pantalla/{}-" + key + ".png",
                    row["python"],
                    row["rust"],
                    row["pixels"],
                )
        cases = read(folder / "inicio.json")["cases"]
        titles = {
            "guardar": "Guardar sesión y cambiar el tamaño de las miniaturas",
            "reiniciar": "Recuperar la sesión tras cerrar",
            "cruzada": "Abrir la sesión escrita por la otra aplicación",
            "carpeta": "Recuperar la carpeta si falta la sesión",
            "perdida": "Volver al inicio si falta la carpeta",
            "temporal": "Descartar directorios temporales",
            "invalida": "Recuperarse de una sesión dañada",
            "antigua": "Restaurar una sesión con distribución anterior",
            "enfoque": "Ocultar las columnas al cerrar",
            "paneles": "Volver a abrir con la distribución guardada",
        }
        for step, title in titles.items():
            for key, row in cases[step]["screens"].items():
                width, height = row["dimensions"][0]
                yield (
                    f"{platform} · {title}",
                    f"{width}x{height}",
                    key,
                    base + "inicio/" + step + "/{}-" + key + ".png",
                    row["python"],
                    row["rust"],
                    row["pixels"],
                )
        tests = [("normal", "normal", "TIFF activo"), ("reves", "reves", "DNG activo")]
        for name, path, title in tests:
            data = read(folder / (name + ".json"))
            for table, mark in [
                ("screens", "Carpetas"),
                ("aligned", "Carpetas con tiempo común"),
            ]:
                for key, row in data.get(table, {}).items():
                    width, height = row["dimensions"][0]
                    yield (
                        f"{platform} · {mark} · {title}",
                        f"{width}x{height}",
                        key,
                        base + path + "/{}-" + key + ".png",
                        row["python"],
                        row["rust"],
                        row["pixels"],
                    )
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
    for key, row in read(HERE / "results/linux/teclado.json")["screens"].items():
        yield (
            "Ubuntu X11 · Ctrl+R",
            "1440x900",
            key,
            "ubuntu/teclado/{}-" + key + ".png",
            row["python"],
            row["rust"],
            row["pixels"],
        )
    for size, entries in read(HERE / "results/linux/general.json")["sizes"].items():
        for key, row in entries.items():
            yield (
                "Ubuntu X11 · Aplicación",
                size,
                key,
                "ubuntu/general/" + size + "/{}-" + key + ".png",
                row["python"],
                row["rust"],
                row["pixels"],
            )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O")
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("folder", type=Path)
    args.add_argument("out", nargs="?", type=Path, default=RELEASE / HTML)
    opts = args.parse_args()
    viewer.create(opts.folder, opts.out, records())
