"""Compare the compiled per-patch crate against the original vectorised functions.

Run rust-anything build rust/color-rs first. A single bit difference fails.
"""

from __future__ import annotations

import json
from pathlib import Path
import sys

import colour
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "rust/color-rs/python")]

import color_rs
from probraw.core import color
from probraw.profile.builder import D50_XY


def _compare(name, expected, actual):
    a = np.asarray(expected)
    b = np.asarray(actual)
    if a.shape != b.shape or a.dtype != b.dtype or a.dtype != np.float64:
        raise AssertionError(f"{name} expected {a.shape} {a.dtype}, got {b.shape} {b.dtype}")
    different = a.view(np.uint64) != b.view(np.uint64)
    count = np.count_nonzero(different)
    print(f"{name}  {a.size - count}/{a.size} binary64")
    if count:
        index = tuple(np.argwhere(different)[0])
        print(f"  {index}  Python {a[index].hex()}  Rust {b[index].hex()}")
    return count


def main() -> int:
    rng = np.random.default_rng(20261214)
    path = ROOT / "testdata/references/colorchecker24_colorchecker2005_d50.json"
    chart = json.loads(path.read_text(encoding="utf-8"))
    lab = np.asarray([p["reference_lab"] for p in chart["patches"]], dtype=np.float64)
    # Every ordered pair, including equal colours, plus neutral and saturated samples.
    pairs = np.c_[np.repeat(lab, len(lab), axis=0), np.tile(lab, (len(lab), 1))]
    generated = rng.uniform([0, -160, -160] * 2, [100, 160, 160] * 2, (4096, 6))
    generated[::41, 1:3] = 0
    generated[::53, 4:6] = 0
    inputs = np.vstack([pairs, generated])
    results = []
    errors = 0
    for name in ("delta_e76", "delta_e2000"):
        expected = getattr(color, name)(inputs[:, :3], inputs[:, 3:])
        fn = getattr(color_rs, name)
        errors += _compare(name, expected, [fn(*row) for row in inputs])
        results.append(expected)

    # Include both sides of each branch point of the CIE 1976 transfer function.
    lightness = np.array([np.nextafter(8., 0.), 8., np.nextafter(8., 9.)])
    patches = np.vstack([inputs[:, :3], np.c_[lightness, np.zeros((3, 2))]])
    xyz = colour.Lab_to_XYZ(patches, illuminant=D50_XY)
    errors += _compare("lab_to_xyz_d50", xyz, [color_rs.lab_to_xyz_d50(*p) for p in patches])
    threshold = (24 / 116) ** 3 * colour.xy_to_XYZ(D50_XY)
    xyz = np.vstack([xyz, np.nextafter(threshold, 0.), threshold, np.nextafter(threshold, 1.)])
    errors += _compare(
        "xyz_to_lab_d50",
        colour.XYZ_to_Lab(xyz, illuminant=D50_XY),
        [color_rs.xyz_to_lab_d50(*p) for p in xyz],
    )

    values = [[], [0., -0.], [-0.], [1e16, 1., -1e16, 1.] * 33, *results]
    for n in [1, 2, 7, 8, 9, 16, 20, 21, 24, 120, 127, 128, 129, 8191, 8192, 8193, 32769]:
        values.append(rng.standard_normal(n))
    reference, native = [], []
    for v in values:
        a = color.summarize(np.asarray(v, dtype=np.float64))
        b = color_rs.summarize(list(v))
        if list(a) != list(b):
            raise AssertionError(f"summary keys {list(a)} != {list(b)}")
        reference.append(list(a.values()))
        native.append(list(b.values()))
    errors += _compare("summarize", reference, native)
    return int(errors > 0)


if __name__ == "__main__":
    raise SystemExit(main())
