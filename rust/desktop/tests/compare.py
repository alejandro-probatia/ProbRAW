"""Build a local, offline viewer from Windows/ and Linux/ layout.py results."""

import argparse
import hashlib
import json
from pathlib import Path

from PIL import Image


PAGE = """<!doctype html><html lang="es"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>ProbRAW · Comparar Python y Rust</title>
<style>
:root{color-scheme:dark;--ice:#a4d8ff;--line:#39414b}
*{box-sizing:border-box}
body{background:#111417;color:#f2f5f7;font:15px/1.45 "Segoe UI",system-ui,sans-serif;margin:0 auto;padding:16px 3vw 24px;max-width:2100px}
h1{font-size:21px;letter-spacing:-.03em;font-weight:620;margin:0 auto 0 0}
h1 span{color:#b5c1ca;font-weight:400}
header,nav,section,footer,.legend{display:flex;align-items:center;gap:.65rem;flex-wrap:wrap}
header,nav{margin-bottom:12px}
button,select{font:inherit;background:#20262c;border:1px solid var(--line);color:#e7eef5;border-radius:6px;padding:.33em .7em;cursor:pointer}
button:hover,select:hover{border-color:var(--ice)}
button[aria-pressed=true]{background:#224967;color:#fff;border-color:#78b9e8}
a{color:var(--ice)}
.legend{margin:6px 0 9px;font-weight:600}
#slider{flex:1;min-width:120px;accent-color:#a4d8ff;cursor:ew-resize}
#stage{position:relative;line-height:0;touch-action:pan-y;cursor:ew-resize;box-shadow:0 0 0 1px var(--line);user-select:none}
img{width:100%;height:auto;pointer-events:none;display:block}
#python{position:absolute;top:0;left:0;clip-path:inset(0 50% 0 0)}
#line{position:absolute;top:0;bottom:0;width:2px;background:#b6ddff;box-shadow:0 0 5px #001;left:50%}
section{margin-top:14px;font-variant-numeric:tabular-nums}
#stats{margin-right:auto}
footer{color:#b3bfca;font-size:14px;margin-top:10px;border-top:1px solid var(--line);padding-top:12px}
#note{color:#ffda96}
#panel{margin:auto;max-width:100%}
@media(max-width:870px){h1{width:100%}body{font-size:13px}nav{gap:5px}}
</style>
<header><h1>ProbRAW <span>· Comparar la interfaz</span></h1>
<select id="platform" aria-label="Sistema"><option>Windows</option><option value="Linux">Linux · WSL</option></select>
<select id="size" aria-label="Tamaño solicitado"><option value="1800x1020">1800 × 1020</option><option value="1440x900">1440 × 900</option><option value="1366x768">1366 × 768</option></select></header>
<nav id="views" aria-label="Capturas">
<button data-id="0">1. Sesión</button><button data-id="1">2. Ajustar / Aplicar</button><button data-id="3">Con imagen</button>
<button data-id="5">Color y contraste</button><button data-id="6">Nitidez</button><button data-id="7">RAW / exportación</button><button data-id="2">3. Cola de Revelado</button>
</nav>
<div id="panel">
<div class="legend"><button id="allpy">Python</button><input type="range" min="0" max="100" value="50" id="slider" aria-label="Porcentaje visible de la referencia en Python"><button id="allrs">Rust</button></div>
<div id="stage"><img id="rust" alt="Captura de la aplicación nativa"><img id="python" alt="Captura del original Python"><div id="line"></div></div>
<section><span id="stats" aria-live="polite"></span><button id="center">Centrar divisor</button>
<a id="pyfile">Python al 100 %</a><a id="rsfile">Rust al 100 %</a><a id="sheet">Ver juntas</a><a id="report">Datos</a></section>
<footer>Desliza la línea o usa los botones Python y Rust para alternar la vista completa. Son capturas de las ventanas Qt sin pantalla. Las medidas y el color de la carta se verifican por separado.<span id="note"></span></footer>
</div>
<script>
const data=REPORT_JSON, el=id=>document.getElementById(id);
let current="3";
const slider=el("slider"), stage=el("stage");
function divide(p) {
 p=Math.max(0,Math.min(100,p)); slider.value=p;
 el("python").style.clipPath="inset(0 "+(100-p)+"% 0 0)";
 el("line").style.left=p+"%";el("line").hidden=p===0||p===100;
}
function draw() {
 const platform=el("platform").value, size=el("size").value;
 const stat=data[platform][size][current], base=platform+"/"+size+"/";
 el("rust").src=el("rsfile").href=base+"native"+current+".png";
 el("python").src=el("pyfile").href=base+"python"+current+".png";
 el("sheet").href=base+"comparacion.png";el("report").href=base+"comparison.json";
 el("stats").textContent=stat.size.join(" × ")+" px  ·  "+stat.different_pixels.toLocaleString("es-ES")+" píxeles distintos de "+stat.pixels.toLocaleString("es-ES");
 el("panel").style.width=stat.size[0]+"px";
 for(const b of document.querySelectorAll("[data-id]")) b.setAttribute("aria-pressed",String(current===b.dataset.id));
 el("note").textContent=({"2":"La ejecución de la cola sigue desactivada.","5":"Quedan ajustes avanzados de color por migrar.","6":"Están pendientes la medición MTF y los ajustes de nitidez.","7":"Algunos parámetros RAW se presentan en modo de lectura.","3":"El visor se ha cotejado con la carta sintética. El flujo de generación de perfiles sigue pendiente."})[current]||"";
}
for(const b of document.querySelectorAll("[data-id]"))b.onclick=()=>{current=b.dataset.id;draw()};
el("platform").onchange=el("size").onchange=draw;
el("allpy").onclick=()=>divide(100); el("allrs").onclick=()=>divide(0); el("center").onclick=()=>divide(50);
slider.oninput=()=>divide(Number(slider.value));
function place(e){let r=stage.getBoundingClientRect();divide(100*(e.clientX-r.left)/r.width)}
stage.onpointerdown=e=>{stage.setPointerCapture(e.pointerId);place(e)};
stage.onpointermove=e=>{if(stage.hasPointerCapture(e.pointerId))place(e)};
draw();divide(50)
</script></html>"""


def read_results(folder):
    result = json.loads((folder / "comparison.json").read_text(encoding="utf-8"))
    views = result["windows"]
    if set(views) != set("0123567"):
        raise ValueError(f"Capturas incompletas en {folder}")
    for key, view in views.items():
        for prefix in ("python", "native"):
            with Image.open(folder / f"{prefix}{key}.png") as image:
                if list(image.size) != view["size"]:
                    raise ValueError(f"Tamaño inesperado en {image.filename}")
                image.verify()
    with Image.open(folder / "comparacion.png") as image:
        image.verify()
    return views


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    root = parser.parse_args().directory.resolve(strict=True)
    data = {
        platform: {
            size: read_results(root / platform / size)
            for size in ("1800x1020", "1440x900", "1366x768")
        } for platform in ("Windows", "Linux")
    }
    values = json.dumps(data).replace("<", "\\u003c")
    (root / "comparar.html").write_text(PAGE.replace("REPORT_JSON", values), encoding="utf-8")
    manifest = root / "SHA256SUMS"
    entries = []
    for path in sorted(root.rglob("*")):
        if path != manifest and path.is_file() and path.resolve().is_relative_to(root):
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            entries.append(f"{digest}  {path.relative_to(root).as_posix()}\n")
    manifest.write_text("".join(entries), encoding="utf-8", newline="\n")
    print(len(entries), "archivos de comparación", root / "comparar.html")


if __name__ == "__main__":
    main()

