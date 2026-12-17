"""Record the first frame and all subsequent native filmstrips in both orders."""

import hashlib
import json
import sys
from pathlib import Path

from PIL import Image, ImageChops


def digest(data):
    return hashlib.sha256(data).hexdigest()


def changed(a, b):
    r, g, blue = ImageChops.difference(a, b).split()
    return sum(ImageChops.lighter(r, ImageChops.lighter(g, blue)).histogram()[1:])


def collect(out, forward, reverse):
    states = {}
    for root, order in ((forward, "comun"), (reverse, "inversa")):
        pairs = json.loads((out / (order + ".json")).read_bytes())
        for size, pair in pairs.items():
            folder = root / size
            assert json.loads((folder / "paired.json").read_bytes()) == pair
            x, y, w, h = pair["native"]["file_list"]
            for source, name in (("previa", "before"), (".", "after")):
                images = []
                for n in (3, 5, 6, 7, 4):
                    file = f"native{n}.png"
                    path = folder / source / file
                    assert digest(path.read_bytes()) == pair["frames"][file][name]
                    with Image.open(path) as photo:
                        images.append(photo.crop((x, y, x + w, y + h)).convert("RGB"))
                records = states.setdefault(size, {})
                records[order + "-" + name] = {
                    "sha256": [digest(frame.tobytes()) for frame in images],
                    "different_from_last": [
                        changed(frame, images[-1]) for frame in images
                    ],
                }
    assert len(states) == 4
    for size, rows in states.items():
        a, b = [rows[name + "-after"]["sha256"] for name in ("comun", "inversa")]
        assert len(set(a[1:] + b[1:])) == 1
        print(size, a[0] == a[-1], b[0] == b[-1])
    (out / "tiras.json").write_text(
        json.dumps(states, indent=2) + "\n", encoding="utf-8", newline="\n"
    )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Sin -O")
    collect(*map(Path, sys.argv[1:]))
