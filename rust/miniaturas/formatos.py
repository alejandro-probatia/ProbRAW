"""Generate TIFFs with known samples, including a 45.75 MP RGB16 output."""

import zlib

import numpy as np
import tifffile as tif
from PIL import Image


def generate(series):
    y, x = np.mgrid[:301, :443]
    gray = ((x + 2 * y) % 256).astype("u1")
    colour = np.stack((gray, 255 - gray, (x * 2 + y) % 256), axis=-1).astype("u1")
    alpha = ((x + y) % 256).astype("u1")
    tif.imwrite(series / "A_gray.tiff", gray, metadata=None)
    tif.imwrite(
        series / "B_alpha.tiff",
        np.dstack((colour, alpha)),
        metadata=None,
        photometric="rgb",
        extrasamples="unassalpha",
    )
    tif.imwrite(
        series / "C_giro.tif",
        colour,
        metadata=None,
        photometric="rgb",
        extratags=[(274, "H", 1, 6, False)],
    )
    tif.imwrite(
        series / "D_gray16.tif", gray.astype("<u2") * 257, metadata=None, byteorder=">"
    )
    w, h = 8288, 5520
    # A single strip would exceed the TIFF decoder's default full-image limit.
    image = tif.memmap(
        series / "E_grande.tiff",
        shape=(h, w, 3),
        dtype="<u2",
        photometric="rgb",
        metadata=None,
        rowsperstrip=h,
    )
    for y0 in range(0, h, 80):
        yy, xx = np.ogrid[y0 : y0 + 80, :w]
        image[y0 : y0 + 80, :, 0] = (xx * 5 + yy * 2) % 65536
        image[y0 : y0 + 80, :, 1] = (yy * 9 + xx) % 65536
        image[y0 : y0 + 80, :, 2] = (65535 - xx - 3 * yy) % 65536
    image.flush()
    # Write the compressed twin with the colour channels reversed.
    # Keep the original single-strip values untouched.
    tif.imwrite(
        series / "F_bandas.tiff",
        (
            zlib.compress(image[y0 : y0 + 47, :, ::-1].copy().tobytes(), 1)
            for y0 in range(0, h, 47)
        ),
        shape=(h, w, 3),
        dtype="<u2",
        photometric="rgb",
        rowsperstrip=47,
        metadata=None,
        compression="deflate",
        maxworkers=1,
    )
    with tif.TiffFile(series / "F_bandas.tiff") as file:
        segments = file.pages[0].segments(maxworkers=1)
        for part, position, _ in segments:
            start = position[2]
            assert np.array_equal(part[0], image[start : start + 47, :, ::-1])
    del image
    tif.imwrite(
        series / "G_alpha16.tif",
        np.dstack((colour, 255 - alpha)).astype("<u2") * 257,
        metadata=None,
        photometric="rgb",
        extrasamples="unassalpha",
    )
    # A BMP payload tagged as a TIFF forces Qt's alternative image reader.
    Image.fromarray(colour[:117, :183]).save(series / "H_lector.tiff", format="BMP")
