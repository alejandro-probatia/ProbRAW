"""Collect unmodified screenshots and verify the exact pairs shown in the local comparison."""

import base64
import hashlib
import io
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
HTML = "ProbRAW-rutas.html"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def collect(root):
    rows = []
    shots = {}
    for system in ("windows", "linux"):
        path = root / system
        actual = json.loads((path / "paths.json").read_bytes())
        for kind, key in [
            ("s", "short"),
            ("i" * 36, "thin"),
            ("W" * 36, "wide"),
            ("W" * 70, "long"),
        ]:
            for size in actual[key]["sizes"]:
                directory = path / kind / "shots" / size
                hashes = {}
                for page in ("0", "1"):
                    hashes[page] = []
                    for stage in ("python", "previa/native", "native"):
                        data = (directory / (stage + page + ".png")).read_bytes()
                        tag = sha(data)
                        hashes[page].append(tag)
                        shots[tag] = base64.b64encode(data).decode()
                rows.append([system, key, size, hashes])
    return rows, shots


def summary(index):
    output = []
    for system, kind, size, pages in index:
        record = json.loads((HERE / "results" / system / "rutas.json").read_bytes())[
            kind
        ]
        scene = record["sizes"][size]
        pair = scene["comparison"]
        top = [pair[k]["dir_tree"][1] for k in ("beta", "previous", "native")]
        output.append(
            {
                "os": system,
                "kind": kind,
                "size": size,
                "actual": scene["requested"],
                "length": record["length"],
                "top": top,
                "tab": [
                    0,
                    scene["prior"]["0"]["different_pixels"],
                    scene["windows"]["0"]["different_pixels"],
                ],
                "before": 25 - len(pair["old_differences"]),
                "now": 25 - len(pair["differences"]),
                "pages": pages,
            }
        )
    return output


def render(index, shots):
    page = (HERE / "visor.html").read_text(encoding="utf8")
    return page.replace(
        "__CASES__", json.dumps(summary(index), separators=(",", ":"))
    ).replace("__IMAGES__", json.dumps(shots, separators=(",", ":")))


def verify(path):
    index = json.loads((HERE / "imagenes.json").read_bytes())
    assert len(index) == 16
    doc = path.read_text(encoding="utf8")
    shots = json.loads(doc.split("const png=")[1].split(";\n")[0])
    assert set(shots) == {
        k for *_, panes in index for tags in panes.values() for k in tags
    }
    assert doc == render(index, shots)
    assert {(s, t, size) for s, t, size, _ in index} == {
        (s, t, size)
        for s in ["windows", "linux"]
        for t in ["short", "long", "thin", "wide"]
        for size in ["1280x700", "1366x768"]
    }
    for system, key, size, pages in index:
        scene = json.loads((HERE / "results" / system / "rutas.json").read_bytes())[
            key
        ]["sizes"][size]
        w, h = map(int, scene["requested"].split("x"))
        assert set(pages) == {"0", "1"}
        for label, hashes in pages.items():
            proof = scene["comparison"]["frames"]["native" + label + ".png"]
            assert hashes[1:] == [proof["before"], proof["after"]]
            pixels = []
            for k in hashes:
                raw = base64.b64decode(shots[k], validate=True)
                assert sha(raw) == k
                with Image.open(io.BytesIO(raw)) as img:
                    assert img.size == (w, h)
                    pixels.append(np.array(img.convert("RGB")))
            for a, b, n in [
                (0, 1, scene["prior"][label]["different_pixels"]),
                (0, 2, scene["windows"][label]["different_pixels"]),
                (1, 2, proof["pixels"]),
            ]:
                assert int(np.count_nonzero((pixels[a] != pixels[b]).any(axis=2))) == n
    print(
        "Comparador de rutas. 16 casos, 96 capturas verificadas,",
        len(shots),
        "PNG únicos.",
    )


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit("CAPTURAS ENTREGA")
    index, shots = collect(Path(sys.argv[1]))
    dest = Path(sys.argv[2]) / HTML
    (HERE / "imagenes.json").write_text(
        json.dumps(index, indent=2) + "\n", encoding="utf8", newline="\n"
    )
    with dest.open("x", encoding="utf8", newline="\n") as f:
        f.write(render(index, shots))
    verify(dest)
