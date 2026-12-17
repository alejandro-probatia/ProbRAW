"""Compare full windows, isolated image viewports and reference chart overlays."""

import argparse
import base64
import io
import json
import sys
from pathlib import Path

from PIL import Image, ImageChops

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
sys.path.insert(0, str(RUST))
from escala import pantallas
from monitor import comparador as viewer

HTML = "ProbRAW-muestras.html"
RELEASE = RUST / "target/muestras-4v9j22ui"


def read(path):
    return json.loads(path.read_bytes())


def records():
    for system, platform, base in (
        ("windows", "Windows", ""),
        ("linux", "Ubuntu", "ubuntu/"),
    ):
        folder = HERE / "results" / system
        for size, layout in read(folder / "visual.json").items():
            for name, pair in layout["windows"].items():
                yield (
                    f"{platform} · Escritorio",
                    size,
                    name,
                    base + system + "/" + size + "/{}-" + name + ".png",
                    pair["python_sha256"],
                    pair["rust_sha256"],
                    pair["different_pixels"],
                )
        names = (
            "Cambio inmediato",
            "Arrastre y zoom",
            "Controles a 75 ms",
            "Grupo a 75 ms",
            "Controles sin pausa",
            "Cambio a 140 ms",
            "Grupo sin pausa",
            "Cambio a 500 ms",
        )
        for index, caption in enumerate(names):
            case = read(folder / f"serie{index}.json")
            for field, kind, suffix in [
                ("screens", "Ventana", ""),
                ("photos", "Imagen", "-solo"),
            ]:
                for label, _, _ in case["steps"]:
                    pair = case[field][label]
                    size = "×".join(map(str, pair["dimensions"]))
                    yield (
                        f"{platform} · {kind} · {caption}",
                        size,
                        label,
                        base + "export" + str(index) + "/{}-" + label + suffix + ".png",
                        pair["python"],
                        pair["rust"],
                        pair["pixels"],
                    )
        tests = read(folder / "actual.json")
        for key in sorted(k for k in tests if k.startswith("ext-chart-")):
            pair = tests[key]
            if "overlay.png" not in pair["rust"]["outputs"]:
                continue
            yield (
                f"{platform} · Cartas",
                "720x480",
                key[10:].replace("-", " "),
                base + "consola/" + key + "/{}/overlay.png",
                pair["python"]["outputs"]["overlay.png"],
                pair["rust"]["outputs"]["overlay.png"],
                0,
            )


PANEL = "ProbRAW-fichas.html"


def cards(source=None):
    """Keep the previous Rust UI separate from the Python comparisons."""
    target = RELEASE / PANEL
    if source is None:
        page = target.read_text(encoding="utf-8")
        (line,) = (ln for ln in page.splitlines() if ln.startswith("const shots="))
        shots = json.loads(line[len("const shots=") : -1])

    def fetch(path, sha):
        if source is not None:
            return (source / path).read_bytes()
        return base64.b64decode(shots[sha], validate=True)

    def pair_data(path, sha):
        return fetch(
            path.replace("/python/", "/anterior/").replace("/rust/", "/panel/"), sha
        )

    rows = []
    for system, title, root in (
        ("windows", "Windows", "."),
        ("linux", "Ubuntu", "ubuntu"),
    ):
        folder = HERE / "results" / system
        before, after = [
            read(folder / f"{name}.json") for name in ("anterior", "panel")
        ]
        for name, info in after["screens"].items():
            width, height, panel, _ = info["width"]
            label = f"{width} × {height} · Panel de {panel} px"
            for pos, caption in (("top", "Fichas"), ("end", "Acciones")):
                key = "rust-" + name + "-" + pos + ".png"
                paths = root + "/{}/" + key
                hashes = [record["captures"][key] for record in (before, after)]
                imgs = []
                for side, sha in zip(("python", "rust"), hashes, strict=True):
                    with Image.open(
                        io.BytesIO(pair_data(paths.format(side), sha))
                    ) as im:
                        assert im.size == (width, height)
                        imgs.append(im.convert("RGB"))
                r, g, b = ImageChops.difference(*imgs).split()
                changed = sum(
                    ImageChops.lighter(r, ImageChops.lighter(g, b)).histogram()[1:]
                )
                assert changed
                rows.append(
                    (title + " · " + caption, label, name, paths, *hashes, changed)
                )
    assert len(rows) == 32
    rendered, _, _ = viewer.render(pair_data, rows)
    head, body = rendered.split("const shots=", 1)
    rendered = (
        head.replace("Rust", "Rust actual").replace("Python", "Rust anterior")
        + "const shots="
        + body
    )
    if source is None:
        assert rendered == page
    else:
        with target.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(rendered)
    print("32 comparaciones de Muestras con la entrega anterior.")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Sin -O")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    opts = parser.parse_args()
    pantallas.HERE = HERE
    pantallas.render(RELEASE / pantallas.HTML, opts.source)
    viewer.create(opts.source, RELEASE / HTML, records())
    cards(opts.source)
