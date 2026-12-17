"""Generate an offline visual comparison using only the saved Qt captures and measurements."""

import json
import sys
from base64 import b64encode
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
SCALES = (100, 125, 150, 200)
SYSTEMS = ("windows", "linux")
STAGES = ("beta", "anterior", "actual")
SELECT = (1, 2, 3, 2, 1, 0)


def read(path):
    return json.loads(path.read_bytes())


def light(path, info, scale):
    from math import ceil, floor

    from PIL import Image

    with Image.open(path) as img:
        ratio = scale / 100
        x, y, w, h = (info[k] for k in ("x", "y", "w", "h"))
        roi = (
            ceil((x + 2) * ratio),
            ceil((y + 4) * ratio),
            floor((x + w - 2) * ratio),
            min(img.height - 3, floor((y + h - 4) * ratio)),
        )
        assert 0 <= roi[0] < roi[2] <= img.width and 0 <= roi[1] < roi[3] <= img.height
        hist = img.crop(roi).convert("L").histogram()
        return sum(hist[128:])


def image(path, width, dpi):
    with Image.open(path) as img:
        assert img.format == "PNG"
        assert abs(img.width - width * dpi / 100) <= 1, (path, width, dpi, img.size)
        img.verify()
    return {
        "width": width,
        "src": "data:image/png;base64," + b64encode(path.read_bytes()).decode("ascii"),
    }


def measurements(root, dpi):
    record = read(root / "prueba.json")
    assert record["scale"] == dpi / 100
    result = {"panel": {}, "ajustes": {}, "diagnostico": {}}
    for width in (215, 280, 282, 450):
        row = next(
            r
            for r in record["sizes"]
            if r["index"] == (1800 if width == 282 else width)
        )
        name = root / f"panel-{width}.png"
        result["panel"][width] = {
            **image(name, row["page"][2], dpi),
            "fit": row["refresh"][2] >= row["needed"],
            "row": row["refresh"][1] <= row["drives"][1],
            "updated": record["tree"]["repeat"]["child"] == ["Antes"],
        }
    for test in record["navigation"]:
        if not test["arrows"]:
            continue
        arrows = result[test["key"]][test["requested"]] = {}
        for info in test["arrows"]:
            name = root / (info["button"] + ".png")
            direction = info["button"].rsplit("-", 1)[-1]
            arrows[direction] = {
                **image(name, test["width"], dpi),
                "steps": len(info["steps"]) - 1,
                "light": light(name, info, dpi),
                "reached": sum(
                    a == b for a, b in zip(SELECT, test["active"], strict=True)
                ),
            }
    return result


def render():
    data = {
        s: {
            scale: [
                measurements(HERE / "results" / s / str(scale) / stage, scale)
                for stage in STAGES
            ]
            for scale in SCALES
        }
        for s in SYSTEMS
    }
    template = (HERE / "vista.html").read_text(encoding="utf8")
    assert template.count("__JSON__") == 1
    return template.replace(
        "__JSON__", json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O")
    file = HERE / "comparar.html"
    if sys.argv[1:] == ["--check"]:
        assert file.read_bytes() == render().encode("utf8")
    elif len(sys.argv) == 1:
        file.write_text(render(), encoding="utf8", newline="\n")
    else:
        raise SystemExit("Solo se admite --check")
