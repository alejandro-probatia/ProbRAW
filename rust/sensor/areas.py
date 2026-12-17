"""Localiza las variaciones entre los dos escritorios autónomos sin alterar los PNG."""

import hashlib
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image


def load(path, expected):
    assert hashlib.sha256(path.read_bytes()).hexdigest() == expected
    with Image.open(path) as image:
        return np.array(image.convert("RGB"))


def main(source, output):
    results = {}
    for size in ("1800x1020", "1440x900", "1366x768", "1280x700"):
        root = source / size
        pairs = json.loads((root / "paired.json").read_text(encoding="utf8"))
        shots = results[size] = {}
        for name, entry in pairs["frames"].items():
            before = load(root / "previa" / name, entry["before"])
            after = load(root / name, entry["after"])
            assert before.shape == after.shape
            y, x = np.nonzero((before != after).any(axis=2))
            h, w = before.shape[:2]
            assert len(x) == entry["pixels"]
            if len(x):
                assert [x.min(), y.min(), x.max() + 1, y.max() + 1] == entry["bounds"]
            bottom = (y >= h - 20) & ((x <= 200) | (x >= w - 225))
            strip = (x >= 300) & (x < 440) & (y >= h - 225) & (y < h - 60)
            left, top, _, height = pairs["native"]["spin_mtf_pixel_pitch_um"]
            label = (
                (x >= left - 188)
                & (x < w - 4)
                & (y >= top + height)
                & (y < top + height + 30)
                & name.endswith("native6.png")
            )
            shots[name] = {
                "pitch": int(label.sum()),
                "status": int(bottom.sum()),
                "strip": int(strip.sum()),
                "outside": int((~(bottom | strip | label)).sum()),
            }
            if len(x):
                print(size, name, shots[name])
    with output.open("x", encoding="utf8", newline="\n") as stream:
        json.dump(results, stream, indent=2)
        stream.write("\n")


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit("DISENO ARCHIVO")
    main(Path(sys.argv[1]), Path(sys.argv[2]))
