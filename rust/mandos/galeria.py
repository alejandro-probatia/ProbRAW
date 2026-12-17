"""Rebuild a standalone side-by-side panel viewer from measurements and original PNGs."""

import base64
import json
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
HTML = "ProbRAW-mandos.html"
PAGE = """<!doctype html>
<html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>ProbRAW · Comparación del panel RAW</title>
<style>
*{box-sizing:border-box}
body{background:#10171d;color:#f1f5fa;margin:24px auto;padding:0 18px;font:16px/1.45 system-ui;max-width:1260px}
h1{font-size:clamp(24px,3vw,34px);font-weight:620;margin:.2em 0}
p{margin:.25em 0 .8em;color:#c3d1de;max-width:84ch}
header{font-size:13px;font-weight:700;color:#8de3cf;letter-spacing:.11em}
nav{display:flex;align-items:center;gap:12px 28px;flex-wrap:wrap;margin:18px 0}
select{color:inherit;background:#20303b;border:1px solid #597283;border-radius:5px;padding:6px;font:inherit;margin-left:6px}
select:focus-visible{outline:3px solid #8de3cf}
main{display:flex;gap:20px;align-items:flex-start;flex-wrap:wrap}
figure{max-width:100%;margin:0 0 16px}
figcaption{font-weight:600;font-size:18px}small{font-size:14px;color:#c3d1de;display:block;margin-bottom:8px}
figure:last-child figcaption{color:#8de3cf}
img{display:block;max-width:100%;height:auto;border-radius:3px;outline:1px solid #455865}
footer{padding-top:12px;border-top:1px solid #344959}
</style>
<header>PROBRAW &nbsp; / &nbsp; AJUSTAR Y APLICAR</header>
<h1>Panel RAW y exportación</h1>
<p>Compara el inicio y el final del panel a la misma escala. Las capturas de cada versión se hicieron con una carta sintética en carpetas temporales independientes.</p>
<nav aria-label="Escenario">
<label>Sistema<select id="os"><option value="windows">Windows</option><option value="linux">Ubuntu 22.04</option></select></label>
<label>Ancho<select id="width"><option>370</option><option>280</option></select> px</label>
<label>Vista<select id="part"><option value="start">Inicio del panel</option><option value="end">Final del panel</option></select></label>
</nav>
<main aria-live="polite"></main>
<footer><p>Las cifras indican el recorrido máximo de las barras en píxeles. En la versión actual se puede leer todo el ancho del panel a costa de más desplazamiento vertical. En las capturas estrechas se muestra solo la parte visible de cada ruta.</p>
<p>Las comprobaciones de teclado y rueda se describen en el informe. Queda pendiente la revisión del diseño en pantalla física.</p></footer>
<script>
const data=DATA;
const get=id=>document.getElementById(id).value;
const draw=()=>{
const main=document.querySelector('main');main.replaceChildren();
for(const [key,label] of [['beta','Beta de Python'],['anterior','Rust anterior'],['actual','Rust actual']]){
const width=get('width'),rec=data[get('os')][key][width];
let card=document.createElement('figure'),cap=document.createElement('figcaption'),stats=document.createElement('small'),img=new Image();
cap.textContent=label;stats.textContent=rec.x+' px horizontales · '+rec.y+' px verticales';
img.alt=label+' · '+width+' px · '+(get('part')==='start'?'inicio':'final');img.width=Number(width);img.height=rec.h;
img.src='data:image/png;base64,'+rec[get('part')];card.append(cap,stats,img);main.append(card);
}};
document.querySelectorAll('select').forEach(el=>el.addEventListener('change',draw));draw();
</script></html>
"""


def render():
    data = {}
    for system in ("windows", "linux"):
        root = HERE / "results" / system
        data[system] = {}
        for side in ("beta", "anterior", "actual"):
            rows = json.loads((root / f"{side}.json").read_bytes())["raw"]
            group = data[system][side] = {}
            for width in (280, 370):
                dim = rows[str(width)]["dim"]
                row = group[width] = {"x": dim[-2], "y": dim[-1]}
                for position in ("start", "end"):
                    b = (root / "panel" / f"{side}-{width}-{position}.png").read_bytes()
                    assert b[:8] == b"\x89PNG\r\n\x1a\n"
                    w, h = struct.unpack(">II", b[16:24])
                    assert w == dim[0] == width and h == row.setdefault("h", h)
                    row[position] = base64.b64encode(b).decode("ascii")
    return PAGE.replace("DATA", json.dumps(data, separators=(",", ":"))).encode("utf-8")


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 2:
        raise SystemExit("Indique el directorio de entrega sin -O")
    file = Path(sys.argv[1]) / HTML
    result = render()
    if not file.exists():
        file.write_bytes(result)
    assert file.read_bytes() == result
    print("24 capturas verificadas en", file)
