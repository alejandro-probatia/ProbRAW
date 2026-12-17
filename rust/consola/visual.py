"""Bundle offscreen measurements and original PNG hashes for this build."""

import hashlib
import json
from pathlib import Path
import sys
from PIL import Image, ImageChops


def read(path):
    return json.loads(path.read_bytes())


def main(destination, layout, probe):
    records = {}
    for size in ("1800x1020", "1440x900", "1366x768"):
        directory = layout / size
        item = read(directory / "comparison.json")
        lab = read(probe / size / "lab.json")
        item["lab"] = lab
        for key, values in lab["visual"].items():
            item["windows"][key] = dict(
                size=item["windows"]["0"]["size"],
                pixels=values["pixels"],
                different_pixels=values["changed"],
            )
        for key, values in item["windows"].items():
            folder, suffix = (
                (directory, key) if key.isdigit() else (probe / size, "samples_" + key)
            )
            pictures = []
            for prefix, kind in [("python", "python"), ("native", "rust")]:
                path = folder / (prefix + suffix + ".png")
                values[kind + "_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
                with Image.open(path) as image:
                    assert list(image.size) == values["size"]
                    pictures.append(image.convert("RGB"))
            mask = ImageChops.difference(*pictures).split()
            changed = ImageChops.lighter(mask[0], ImageChops.lighter(mask[1], mask[2]))
            assert values["different_pixels"] == sum(changed.histogram()[1:])
        records[size] = item
    destination.write_text(
        json.dumps(records, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Sin -O")
    main(*map(Path, sys.argv[1:]))
