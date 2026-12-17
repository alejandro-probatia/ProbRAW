"""Compare every RGB channel of the photographs as drawn by their real widgets."""

import argparse
import hashlib
import json
from pathlib import Path

from PIL import Image, ImageChops


def compare(directory):
    data = json.loads((directory / "color.json").read_bytes())
    views = {}
    for label, _, _ in data["steps"]:
        for side in ("solo", "antes", "despues"):
            if side not in data["python"]["states"][label]:
                continue
            key = f"{label}-{side}"
            entry = {}
            samples = []
            for kind in ("python", "rust"):
                file = directory / f"{kind}-{key}.png"
                entry[kind] = hashlib.sha256(file.read_bytes()).hexdigest()
                with Image.open(file) as im:
                    assert im.format == "PNG"
                    assert list(im.size) == data[kind]["states"][label][side]["size"]
                    samples.append(im.convert("RGB"))
            assert samples[0].size == samples[1].size
            dif = ImageChops.difference(*samples)
            r, g, b = dif.split()
            peak = ImageChops.lighter(r, ImageChops.lighter(g, b))
            views[key] = dict(
                **entry,
                dimensions=list(peak.size),
                pixels=sum(peak.histogram()[1:]),
                bounds=peak.getbbox(),
                maximum=peak.getextrema()[1],
            )
    return views


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar Python sin -O")
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("directory", type=Path)
    args.add_argument("destination", type=Path)
    opts = args.parse_args()
    pairs = compare(opts.directory)
    with opts.destination.open("x", encoding="utf-8", newline="\n") as f:
        json.dump(pairs, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(len(pairs), "imágenes comparadas")
    raise SystemExit(int(any(v["pixels"] for v in pairs.values())))
