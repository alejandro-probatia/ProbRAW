"""Independently predict the complete 1:1 viewport of the odd-size TIFF."""

import hashlib

import numpy as np
from PIL import Image


def predict(rgb, width, height):
    # At 1:1 the viewport shows the central source pixels, including the
    # centre sample of an odd-sized image through an even-sized viewport.
    rows, cols = rgb.shape[:2]
    assert (cols, rows) == (1147, 773) and cols > width and rows > height
    x = (cols - width + 1) // 2
    y = (rows - height + 1) // 2
    centre = rgb[y : y + height, x : x + width].astype(np.int32)
    peak = centre.max(axis=2)
    result = centre.copy()
    # This fixture is displayed in sRGB. Compute the warning overlays using
    # premultiplied components and integer rounding, independently of Qt.
    for mask, colour, alpha in (
        (peak <= 1, [44, 156, 255], 110),
        (peak >= 254, [255, 68, 68], 120),
    ):
        result[mask] = (centre[mask] * (255 - alpha) + 127) // 255 + (
            np.array(colour) * alpha + 127
        ) // 255
    # The one-pixel frame is drawn over the entire perimeter.
    result[[0, -1], :] = 92
    result[:, [0, -1]] = 92
    return result.astype(np.uint8)


def validate(folder, steps):
    total = 0
    for key in ("real", "segunda", "otraReal", "final"):
        arrays = {}
        for tag, group in (("rgb", "rgb"), ("view", "viewport")):
            path = folder / f"rust-{key}-{tag}.png"
            assert (
                hashlib.sha256(path.read_bytes()).hexdigest()
                == steps[key][group]["rust"]
            )
            with Image.open(path) as png:
                assert png.format == "PNG"
                array = np.asarray(png.convert("RGB"))
            assert [
                array.shape[1],
                array.shape[0],
                hashlib.sha256(array.tobytes()).hexdigest(),
            ] == steps[key]["rust"][tag]
            arrays[tag] = array
        h, w = arrays["view"].shape[:2]
        expected = predict(arrays["rgb"], w, h)
        assert np.array_equal(expected, arrays["view"]), key
        total += w * h
    return total
