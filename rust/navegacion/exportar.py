"""Repeat selection exports, counting all unmatched rows of unequal panels."""

import argparse
import sys
from pathlib import Path

import numpy as np
from PIL import Image

RUST = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RUST))
from seleccion import probar

same_size = probar.diff_images


def compare(a, b):
    with Image.open(a) as ref, Image.open(b) as other:
        if ref.size == other.size:
            return same_size(a, b)
        # No resizing or masking. Only the height of the detail panel
        # is known to vary. All other geometry changes must be diagnosed.
        assert "-panel-" in a.name and ref.width == other.width
        h = min(ref.height, other.height)
        left = np.asarray(ref.convert("RGB"))[:h]
        right = np.asarray(other.convert("RGB"))[:h]
        common = int(np.any(left != right, axis=2).sum())
        missing = ref.width * abs(ref.height - other.height)
        return {
            "dimensions": [ref.size, other.size],
            "python": probar.sha(a),
            "rust": probar.sha(b),
            "overlap_different": common,
            "unmatched": missing,
            "pixels": common + missing,
        }


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Sin -O")
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("out", type=Path)
    args.add_argument("suite", choices=["cambio", "controles", "arrastre", "grupo"])
    args.add_argument("--delay", type=int, default=0)
    opts = args.parse_args()
    probar.diff_images = compare
    raise SystemExit(probar.run(opts.out.resolve(), opts.suite, opts.delay, True))
