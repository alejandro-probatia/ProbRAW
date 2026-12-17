"""Assemble the comparison page from the current, full, unmasked images."""

import argparse
import json
import sys
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
sys.path.insert(0, str(RUST))
from imagenes import comparador as images

VIEWER = "probraw-distribucion-c1mnu_1l.html"
FOLDERS = (*images.FOLDERS, "nitidez2", "mtf_control2")
COUNTS = [*images.COUNTS, 18, 18]


def records():
    for i, name in enumerate(FOLDERS):
        path = (
            HERE
            / "results"
            / (name + "/visual.json" if i < 2 else "linux/" + name + ".json")
        )
        data = json.loads(path.read_bytes())
        for size, report in (data if i < 2 else data["sizes"]).items():
            for key, item in (report["windows"] if i < 2 else report).items():
                row = {
                    "size": item["size"] if i < 2 else list(map(int, size.split("x"))),
                    "different_pixels": item["different_pixels"]
                    if i < 2
                    else item["pixels"],
                }
                for side in ("python", "rust"):
                    row[side] = item[side + "_sha256" if i < 2 else side]
                yield i, f"{size}-{key}", f"{name}/{size}/{{}}-{key}.png", row


base_template = images.template


def template():
    html = base_template()
    for before, after in [
        ("JPEG, PNG y TIFF", "Prueba de distribución"),
        (
            "Linux WSL2 · PNG</option>",
            "Linux WSL2 · PNG</option><option>Linux WSL2 · Nitidez en repetición aislada</option><option>Linux WSL2 · Nitidez en repetición aislada con hora fija</option>",
        ),
        ("(n===2||n>=7)?xviews:", "(n===2||n===7||n===8)?xviews:"),
        ('"medida","carta","carta"]', '"medida","carta","carta","auto","medida"]'),
    ]:
        if html.count(before) != 1:
            raise RuntimeError(before)
        html = html.replace(before, after)
    return html.replace("307 comparaciones", f"{sum(COUNTS)} comparaciones")


def create(folder, dest):
    with patch.multiple(
        images, FOLDERS=FOLDERS, COUNTS=COUNTS, records=records, template=template
    ):
        # Compose the same self-contained offline viewer with two further series.
        images.create(folder, dest)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("dest", type=Path, nargs="?", default=RUST / "target" / VIEWER)
    args = parser.parse_args()
    create(args.folder, args.dest)
