"""Bundle the same-scale test captures locally. No original photograph is needed."""

import base64
import hashlib
import json
import sys
from pathlib import Path
from PIL import Image, ImageChops

HERE = Path(__file__).parent


def sha(data):
    return hashlib.sha256(data).hexdigest()


def capture(left, right, record):
    data = dict(record)
    with Image.open(left) as a, Image.open(right) as b:
        assert a.size == b.size == tuple(data["size"])
        r, g, blue = ImageChops.difference(a.convert("RGB"), b.convert("RGB")).split()
        delta = ImageChops.lighter(ImageChops.lighter(r, g), blue)
        assert data["pixels"] - delta.histogram()[0] == data["different_pixels"]
    for key, path in (("python", left), ("rust", right)):
        raw = path.read_bytes()
        expected = data.get(key + "_sha256", data.get("original_sha256"))
        assert sha(raw) == expected
        data[key] = "data:image/png;base64," + base64.b64encode(raw).decode()
    return data


def main(win, linux, shared, dest):
    sessions = []
    for system, root in [
        ("Windows", win),
        ("Linux", linux),
        ("Linux/sharedqt", shared),
    ]:
        results = HERE / "results" / system
        report = json.loads((results / "visual.json").read_bytes())
        records = {
            "s": capture(
                results / "original.png", results / "rust.png", report["preferences"]
            )
        }
        for size, item in report["layouts"].items():
            for i, window in item["windows"].items():
                records[size + "-" + i] = capture(
                    root / size / ("python" + i + ".png"),
                    root / size / ("native" + i + ".png"),
                    window,
                )
        assert len(records) == 22
        sessions.append(records)
    html = (
        (HERE / "viewer.html.in")
        .read_text("utf8")
        .replace("__DATA__", json.dumps(sessions))
    )
    dest.write_text(html, encoding="utf8", newline="\n")
    dest.with_suffix(".html.sha256").write_text(
        sha(dest.read_bytes()) + "  " + dest.name + "\n", encoding="utf8", newline="\n"
    )
    print(dest.name, sha(dest.read_bytes()))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O")
    main(*(Path(p).resolve() for p in sys.argv[1:]))
