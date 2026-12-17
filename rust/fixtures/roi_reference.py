"""MTF geometry between the display and a full-resolution native raster."""
from probraw.analysis.mtf_roi import (
    clip_roi_to_dimensions, padded_roi, roi_for_analysis_dimensions,
)


def geometry(
    x: int, y: int, width: int, height: int,
    display_width: int, display_height: int,
    image_width: int, image_height: int, padding: int,
) -> list[int]:
    """Return clipped, padded and relative rectangles in cache order."""
    if not 0 < image_width <= 2**31-1 or not 0 < image_height <= 2**31-1:
        raise ValueError("Invalid raster dimensions")
    if any(abs(n) > 2**31-1 for n in (x, y, width, height, padding)):
        raise ValueError("Coordinates outside the supported raster range")
    display = (display_width, display_height)
    dimensions = (image_width, image_height)
    region = roi_for_analysis_dimensions((x, y, width, height), display, dimensions)
    clipped = clip_roi_to_dimensions(region, dimensions)
    padded, relative = padded_roi(clipped, dimensions, padding=padding)
    return [*clipped, *padded, *relative]
