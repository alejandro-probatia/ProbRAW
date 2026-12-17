"""Galería sin red para inspeccionar el panel con la anchura real de Qt."""

import argparse
import base64
import hashlib
import json
from io import BytesIO
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
HTML = "ProbRAW-formulario.html"
TEMPLATE = HERE / "comparar.html"
RESULTS = HERE / "results"
CONTROLS = (
    "recipe",
    "method",
    "border",
    "color",
    "four",
    "black",
    "compression",
    "workers",
)
WIDTHS = [370, 280, 320, 360, 371, 380, 420, 465, 470, 520, 640, 680, 930, 370]
SIDES = ("beta", "anterior", "actual")
SYSTEMS = ("windows", "linux")


def read(path):
    return json.loads(path.read_bytes())


def analyse(images):
    result = {}
    used = set()
    for system in SYSTEMS:
        source = [read(RESULTS / system / (key + ".json"))["series"] for key in SIDES]
        for rows in source:
            assert [r["width"] for r in rows] == WIDTHS
            assert rows[0]["sha256"] == rows[-1]["sha256"]
        result[system] = []
        for width, frames in zip(WIDTHS, zip(*source, strict=True), strict=True):
            report = []
            first = frames[0]
            for frame in frames:
                digest = frame["sha256"]
                raw = base64.b64decode(images[digest], validate=True)
                assert hashlib.sha256(raw).hexdigest() == digest
                used.add(digest)
                with Image.open(BytesIO(raw)) as image:
                    assert image.format == "PNG" and image.size == (
                        width,
                        692 if system == "windows" else 702,
                    )
                    colors = np.array(image.convert("RGB"))
                if not report:
                    reference = colors
                assert reference.shape == colors.shape
                changed = int(np.any(colors != reference, axis=2).sum())
                boxes = sum(first[k] == frame[k] for k in CONTROLS)
                actions = sum(
                    a["box"] == b["box"]
                    for a, b in zip(first["buttons"], frame["buttons"], strict=True)
                )
                report.append(
                    {
                        "hash": digest,
                        "width": width,
                        "height": colors.shape[0],
                        "overflow": frame["scroll"],
                        "different": changed,
                        "geometry": boxes + actions,
                        "clear": frame["clear"][1:3],
                        "reset": frame["buttons"][2]["hit"],
                    }
                )
            result[system].append(report)
    assert used == images.keys()
    return result


def render(report, images):
    template = TEMPLATE.read_text(encoding="utf8")
    return template.replace(
        "{{METRICS}}", json.dumps(report, separators=(",", ":"))
    ).replace("{{IMAGES}}", json.dumps(images, sort_keys=True, separators=(",", ":")))


def verify(path=None):
    rows = read(RESULTS / "paneles.json")
    if path is not None:
        page = path.read_text(encoding="utf8")
        images = json.JSONDecoder().raw_decode(page.split("const images = ", 1)[1])[0]
        assert rows == analyse(images)
        assert page == render(rows, images)
    for system in SYSTEMS:
        actual = rows[system]
        assert len(actual) == len(WIDTHS)
        for i, case in enumerate(actual):
            assert len(case) == 3
            for frame, side in zip(case, SIDES, strict=True):
                original = read(RESULTS / system / (side + ".json"))["series"][i]
                assert (
                    original["sha256"] == frame["hash"] and frame["width"] == WIDTHS[i]
                )
                assert frame["overflow"] == original["scroll"]
            beta, _previous, now = case
            assert not beta["different"] and beta["geometry"] == 11
            assert now["clear"] == [22, 18] and now["reset"] and not now["overflow"]
            if not beta["overflow"]:
                assert now["geometry"] == 11
        assert actual[0] == actual[-1]
        for label, subset in [("370", [actual[0]]), ("13 anchuras", actual[:-1])]:
            print(
                system,
                label,
                [sum(case[i]["different"] for case in subset) for i in [1, 2]],
            )
    return any(c[-1]["different"] for cases in rows.values() for c in cases)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument(
        "shots",
        type=Path,
        nargs=6,
        help="Carpetas de la beta, versión anterior y actual, primero Windows y luego Ubuntu.",
    )
    opts = parser.parse_args()
    images = {}
    for folder, (system, side) in zip(
        opts.shots, [(s, v) for s in SYSTEMS for v in SIDES], strict=True
    ):
        for r in read(folder / "prueba.json")["series"]:
            raw = (folder / r["file"]).read_bytes()
            images[r["sha256"]] = base64.b64encode(raw).decode("ascii")
    report = analyse(images)
    for p, data in [
        (opts.out, render(report, images)),
        (RESULTS / "paneles.json", json.dumps(report, indent=2) + "\n"),
    ]:
        if p.exists():
            assert data == p.read_text(encoding="utf8")
        else:
            with p.open("x", encoding="utf8", newline="\n") as f:
                f.write(data)
    verify(opts.out)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O")
    main()
