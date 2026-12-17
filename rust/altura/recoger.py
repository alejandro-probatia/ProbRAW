"""Collect both native heights and compare only full frames of identical size."""

import hashlib
import json
import shutil
import sys
from pathlib import Path

from PIL import Image, ImageChops


def read(path):
    return json.loads(path.read_bytes())


def gather(layout, probe, out):
    records = {}
    out.mkdir(parents=True)
    for request in ("1800x1020", "1440x900", "1366x768", "1280x700"):
        f = layout / request
        data = read(f / "comparison.json")
        size = data["requested"]
        assert list(map(int, size.split("x"))) == data["windows"]["0"]["size"]
        dest = out / size
        dest.mkdir()
        if size != request:
            compact = read(f / "compact/result.json")
            assert compact["reference"] == size and compact["requested"] == request
            data["compact"] = compact
            short = out / request
            short.mkdir()
            for key in compact["images"]:
                shutil.copyfile(
                    f / "compact" / f"native{key}.png", short / f"rust-{key}.png"
                )
        lab = read(probe / size / "lab.json")
        data["lab"] = lab
        for key, value in lab["visual"].items():
            data["windows"][key] = {
                "size": data["windows"]["0"]["size"],
                "pixels": value["pixels"],
                "different_pixels": value["changed"],
            }
        for key, pair in data["windows"].items():
            source, stem = (
                (f, key) if key.isdigit() else (probe / size, "samples_" + key)
            )
            frames = []
            for prefix, tag in (("python", "python"), ("native", "rust")):
                image = source / (prefix + stem + ".png")
                pair[tag + "_sha256"] = hashlib.sha256(image.read_bytes()).hexdigest()
                with Image.open(image) as im:
                    assert list(im.size) == pair["size"]
                    frames.append(im.convert("RGB"))
                shutil.copyfile(image, dest / (tag + "-" + key + ".png"))
            r, g, b = ImageChops.difference(*frames).split()
            peak = ImageChops.lighter(ImageChops.lighter(r, g), b)
            assert sum(peak.histogram()[1:]) == pair["different_pixels"]
        records[size] = data
        print(
            request,
            size,
            [
                key
                for key, value in data["windows"].items()
                if value["different_pixels"]
            ],
            list(data["differences"]),
        )
    (out / "visual.json").write_text(
        json.dumps(records, indent=2, ensure_ascii=False) + "\n",
        encoding="utf8",
        newline="\n",
    )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Sin -O")
    gather(*map(Path, sys.argv[1:]))
