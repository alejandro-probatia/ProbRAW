"""Rebuild the local galleries and verify every embedded ICC image."""

import base64
import hashlib
import io
import json
import sys
from pathlib import Path

from PIL import Image, ImageChops

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from muestras_panel.comparar import read
from panel_icc.revision import full_tab

GALLERY = "ProbRAW-calibracion.html"


def sha(content):
    return hashlib.sha256(content).hexdigest()


def render(dest, source=None):
    template = (HERE / "panel.html").read_text(encoding="utf-8")
    parts = template.split("__DATA__")
    if source is None:
        doc = dest.read_text(encoding="utf-8")
        assert doc.startswith(parts[0]) and doc.endswith(parts[1])
        original = json.loads(doc[len(parts[0]) : -len(parts[1])])
    images = {}
    for system in ("windows", "linux"):
        folder = HERE / "results" / system
        gallery = images[system] = {}
        beta = read(folder / "referencia.json")
        previous = read(folder / "anterior.json")
        current = read(folder / "icc.json")
        result = read(folder / "capturas.json")
        for name in beta:
            scene = gallery[name] = {}
            counts = scene["changed"] = {}
            pairs = {}
            for side, data in (("beta", beta), ("old", previous), ("current", current)):
                beta_side = side == "beta"
                screen = data[name] if beta_side else data["screens"][name]
                payload = scene[side] = {
                    "size": screen["profile"][:3],
                    "scroll": screen["profile"][6],
                    "tab": full_tab(screen),
                    "images": {},
                }
                tags = ["choice", "reference", "options", "manual"]
                if not beta_side:
                    tags += ["filename", "description"]
                    payload["extra"] = screen["long"][6]
                for tag in tags:
                    file = ("python" if beta_side else "rust") + f"-{name}-{tag}.png"
                    if source:
                        root = source if system == "windows" else source / "ubuntu"
                        raw = (
                            root / ("inicial2" if side == "old" else "nuevo2") / file
                        ).read_bytes()
                    else:
                        raw = base64.b64decode(
                            original[system][name][side]["images"][tag], validate=True
                        )
                    assert sha(raw) == (result if beta_side else data["captures"])[file]
                    with Image.open(io.BytesIO(raw)) as img:
                        assert img.format == "PNG" and img.width == screen["profile"][2]
                        if side != "old":
                            pairs.setdefault(tag, []).append(img.convert("RGB"))
                    payload["images"][tag] = base64.b64encode(raw).decode("ascii")
            for tag in ("choice", "reference", "options", "manual"):
                a, b = pairs[tag]
                if a.size != b.size:
                    assert name in ("1280-0", "1366-0") and a.width == b.width
                    counts[tag] = None
                else:
                    r, g, blue = ImageChops.difference(a, b).split()
                    counts[tag] = sum(
                        ImageChops.lighter(r, ImageChops.lighter(g, blue)).histogram()[
                            1:
                        ]
                    )
        assert len(result) == 44
        all_counts = [
            n for sheet in gallery.values() for n in sheet["changed"].values()
        ]
        print(
            system,
            "· Comparación ICC",
            len(all_counts),
            "pares,",
            all_counts.count(0),
            "exactos,",
            all_counts.count(None),
            "de distinta altura.",
        )
    page = template.replace("__DATA__", json.dumps(images, separators=(",", ":")))
    if source:
        with dest.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(page)
    else:
        assert page == doc


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Sin -O")
    from comprobar import HTML, RELEASE, pantallas, records, viewer

    source = Path(sys.argv[1])
    render(RELEASE / GALLERY, source)
    pantallas.HERE = HERE
    pantallas.render(RELEASE / pantallas.HTML, source)
    viewer.create(source, RELEASE / HTML, records())
