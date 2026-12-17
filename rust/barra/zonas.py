"""Locate image differences without masking or editing the measured captures."""

import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image


def pixels(path, sha):
    assert hashlib.sha256(path.read_bytes()).hexdigest() == sha
    with Image.open(path) as im:
        return np.asarray(im.convert("RGB"))


def measure(actual, other, native):
    x, y, w, h = native["viewer_toolbar"]
    vx, vy, vw, vh = native["image_result_single"]
    assert actual.shape == other.shape
    iy, ix = np.nonzero(np.any(actual != other, axis=2))
    info = {"count": len(ix)}
    if len(ix):
        info["bounds"] = [
            int(ix.min()),
            int(iy.min()),
            int(ix.max() + 1),
            int(iy.max() + 1),
        ]
    info["outside_bar"] = int(
        np.sum((ix < x) | (ix >= x + w) | (iy < y) | (iy >= y + h))
    )
    info["outside_zoom"] = int(
        np.sum((ix < x + w - 59) | (ix >= x + w - 7) | (iy < y + 5) | (iy >= y + 35))
    )
    info["viewer"] = int(
        np.sum((ix >= vx) & (ix < vx + vw) & (iy >= vy) & (iy < vy + vh))
    )
    return info


def compare(new, system):
    source = new / system
    snapshots = json.loads((source / "visual.json").read_bytes())
    changes = {}
    for size, scene in snapshots.items():
        by_page = changes[size] = {}
        for page, expected in scene["windows"].items():
            current = source / size / ("rust-" + page + ".png")
            actual = pixels(current, expected["rust_sha256"])
            beta = measure(
                actual,
                pixels(
                    source / size / ("python-" + page + ".png"),
                    expected["python_sha256"],
                ),
                scene["native"],
            )
            assert beta["count"] == expected["different_pixels"]
            by_page[page] = beta
    return changes


if __name__ == "__main__":
    import sys

    if not __debug__:
        raise SystemExit("Sin -O")
    new, system = sys.argv[1:]
    out = compare(Path(new), system)
    (Path(new) / "zonas.json").write_text(
        json.dumps(out, indent=2) + "\n", encoding="utf8", newline="\n"
    )
    for size, pages in out.items():
        print(
            size,
            {k: v["viewer"] for k, v in pages.items() if v["viewer"]},
            [k for k, v in pages.items() if v["count"] and not v["outside_zoom"]],
        )
