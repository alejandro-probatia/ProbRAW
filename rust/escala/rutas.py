"""Separate path handling in the beta from decoding the NEF itself."""

import json
import shutil
import sys
import tempfile
from pathlib import Path

from camara import RUST, SOURCE, launch

from probraw.raw.compat import open_rawpy, rawpy


def decode(value):
    try:
        with open_rawpy(value, unpack=True) as raw:
            return [raw.sizes.width, raw.sizes.height]
    except rawpy.LibRawFatalError as error:
        if "Input/output error" not in str(error):
            raise
        return "LibRawFatalError: Input/output error"


def run(output):
    source = RUST.parent / "testdata/raw/batch/AMG_20190709_TRASIEGO_0004.NEF"
    assert launch.sha(source) == SOURCE
    output.parent.mkdir(parents=True, exist_ok=True)
    assert str(output.parent).isascii() and not output.exists()
    data = {"source": SOURCE, "rawpy": rawpy.__version__, "folders": {}}
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        for name in ("Sesion", "Sesión"):
            image = Path(tmp) / name / "01_ORG" / "Camara.NEF"
            image.parent.mkdir(parents=True)
            shutil.copyfile(source, image)
            assert launch.sha(image) == SOURCE
            direct = decode(image)
            with image.open("rb") as stream:
                opened = decode(stream)
            assert launch.sha(image) == SOURCE
            data["folders"][name] = {"path": direct, "buffer": opened}
    assert launch.sha(source) == SOURCE
    with output.open("x", encoding="utf8", newline="\n") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)
        file.write("\n")
    print(data["folders"])


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Sin -O")
    run(Path(sys.argv[1]).resolve())
