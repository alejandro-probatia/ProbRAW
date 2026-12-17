"""Assemble the viewer comparison with the same RGB reader as the earlier edition."""

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
sys.path.insert(0, str(RUST))
from monitor import comparador as viewer

RELEASE = RUST / "target/seleccion-zituzlev"
HTML = "ProbRAW-seleccion.html"


def read(file):
    return json.loads(file.read_bytes())


def records():
    for system, platform, base in [
        ("windows", "Windows", ""),
        ("linux", "Ubuntu", "ubuntu/"),
    ]:
        folder = HERE / "results" / system
        for path, title in [
            ("doblepausa", "A/B con espera"),
            ("pausa", "1:1 con espera"),
        ]:
            for label, row in read(folder / (path + "-visor.json")).items():
                width, height = row["dimensions"]
                yield (
                    f"{platform} · Encuadre · {title} · visor",
                    f"{width}x{height}",
                    label,
                    base + path + "/{}-" + label + ".png",
                    row["python"],
                    row["rust"],
                    row["pixels"],
                )
            windows = read(folder / (path + ".json"))
            for table, mark, prefix in [
                ("screens", "Ventana", ""),
                ("panels", "Panel", "panel-"),
                ("aligned", "Ventana con tiempo común", ""),
            ]:
                for label, row in windows[table].items():
                    width, height = row["dimensions"]
                    yield (
                        f"{platform} · Encuadre · {mark} · {title}",
                        f"{width}x{height}",
                        label,
                        base + path + "/{}-" + prefix + label + ".png",
                        row["python"],
                        row["rust"],
                        row["pixels"],
                    )
        suites = [
            "Cambio y exportación inmediata",
            "Exportación al arrastrar",
            "Ajustes a los 75 ms",
            "Selección múltiple a los 75 ms",
            "Ajustes inmediatos",
            "Exportación a los 140 ms",
            "Selección múltiple inmediata",
            "Exportación a los 500 ms",
        ]
        for group, titles in [("serie", suites), ("antes", suites[:4])]:
            for i, title in enumerate(titles):
                path = f"{group}{i}"
                data = read(folder / (path + ".json"))
                release = "Selección" if group == "serie" else "Versión anterior"
                for table, mark, prefix, suffix in [
                    ("photos", "Fotografía", "", "-solo"),
                    ("panels", "Panel", "panel-", ""),
                    ("screens", "Ventana", "", ""),
                    ("aligned", "Ventana con tiempo común", "", ""),
                ]:
                    for label, row in data.get(table, {}).items():
                        width, height = row["dimensions"]
                        yield (
                            f"{platform} · {release} · {mark} · {title}",
                            f"{width}x{height}",
                            label,
                            base + path + "/{}-" + prefix + label + suffix + ".png",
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
        tests = [
            ("normal", "normal", "TIFF activo"),
            ("reves", "reves", "DNG activo"),
        ]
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
