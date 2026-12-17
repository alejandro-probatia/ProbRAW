"""Data boundary for probraw.core.color, using Colour's Nx3 path for one patch.

The PyO3 scaffold cannot generate valid ndarray inputs on its own. A patch is
three binary64 numbers, with the same order and dtype as the original arrays.
The command-level comparison still has to verify the shapes and patch order.
"""

import colour
import numpy as np

from probraw.core import color
from probraw.profile.builder import D50_XY


def _row(first: float, second: float, third: float) -> np.ndarray:
    return np.array([[first, second, third]], dtype=np.float64)


def delta_e76(
    l1: float, a1: float, b1: float, l2: float, a2: float, b2: float
) -> float:
    """Value for one pair of Lab patches in the ICC validation report."""
    reference = _row(l1, a1, b1)
    prediction = _row(l2, a2, b2)
    return float(color.delta_e76(reference, prediction)[0])


def delta_e2000(
    l1: float, a1: float, b1: float, l2: float, a2: float, b2: float
) -> float:
    """Value for one pair, including zero chroma and hue wraparound."""
    reference = _row(l1, a1, b1)
    prediction = _row(l2, a2, b2)
    return float(color.delta_e2000(reference, prediction)[0])


def summarize(values: list[float]) -> dict[str, float]:
    """Full ordered mapping for one contiguous vector of patch errors."""
    return color.summarize(np.asarray(values, dtype=np.float64))


def lab_to_xyz_d50(lightness: float, a: float, b: float) -> list[float]:
    """D50 2° conversion used by builder._samples_to_arrays and _write_ti3."""
    lab = _row(lightness, a, b)
    xyz = colour.Lab_to_XYZ(lab, illuminant=D50_XY)
    return xyz[0].tolist()


def xyz_to_lab_d50(x: float, y: float, z: float) -> list[float]:
    """D50 2° conversion used by builder._diagnostic_matrix_fit."""
    xyz = _row(x, y, z)
    lab = colour.XYZ_to_Lab(xyz, illuminant=D50_XY)
    return lab[0].tolist()
