"""Build a deterministic synthetic CFA sensor fixture. It is not a camera calibration."""

import json
from pathlib import Path

import numpy as np
import tifffile

ROOT = Path(__file__).resolve().parents[3]


def make_dng(path, clipped=False):
    chart = json.loads(
        (
            ROOT / "testdata/references/colorchecker24_colorchecker2005_d50.json"
        ).read_bytes()
    )
    xyy = np.asarray([p["reference_xyY"] for p in chart["patches"]])
    x, y, lum = xyy.T
    xyz = np.stack((x * lum / y, lum, (1 - x - y) * lum / y), axis=1)
    # D50 linear ProPhoto-RGB primaries, chosen to contain the test patches.
    matrix = np.array(
        [
            [1.3459433, -0.2556075, -0.0511118],
            [-0.5445989, 1.5081673, 0.0205351],
            [0.0, 0.0, 1.2118128],
        ]
    )
    samples = (xyz @ matrix.T).reshape(4, 6, 3) * 0.74
    if clipped:
        samples[3, 1] = 1.0
    bayer = np.empty((480, 720), dtype="<u2")
    for (dy, dx), channel in zip(((0, 0), (0, 1), (1, 0), (1, 1)), (0, 1, 1, 2)):
        values = np.repeat(np.repeat(samples[:, :, channel], 60, axis=0), 60, axis=1)
        bayer[dy::2, dx::2] = np.rint(np.clip(values, 0.0, 1.0) * 65535)
    tags = [
        (271, "s", 0, "ProbRAW QA", False),
        (272, "s", 0, "Synthetic CFA Test", False),
        (274, "H", 1, 1, False),
        (33421, "H", 2, (2, 2), False),
        (33422, "B", 4, (0, 1, 1, 2), False),
        (50706, "B", 4, (1, 4, 0, 0), False),
        (50707, "B", 4, (1, 1, 0, 0), False),
        (50708, "s", 0, "ProbRAW Synthetic CFA Test", False),
        (50714, "H", 1, 0, False),
        (50717, "I", 1, 65535, False),
        (
            50721,
            "2i",
            9,
            tuple(t for v in matrix.ravel() for t in (round(v * 1000000), 1000000)),
            False,
        ),
        (50728, "2I", 3, (1, 1, 1, 1, 1, 1), False),
        (50778, "H", 1, 23, False),
    ]
    if path.exists():
        raise FileExistsError(path)
    tifffile.imwrite(
        path, bayer, photometric=32803, metadata=None, extratags=tags, rowsperstrip=480
    )


if __name__ == "__main__":
    import sys

    make_dng(Path(sys.argv[1]))
