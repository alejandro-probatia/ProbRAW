"""Transport one selected set of RGB pixels through the temporary PyO3 bridge.

Coordinates are handled by the chart CLI tests. Here a one-row image keeps
the exact raster order of pixels already selected by OpenCV's polygon mask.
The returned array contains RGB followed by the excluded and saturated ratios.
"""

import numpy as np

from probraw.chart.sampling import _sample_patch


def sample_pixels(
    rgb: list[float],
    median: bool,
    trim_percent: float,
    reject_saturated: bool,
) -> list[float]:
    """Apply the same f32 sampling and f64 ratios as sample_chart_from_array."""
    if len(rgb) % 3:
        raise ValueError("Se requieren tripletas RGB")
    width = len(rgb) // 3
    image = np.asarray(rgb, dtype=np.float32).reshape(1, width, 3)
    region = np.array(
        [
            [0, 0],
            [width - 1, 0],
            [width - 1, 0],
            [0, 0],
        ],
        dtype=np.float32,
    )
    color, excluded, saturated = _sample_patch(
        image,
        region,
        "median" if median else "trimmed_mean",
        trim_percent=trim_percent,
        reject_saturated=reject_saturated,
    )
    return [*color.tolist(), float(excluded), float(saturated)]
