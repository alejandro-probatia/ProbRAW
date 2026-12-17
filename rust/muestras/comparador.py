"""Construye un comparador local con las capturas completas del ensayo."""

import argparse
import base64
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
sys.path.insert(0, str(RUST))
from interaccion.comparador import LABELS as EDGE

VIEWER = "probraw-muestras-qaatre9e.html"
FOLDERS = ("windows", "linux", "general", "real", "control", "nitidez", "mtf_control")
COUNTS = [36, 36, 43, 35, 35, 18, 18]
SAMPLES = {
    "inicio": "Imagen abierta",
    "activo": "Activar Lab desde el visor",
    "panel": "Diagnóstico y muestras",
    "primera": "Lectura de 5×5",
    "reposo": "Primera lectura en reposo",
    "grupo": "Crear conjunto",
    "nuevo": "Conjunto nuevo",
    "segunda": "Segunda lectura",
    "dos": "Dos muestras en reposo",
    "referencia": "Cambio de referencia",
    "fichas": "Vista de fichas",
    "tabla": "Volver a la tabla",
    "grafico": "Gráfico a*b* ampliado",
    "nombre": "Renombrar la primera muestra",
    "matriz": "Elegir 17×17",
    "tercera": "Lectura de 17×17",
    "tres": "Tres muestras en reposo",
    "inactivo": "Desactivar Lab",
    "seleccion": "Seleccionar una fila",
    "eliminar": "Eliminar selección",
    "deshacer": "Deshacer",
    "rehacer": "Rehacer",
    "limpiar": "Limpiar tomas",
    "sin_seleccion": "Eliminar sin selección",
    "sin_marcador": "Color sin selección",
    "precision": "Aviso sin lecturas",
    "matriz_uno": "Elegir 1×1",
    "individual": "Lectura de 1×1",
    "individual_reposo": "Lectura de 1×1 en reposo",
    "advertencia": "Aviso con lectura",
    "color": "Selector de color",
    "cancelar": "Cancelar cambio",
    "amarillo": "Elegir el amarillo",
    "marcador": "Resultado del cambio de color",
    "vacio": "Limpiar el conjunto",
}


def records():
    for index, name in enumerate(FOLDERS):
        path = (
            HERE
            / "results"
            / (name + "/visual.json" if index < 2 else "linux/" + name + ".json")
        )
        report = json.loads(path.read_bytes())
        for size, items in (report if index < 2 else report["sizes"]).items():
            for kind, v in (items["windows"] if index < 2 else items).items():
                row = {
                    "size": v["size"] if index < 2 else list(map(int, size.split("x"))),
                    "different_pixels": v["different_pixels"]
                    if index < 2
                    else v["pixels"],
                }
                for side in ("python", "rust"):
                    row[side] = v[side + "_sha256" if index < 2 else side]
                yield index, f"{size}-{kind}", f"{name}/{size}/{{}}-{kind}.png", row


def template():
    html = (RUST / "plataformas/visor.html").read_text(encoding="utf-8")

    def section(start, stop, content):
        nonlocal html
        a = html.index(start)
        b = html.index(stop, a)
        html = html[:a] + content + html[b:]

    section(
        "<h1>",
        "</small>",
        "<h1>ProbRAW · Muestras de color y nitidez</h1><small>Versión 0.4.4 · 221 comparaciones · Ventanas completas a la misma escala",
    )
    section(
        '<select id="os">',
        "</select>",
        """<select id="os"><option>Windows · Qt</option><option>Linux WSL2 · Qt</option><option>Linux WSL2 · General</option><option selected>Linux WSL2 · Muestras</option><option>Linux WSL2 · Muestras con hora fija</option><option>Linux WSL2 · Nitidez</option><option>Linux WSL2 · Nitidez con hora fija</option>""",
    )
    section(
        '<p class="hint">',
        "</p>",
        """<p class="hint">Arrastra la línea o usa las flechas. Python queda a la izquierda y Rust a la derecha. La cabecera indica el tamaño real. Las dos series de Qt incluyen cinco vistas instrumentadas por tamaño. Las otras series usan los ejecutables completos en una pantalla privada. El recuento incluye las duraciones y los mensajes de guardado.""",
    )
    html = html.replace("Configuracion", "Configuración")
    html = html.replace(
        "const records=__PAIRS__;", "const images=__IMAGES__;\nconst records=__PAIRS__;"
    )
    html = html.replace(
        'get("rust").src=row.rust;get("original").src=row.python;',
        'get("rust").src=images[row.rust];get("original").src=images[row.python];',
    )
    html = html.replace(
        "function selectView(system){",
        "const samples=Object.entries("
        + json.dumps(SAMPLES, ensure_ascii=False)
        + ");\nconst mtf=Object.entries("
        + json.dumps(EDGE, ensure_ascii=False)
        + ");\nfunction selectView(system){",
    )
    section(
        "  if(system)choices(sz",
        "  draw();",
        """  if(system)choices(sz,sizes.map(s=>[s,s]),"1440x900");
  const keys=(n<2?offscreen:n===2?xviews:n<5?samples:mtf).filter(([k])=>area[sz.value+"-"+k]);
  const defaults=["3","3","carta","tres","tres","auto","medida"];
  choices(view,keys,system?defaults[n]:view.value);
""",
    )
    return html


def create(folder, dest):
    pairs = [{} for _ in FOLDERS]
    images = {}
    for index, key, file, row in records():
        pairs[index][key] = row
        for side in ("python", "rust"):
            data = (folder / file.format(side)).read_bytes()
            digest = hashlib.sha256(data).hexdigest()
            if digest != row[side]:
                raise ValueError(f"Ha cambiado {file} para {side}")
            if digest not in images:
                images[digest] = "data:image/png;base64," + base64.b64encode(
                    data
                ).decode("ascii")
    if list(map(len, pairs)) != COUNTS:
        raise ValueError("Serie incompleta")
    report = (
        template()
        .replace("__PAIRS__", json.dumps(pairs))
        .replace("__IMAGES__", json.dumps(images))
    )
    with dest.open("x", encoding="utf-8", newline="\n") as out:
        out.write(report)
    print(sum(COUNTS), "parejas", len(images), "PNG distintos")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("dest", type=Path, nargs="?", default=RUST / "target" / VIEWER)
    args = parser.parse_args()
    create(args.folder, args.dest)
