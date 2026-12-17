"""Assemble the offline comparison from captured PNGs and verify their RGB differences."""

import argparse
import base64
import hashlib
import io
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
RELEASE = "sesiones-v6ls30zs"
VIEWER = "ProbRAW-sesiones.html"
SCREENS = ["abrir", "lista", "guardar", "recuperar", "cola"]
SIZES = ["1800x1020", "1440x900", "1366x768"]
LABELS = {
    "abrir": "Sesión recuperada",
    "lista": "Añadir a la cola dos veces",
    "guardar": "Guardar ajustes y metadatos",
    "recuperar": "Volver a abrir la sesión",
    "cola": "Cola restaurada",
    "0": "Sesión",
    "1": "Ajustar sin imagen",
    "2": "Cola de Revelado",
    "3": "Ajustar / Aplicar",
    "5": "Color y contraste",
    "6": "Nitidez",
    "7": "RAW y exportación",
    "ab": "Comparación A/B",
    "empty": "Sin muestras",
    "table": "Tabla de muestras",
    "cards": "Fichas",
    "curve": "Curva",
    "general": "General",
    "signature": "Firma / C2PA",
    "monitor": "Vista previa / monitor",
    "manual": "Perfil manual",
    "system": "Volver al perfil del sistema",
    "sesion": "Sesión",
    "ajustar": "Revelado",
    "menu-configuracion": "Menú Configuración",
    "menu-editar": "Menú Editar",
    "menu-icc": "Menú Perfil ICC",
    "menu-imagen": "Menú Ajustes de imagen",
    "menu-archivo": "Menú Archivo",
    "menu-vista": "Menú Vista",
    "menu-ayuda": "Menú Ayuda",
}


def read(p):
    return json.loads(p.read_bytes())


def records():
    for group, system, folder, source in [
        ("Windows · Sesión", "windows", "proyecto", "proyecto"),
        ("Ubuntu · Sesión", "linux", "evidence_linux/proyecto", "proyecto"),
    ]:
        data = read(HERE / "results" / system / (source + ".json"))["screens"]
        assert list(data) == SCREENS
        for key, row in data.items():
            yield (
                group,
                "1440x900",
                key,
                folder + "/{}-" + key + ".png",
                row["python"],
                row["rust"],
                row["pixels"],
            )
    for group, system, folder, source in [
        ("Windows · Escritorio", "windows", "win2", "visual"),
        ("Ubuntu · Escritorio", "linux", "linux2", "visual"),
        ("Windows · Primera serie", "windows", "primera/windows", "primera"),
        ("Ubuntu · Primera serie", "linux", "primera/linux", "primera"),
    ]:
        data = read(HERE / "results" / system / (source + ".json"))
        assert set(data) == set(SIZES)
        for size in SIZES:
            for key, row in data[size]["windows"].items():
                yield (
                    group,
                    size,
                    key,
                    folder + "/" + size + "/{}-" + key + ".png",
                    row["python_sha256"],
                    row["rust_sha256"],
                    row["different_pixels"],
                )
    for size, entries in read(HERE / "results/linux/general.json")["sizes"].items():
        for key, row in entries.items():
            yield (
                "Ubuntu X11 · Aplicación",
                size,
                key,
                "general/" + size + "/{}-" + key + ".png",
                row["python"],
                row["rust"],
                row["pixels"],
            )


def render(fetch):
    from PIL import Image, ImageChops

    shots = {}
    pairs = []
    for group, size, key, path, a, b, pixels in records():
        dims = []
        values = []
        for side, sha in (("python", a), ("rust", b)):
            data = fetch(path.format(side), sha)
            assert hashlib.sha256(data).hexdigest() == sha
            if sha not in shots:
                shots[sha] = base64.b64encode(data).decode("ascii")
            with Image.open(io.BytesIO(data)) as im:
                assert im.format == "PNG"
                dims.append(im.size)
                values.append(im.convert("RGB"))
        assert dims[0] == dims[1]
        r, g, blue = ImageChops.difference(*values).split()
        peak = ImageChops.lighter(r, ImageChops.lighter(g, blue))
        assert sum(peak.histogram()[1:]) == pixels, (group, size, key)
        pairs.append(
            {
                "group": group,
                "requested": size,
                "name": LABELS.get(key, key.capitalize()),
                "size": dims[0],
                "python": a,
                "rust": b,
                "count": pixels,
                "bounds": peak.getbbox(),
            }
        )
    html = (HERE.parent / "configuracion" / "visor.html").read_text(encoding="utf-8")
    page = html.replace("__PAIRS__", json.dumps(pairs, ensure_ascii=False)).replace(
        "__SHOTS__", json.dumps(shots)
    )
    return page, pairs, shots


def check(dest):
    page = dest.read_text(encoding="utf-8")
    start = "const shots="
    shots = json.loads(
        next(
            line[len(start) : -1]
            for line in page.splitlines()
            if line.startswith(start)
        )
    )
    rebuilt, _, _ = render(
        lambda path, sha: base64.b64decode(shots[sha], validate=True)
    )
    assert rebuilt == page


def create(folder, dest):
    page, pairs, shots = render(lambda path, sha: (folder / path).read_bytes())
    with dest.open("x", encoding="utf-8", newline="\n") as f:
        f.write(page)
    print(
        len(pairs),
        "pares,",
        sum(r["count"] == 0 for r in pairs),
        "idénticos,",
        len(shots),
        "PNG distintos",
    )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O")
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("folder", type=Path)
    args.add_argument(
        "out", nargs="?", type=Path, default=HERE.parent / "target" / RELEASE / VIEWER
    )
    options = args.parse_args()
    create(options.folder, options.out)
