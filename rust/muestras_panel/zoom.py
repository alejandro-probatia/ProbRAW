"""Check the actual scale against both the fit geometry and the screenshot labels."""

import base64
import hashlib
import io
import json
import math
import sys
from pathlib import Path

from PIL import Image

SINGLE = ("3", "5", "6", "7", "curve", "empty", "table", "cards")
PAGES = (*SINGLE, "ab")


def read(path):
    return json.loads(path.read_bytes())


def crop(raw, expected, rect):
    assert hashlib.sha256(raw).hexdigest() == expected
    x, y, w, h = rect
    with Image.open(io.BytesIO(raw)) as source:
        pixels = source.convert("RGB").crop((x, y, x + w, y + h))
        assert pixels.getextrema()[0][1] > pixels.getextrema()[0][0]
        return hashlib.sha256(pixels.tobytes()).hexdigest()


def regions(window, values, beta, fetch):
    # Keep the full label rectangle, including any neighbouring panel pixels.
    # The intersection additionally checks what remains visible in the toolbar.
    results = {}
    x, _, w, _ = window["native"]["viewer_toolbar"]
    visible = min(beta[2], x + w - beta[0])
    assert visible in (38, 52)
    for label in PAGES:
        rect = values["ab" if label == "ab" else "3"]["rect"]
        pair = window["windows"][label]
        entry = {}
        for side, box in (("rust", rect), ("python", beta)):
            expected = pair[side + "_sha256"]
            raw = fetch(side + "-" + label + ".png", expected)
            entry[side] = crop(raw, expected, box)
            if side == "python":
                visible_box = [beta[0], beta[1], visible, beta[3]]
                entry["visible"] = crop(raw, expected, visible_box)
        results[label] = entry
    return results


def check_gallery(html, results):
    (line,) = (
        row
        for row in html.read_text(encoding="utf-8").splitlines()
        if row.startswith("const shots=")
    )
    shots = json.loads(line[len("const shots=") : -1])
    for system in ("windows", "linux"):
        folder = results / system
        scales = read(folder / "zoom.json")
        for size, window in read(folder / "visual.json").items():
            q = scales[size]
            actual = regions(
                window,
                q["qt"],
                q["beta"][0],
                lambda name, sha: base64.b64decode(shots[sha], validate=True),
            )
            assert actual == q["regions"]


def capture(probe, folder):
    shots = read(folder / "visual.json")
    results = {}
    for size, window in shots.items():
        base = probe / size
        values = {
            k: read(base / f"scale_{k}.json")
            for k in ("3", "curve", "empty", "table", "cards", "ab")
        }
        (beta,) = (
            row
            for row in read(base / "py_b.json")
            if row[4] == "QLabel" and row[5].endswith("%") and len(row[5]) <= 5
        )
        crops = regions(
            window,
            values,
            beta[:4],
            lambda name, sha, size=size: (folder / size / name).read_bytes(),
        )
        results[size] = {"qt": values, "beta": [beta[:4], beta[5]], "regions": crops}
    (folder / "zoom.json").write_text(
        json.dumps(results, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )


def verify_zoom(folder):
    shots = read(folder / "visual.json")
    measurements = read(folder / "zoom.json")
    assert set(shots) == set(measurements) and len(shots) == 4
    for size, record in measurements.items():
        target = shots[size]["native"]
        x, _, width, height = target["image_result_single"]
        values = record["qt"]
        assert set(values) == {"3", "curve", "empty", "cards", "table", "ab"}
        assert all(values[k] == values["3"] for k in values if k != "ab")
        assert values["3"]["port"] == [width, height]
        for k, item in values.items():
            w, h = item["port"]
            assert item["source"] == [720, 480]
            a, gap, b = item["split"]
            if k == "ab":
                assert (
                    a + gap + b == width
                    and gap == 3
                    and abs(a - b) <= 1
                    and 0 < h < height
                )
            else:
                assert a == 0 and w == width
            assert b == w
            ratio = min(w / 720, h / 480)
            assert math.isclose(item["scale"], ratio, rel_tol=1e-12)
            assert all(
                math.isclose(n / m, ratio, rel_tol=1e-12)
                for n, m in zip(item["draw"], item["source"], strict=True)
            )
            assert item["label"] == f"{round(100 * ratio)}%" != "100%"
            assert item["rect"] == [
                x + width - 59,
                target["viewer_toolbar"][1] + 5,
                52,
                30,
            ]
        assert record["beta"][1] == "100%"
        regions = record["regions"]
        assert set(regions) == set(PAGES)
        assert len({v["visible"] for v in regions.values()}) == 1
        assert len({regions[k]["rust"] for k in SINGLE}) == 1
        assert regions["ab"]["rust"] != regions["3"]["rust"]
        if width != 602:
            assert record["beta"][0] == values["3"]["rect"]
            assert len({v["python"] for v in regions.values()}) == 1
        else:
            # The beta label extends beyond the toolbar on the narrow window.
            assert record["beta"][0][0] + 52 > x + width
        print(
            folder.name,
            size,
            "Ajustar",
            values["3"]["label"],
            "A/B",
            values["ab"]["label"],
        )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Sin -O")
    probe, folder = map(Path, sys.argv[1:])
    capture(probe, folder)
    verify_zoom(folder)
