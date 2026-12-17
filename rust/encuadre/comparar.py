"""Assemble the viewer comparison with the same RGB reader as the earlier edition."""

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
sys.path.insert(0, str(RUST))
from monitor import comparador as viewer

RELEASE = RUST / "target/encuadre-1ezyy5rg"
HTML = "ProbRAW-encuadre.html"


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
            ("doble", "A/B"),
            ("pausa", "1:1 con espera"),
            ("rapida", "1:1 sin espera adicional"),
            ("dual0", "A/B anterior"),
            ("solo0", "1:1 anterior"),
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
            if path.endswith("0"):
                continue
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
        for path, groups in [
            (
                "final",
                [
                    ("screens", "", "Nitidez y ruido"),
                    ("panels", "panel-", "Panel de nitidez"),
                    ("aligned", "", "Nitidez con tiempo común · edición"),
                ],
            ),
            (
                "amplia",
                [
                    ("screens", "", "Nitidez y arrastre"),
                    ("panels", "panel-", "Panel de nitidez en foto grande"),
                    ("aligned", "", "Nitidez con tiempo común · arrastre"),
                ],
            ),
            (
                "gradacion",
                [
                    ("screens", "", "Gradación de color"),
                    ("panels", "panel-", "Panel de color y contraste"),
                    ("aligned", "", "Color con tiempo común · gradación"),
                ],
            ),
            (
                "blanco",
                [
                    ("screens", "", "Balance de color con teclado"),
                    ("panels", "panel-", "Panel de color con teclado"),
                    ("replay", "", "Color con tiempo común · balance de blancos"),
                ],
            ),
        ]:
            edits = read(folder / (path + ".json"))
            for table, prefix, title in groups:
                frames = edits[table]["screens"] if table == "replay" else edits[table]
                for label, row in frames.items():
                    width, height = row["dimensions"]
                    yield (
                        f"{platform} · {title}",
                        f"{width}x{height}",
                        label,
                        base + path + "/{}-" + prefix + label + ".png",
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
            ("normal", "normal2" if system == "windows" else "normal", "TIFF activo"),
            ("reves", "reves", "DNG activo"),
        ]
        if system == "windows":
            tests.append(("carga", "normal", "TIFF bajo carga"))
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
