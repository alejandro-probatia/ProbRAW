"""Check differences between two complete runs of the sample controls."""

import json
import sys
from hashlib import sha256
from pathlib import Path

from PIL import Image, ImageChops


def main(previous, current, out):
    def read(folder):
        return json.loads((folder / "prueba.json").read_bytes())

    a, b = read(previous), read(current)
    assert a["screens"] == b["screens"] and a["captures"].keys() == b["captures"].keys()
    rows = {}
    for name in a["captures"]:
        images = []
        for base, record in ((previous, a), (current, b)):
            path = base / name
            assert sha256(path.read_bytes()).hexdigest() == record["captures"][name]
            with Image.open(path) as im:
                images.append(im.convert("RGB"))
        assert images[0].size == images[1].size
        diff = ImageChops.difference(*images)
        data = diff.tobytes()
        changes = [
            i
            for i, p in enumerate(zip(data[::3], data[1::3], data[2::3], strict=True))
            if any(p)
        ]
        width = diff.width
        # Keep full-frame counts. Also check the left diagnostic panel in
        # isolation from the file name and paths in the right-hand editor.
        x = b["screens"][name[5:].rsplit("-", 1)[0]]["width"][2]
        rows[name] = {
            "previous": a["captures"][name],
            "current": b["captures"][name],
            "bounds": diff.getbbox(),
            "changed": len(changes),
            "left": sum(i % width < x for i in changes),
            "rows": sorted({i // width for i in changes}),
        }
        assert rows[name]["left"] == 0
    out.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Se necesitan aserciones")
    main(*map(Path, sys.argv[1:]))
