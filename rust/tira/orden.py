"""Collect both orders and compare the exact filmstrip crops across builds."""

import hashlib
import json
import sys
from pathlib import Path

from PIL import Image, ImageChops


def collect(root, folders):
    root.mkdir(exist_ok=True, parents=True)
    tiles = []
    signatures = []
    for branch, d in zip(("comun", "inversa"), folders, strict=True):
        results = {}
        for file in sorted(d.glob("*/paired.json")):
            entry = json.loads(file.read_bytes())
            assert entry.get("reverse", False) == (branch == "inversa")
            assert entry["requested"] not in results
            results[entry["requested"]] = entry
        (root / (branch + ".json")).write_text(
            json.dumps(results, indent=2) + "\n", encoding="utf-8", newline="\n"
        )
        assert len(results) == 4
        record = results["1800x1020"]
        x, y, w, h = record["native"]["file_list"]
        for key, p in (("before", "previa"), ("after", ".")):
            img = d / "1800x1020" / p / "native3.png"
            assert (
                hashlib.sha256(img.read_bytes()).hexdigest()
                == record["frames"]["native3.png"][key]
            )
            with Image.open(img) as source:
                tile = source.convert("RGB").crop((x, y, x + w, y + h))
            tiles.append(tile)
            signatures.append(hashlib.sha256(tile.tobytes()).hexdigest())

    def change(a, b):
        r, g, v = ImageChops.difference(a, b).split()
        return sum(ImageChops.lighter(r, ImageChops.lighter(g, v)).histogram()[1:])

    report = {
        "sha256": signatures,
        "differences": [[change(a, b) for b in tiles] for a in tiles],
    }
    (root / "orden.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    print(report["differences"])


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Sin -O")
    collect(Path(sys.argv[1]), list(map(Path, sys.argv[2:])))
