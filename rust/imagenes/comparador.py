"""Construye un comparador local con las capturas completas del ensayo."""

import argparse
import base64
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
sys.path.insert(0, str(RUST))
from muestras import comparador as previous

VIEWER = "probraw-imagenes-1zazape9.html"
FOLDERS = (*previous.FOLDERS, "jpeg", "png")
COUNTS = [*previous.COUNTS, 43, 43]


def records():
    for index, name in enumerate(FOLDERS):
        path = (
            HERE
            / "results"
            / (name + "/visual.json" if index < 2 else "linux/" + name + ".json")
        )
        report = json.loads(path.read_bytes())
        for size, items in (report if index < 2 else report["sizes"]).items():
            for kind, v in (items["windows"] if index < 2 else items).items():
                row = {
                    "size": v["size"] if index < 2 else list(map(int, size.split("x"))),
                    "different_pixels": v["different_pixels"]
                    if index < 2
                    else v["pixels"],
                }
                for side in ("python", "rust"):
                    row[side] = v[side + "_sha256" if index < 2 else side]
                yield index, f"{size}-{kind}", f"{name}/{size}/{{}}-{kind}.png", row


def template():
    html = previous.template()
    html = html.replace("Muestras de color y nitidez", "JPEG, PNG y TIFF")
    html = html.replace("221 comparaciones", f"{sum(COUNTS)} comparaciones")
    html = html.replace("Linux WSL2 · General", "Linux WSL2 · TIFF")
    html = html.replace(
        "<option selected>Linux WSL2 · Muestras", "<option>Linux WSL2 · Muestras"
    )
    html = html.replace(
        "Nitidez con hora fija</option>",
        "Nitidez con hora fija</option><option selected>Linux WSL2 · JPEG</option><option>Linux WSL2 · PNG</option>",
    )
    html = html.replace("n===2?xviews:", "(n===2||n>=7)?xviews:")
    html = html.replace('"auto","medida"]', '"auto","medida","carta","carta"]')
    return html


def create(folder, dest):
    pairs = [{} for _ in FOLDERS]
    images = {}
    for index, key, file, row in records():
        pairs[index][key] = row
        for side in ("python", "rust"):
            data = (folder / file.format(side)).read_bytes()
            digest = hashlib.sha256(data).hexdigest()
            if digest != row[side]:
                raise ValueError(f"Ha cambiado {file} para {side}")
            if digest not in images:
                images[digest] = "data:image/png;base64," + base64.b64encode(
                    data
                ).decode("ascii")
    if list(map(len, pairs)) != COUNTS:
        raise ValueError("Serie incompleta")
    report = (
        template()
        .replace("__PAIRS__", json.dumps(pairs))
        .replace("__IMAGES__", json.dumps(images))
    )
    with dest.open("x", encoding="utf-8", newline="\n") as out:
        out.write(report)
    print(sum(COUNTS), "parejas", len(images), "PNG distintos")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("dest", type=Path, nargs="?", default=RUST / "target" / VIEWER)
    args = parser.parse_args()
    create(args.folder, args.dest)
