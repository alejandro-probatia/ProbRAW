"""Characterize the Python TIFF writer without changing the recorded CLI cases."""
import hashlib
import json
from pathlib import Path
import tempfile

import numpy as np
import tifffile

from probraw.core import utils


def digest(data):
    return hashlib.sha256(data).hexdigest()


def tiff_reference():
    source = tifffile.imread(Path(__file__).with_name("images") / "ramp.tiff")
    rgb = source.astype(np.float32) / np.float32(65535)
    # IEEE-754 ties include both even and odd integer parts, plus clipped values.
    rgb[0, :3] = np.array([[-1, 0, 0.5], [1.5, 2.5, 32767.5],
                           [65534.5, 65535, 70000]], np.float32) / np.float32(65535)
    expected = source.copy()
    expected[0, :3] = [[0, 0, 0], [2, 2, 32768], [65534, 65535, 65535]]
    profile = b"ProbRAW test tag\x00\xff"
    result = {}
    with tempfile.TemporaryDirectory(prefix="probraw-tiff-") as work:
        for compression in ("none", "zip", "lzw", "jpeg", "zstd"):
            out = Path(work) / f"{compression}.tiff"
            utils.write_tiff16(out, rgb, icc_profile=profile, compression=compression, maxworkers=1)
            with tifffile.TiffFile(out) as tif:
                page = tif.pages[0]
                actual = page.asarray()
                if (len(tif.pages) != 1 or page.tags[34675].value != profile
                        or page.dtype != np.uint16 or actual.shape != expected.shape):
                    raise ValueError(f"Unexpected ICC tag or image layout for {compression}")
                # JPEG is stored as 12-bit YCbCr despite decoding into a uint16 array.
                # Pin the decoded bytes too, including every difference from the input.
                error = np.abs(actual.astype(np.int32) - expected.astype(np.int32))
                if compression != "jpeg" and error.any():
                    raise ValueError(f"Loss of input data for {compression}")
                result[compression] = dict(
                    sha256=digest(out.read_bytes()), code=int(page.compression),
                    pixels_sha256=digest(actual.tobytes()), size=out.stat().st_size,
                    bits=page.bitspersample, photometric=page.photometric.name,
                    changed_samples=int(np.count_nonzero(error)), max_error=int(error.max()),
                )
    return result


def quantization_reference():
    # At and beyond the sample threshold, including a multi-row last block.
    result = {}
    levels = np.arange(65535, dtype=np.float32) + np.float32(0.5)
    levels /= np.float32(65535)
    for height, width in ((2000, 2000), (2001, 2000), (2049, 2048)):
        values = np.resize(levels, (height, width))
        pixels = utils._quantize_float_to_uint16_tiled(values)
        result[f"{height}x{width}"] = digest(pixels.tobytes())
    return result


def compression_reference():
    functions = {f.__name__: f for f in (utils.normalize_tiff_compression,
                                         utils.tiff_compression_for_metadata)}
    lines = Path(__file__).with_name("compression.jsonl").read_text(encoding="utf-8").splitlines()
    results = []
    for line in lines:
        data = json.loads(line)
        try:
            data["result"] = functions[data["fn"]](*data["args"])
        except ValueError as err:
            data["error"] = [type(err).__name__, str(err)]
        results.append(data)
    return dict(cases=len(results), errors=sum("error" in row for row in results),
                sha256=digest(json.dumps(results, ensure_ascii=False).encode()))


def reference():
    return dict(compression=compression_reference(), tiff=tiff_reference(),
                quantization=quantization_reference())


if __name__ == "__main__":
    print(json.dumps(reference(), ensure_ascii=False, indent=2))
