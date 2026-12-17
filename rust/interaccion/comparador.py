"""Comparador de ventanas y gráficas a tamaño original, sin recursos de red."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
sys.path.insert(0,str(RUST))
from mediciones import visor

VIEWER = "probraw-interaccion-gi8gs8zf.html"
LENGTHS = [736, 736, 43, 18, 18, 18, 9]
SERIES = ("x11", "interaccion", "serie1", "serie2", "inicial")
LABELS = {
    "vacio": "Inicio",
    "sin-region": "Actualizar sin región",
    "auto-sin-region": "Nitidez sin región",
    "reinicio": "Limpiar avisos",
    "seleccionar": "Seleccionar borde",
    "arrastre": "Arrastrar sobre el borde",
    "medida": "Resultado · ESF",
    "lsf": "Resultado · LSF",
    "mtf": "Resultado · MTF",
    "ca": "Resultado · CA lateral",
    "metricas": "Tabla de métricas",
    "ampliada": "Ampliar gráfica",
    "auto": "Nitidez automática",
    "otro-panel": "Cambiar a Color y contraste",
    "regreso": "Volver a Nitidez",
    "limpio": "Limpiar medición",
    "uniforme": "Región sin contraste",
    "ultimo": "Limpiar error",
}


def records():
    # The complete widget matrix is identical. comprobar.py also compares
    # every case in this build's two reports against the original matrix.
    yield from (row for row in visor.records() if row[0] < 2)
    for index, name in enumerate(SERIES, 2):
        data = json.loads((HERE / "results/linux" / (name + ".json")).read_bytes())
        for size, views in data["sizes"].items():
            for kind, row in views.items():
                file = f"{name}/{size}/{{}}-{kind}.png"
                yield index, f"{size}-{kind}", file, list(map(int, size.split("x"))), row["pixels"], "png", [row["python"], row["rust"]]


def template():
    html = visor.template()
    html = html.replace("Nitidez y ventana completa", "Medición de un borde y nitidez")
    html = html.replace("1.516 comparaciones · 1.472 gráficas, 43 ventanas y una diferencia corregida",
                        "1.578 comparaciones · 1.472 gráficas, 43 vistas generales y 63 estados del editor")
    html = html.replace("<option selected>Linux WSL2 · X11 privado</option><option>Linux WSL2 · Antes de la corrección</option>",
                        """<option>Linux WSL2 · Ventanas completas</option>
<option selected>Linux WSL2 · Medir un borde</option>
<option>Linux WSL2 · Prueba intermedia</option>
<option>Linux WSL2 · Repetición intermedia</option>
<option>Linux WSL2 · Antes de la corrección</option>""")
    html = html.replace("const samples=", "const interaction=Object.entries(" + json.dumps(LABELS, ensure_ascii=False) + ");\nconst samples=")
    html = html.replace("choices(view,xviews.filter", "choices(view,(n===2?xviews:interaction).filter")
    html = html.replace('system?"nitidez":view.value', 'system?(n===2?"nitidez":"medida"):view.value')
    a = html.index('<p class="hint">')
    b = html.index("</p>", a)
    return html[:a] + """<p class="hint">Arrastra la línea o usa las flechas. Python queda a la izquierda y Rust a la derecha.
Para revisar el cambio, selecciona «Antes de la corrección» y después «Medir un borde». Fíjate en el marco azul y en el tamaño de la región.
La comparación cuenta cada píxel, incluidas las cifras de tiempo que pueden variar entre ejecuciones. La escala 1∶1 permite desplazarse por la ventana completa.""" + html[b:]


def create(folder, dest):
    images, pairs = {}, [{} for _ in LENGTHS]
    for index, key, file, size, delta, _, _ in records():
        info = dict(size=size, different_pixels=delta)
        for side in ("python", "rust"):
            data = (folder / file.format(side)).read_bytes()
            digest = hashlib.sha256(data).hexdigest()
            if digest not in images:
                images[digest] = "data:image/png;base64," + base64.b64encode(data).decode("ascii")
            info[side] = digest
        pairs[index][key] = info
    assert list(map(len,pairs)) == LENGTHS
    result = template().replace("__PAIRS__", json.dumps(pairs)).replace("__IMAGES__", json.dumps(images))
    with dest.open("x", encoding="utf-8", newline="\n") as f:
        f.write(result)
    print(sum(map(len, pairs)), "parejas", len(images), "PNG únicos")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("dest", type=Path, nargs="?", default=RUST / "target" / VIEWER)
    args = parser.parse_args()
    create(args.folder, args.dest)
