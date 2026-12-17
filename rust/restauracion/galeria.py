"""Create an offline comparison from the recorded RGB previews, with no resampling."""

import base64
import hashlib
import io
import json
import sys
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
PAGE = HERE / "comparar.html"
CASES = {
    "02": (
        "Brillo al cambiar de foto",
        "adyacente/02",
        "postC",
        "directa/02",
        "La segunda foto pide un brillo de 0,35. Al llegar desde la primera, la beta y el Rust anterior muestran el brillo 1. La versión corregida coincide con la apertura directa. El TIFF ya era correcto.",
    ),
    "04": (
        "Balance unitario en texto",
        "original/04",
        "postC",
        "original/03",
        "La receta antigua guarda los unos como texto. Con un espacio de salida estándar, el balance unitario equivale al de la cámara. La imagen de control guarda números.",
    ),
    "05": (
        "Balance automático · auto_wb",
        "original/05",
        "betaControl",
        "control/05",
        "El registro de NexoRAW pide balance automático. La beta aplica el de cámara. El TIFF de Rust coincide con el que genera Python al pedir expresamente el modo auto.",
    ),
    "06": (
        "Balance automático · libraw_auto",
        "original/06",
        "betaControl",
        "control/05",
        "El alias incluye espacios y mayúsculas. La beta aplica el balance de cámara. Rust conserva la forma escrita y aplica el modo automático, como en la receta de control.",
    ),
    "08": (
        "Balance fijo en texto",
        "original/08",
        "postC",
        "original/07",
        "Los tres multiplicadores son 1,125, 1 y 0,875. El control guarda números. Las tres versiones producen la misma imagen y el mismo TIFF.",
    ),
}
ENGINES = {"betaC": "Python beta", "prevC": "Rust anterior", "postC": "Rust actual"}


def checksum(data):
    return hashlib.sha256(data).hexdigest()


def records(platform):
    return json.loads((HERE / "results" / platform / "sesion.json").read_bytes())[
        "runs"
    ]


def build(work):
    chart = {}
    for platform, folder in [("windows", work), ("linux", work / "ubuntu")]:
        data = records(platform)
        chart[platform] = samples = {}
        for key, (title, step, engine, reference, text) in CASES.items():
            sources = [(name, code, step) for code, name in ENGINES.items()]
            sources.append(
                (
                    {
                        "02": "Apertura directa",
                        "04": "Valores numéricos",
                        "08": "Valores numéricos",
                    }.get(key, "Python con auto"),
                    engine,
                    reference,
                )
            )
            frames = []
            for name, code, label in sources:
                rgb = data[code]["steps"][label]["rgb"]
                blob = (folder / code / (label + ".png")).read_bytes()
                proof = data[code]["outputs"][label.split("/")[1]]
                frames.append(
                    {
                        "name": name,
                        "rgb": rgb,
                        "tiff": proof["tiff"],
                        "proof": proof["proof"],
                        "png": base64.b64encode(blob).decode("ascii"),
                    }
                )
            samples[key] = {"text": text, "name": title, "frames": frames}
    PAGE.write_text(
        TEMPLATE.replace(
            "SAMPLE_DATA", json.dumps(chart, ensure_ascii=False, separators=(",", ":"))
        ),
        encoding="utf-8",
        newline="\n",
    )
    check()


def check():
    page = PAGE.read_text(encoding="utf-8")
    left, right = TEMPLATE.split("SAMPLE_DATA")
    assert page.startswith(left) and page.endswith(right)
    values = json.loads(page[len(left) : -len(right)])
    assert values.keys() == {"windows", "linux"}
    for platform, cases in values.items():
        data = records(platform)
        assert cases.keys() == CASES.keys()
        for key, (title, step, code, reference, text) in CASES.items():
            c = cases[key]
            assert c["name"] == title and c["text"] == text
            expected = [(v, step) for v in ENGINES] + [(code, reference)]
            for frame, (run, label) in zip(c["frames"], expected, strict=True):
                with Image.open(
                    io.BytesIO(base64.b64decode(frame["png"], validate=True))
                ) as img:
                    assert img.size == (720, 480)
                    assert (
                        checksum(img.convert("RGB").tobytes())
                        == frame["rgb"]
                        == data[run]["steps"][label]["rgb"]
                    )
                report = data[run]["outputs"][label.split("/")[1]]
                assert (
                    frame["tiff"] == report["tiff"]
                    and frame["proof"] == report["proof"]
                )
            assert c["frames"][2]["rgb"] == c["frames"][3]["rgb"]
            assert c["frames"][2]["tiff"] == c["frames"][3]["tiff"]
    print("Sesiones · 40 vistas verificadas contra los registros RGB, TIFF y Proof.")


TEMPLATE = """<!doctype html>
<html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>ProbRAW · Comparación de sesiones</title>
<style>
*{box-sizing:border-box}body{background:#14171b;color:#eff2f4;margin:0;font:16px/1.5 system-ui,sans-serif}
main{max-width:1350px;margin:auto;padding:clamp(14px,3vw,40px)}
header,nav,.meta{display:flex;align-items:center;justify-content:space-between;gap:14px;flex-wrap:wrap}
header{border-bottom:1px solid #434951;padding-bottom:15px}header span,small,summary{color:#b7c1cb}
h1{font-size:clamp(25px,3vw,37px);margin:20px 0 12px;letter-spacing:-.03em}p{max-width:96ch}
b,summary{font-size:14px}header b{font-size:20px}strong{color:#94dbcc}
select,button{font:inherit;background:#252b32;border:1px solid #576472;border-radius:5px;padding:7px 11px;color:#fff;max-width:100%}
button{cursor:pointer}select:focus-visible,button:focus-visible,summary:focus-visible{outline:3px solid #94dbcc}
nav{justify-content:start}label{max-width:100%;font-size:14px}label select{display:block;margin-top:4px}
#grid{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin:18px 0}
article{min-width:0;background:#20252b;border-radius:7px;border:1px solid #38414a;overflow:hidden}
article:nth-child(3){border-color:#91decb}article img{width:100%;height:auto;display:block}
.meta{padding:10px 14px;font-size:13px;gap:5px}h2{margin:0;font-size:17px}
details{margin:0 14px 12px}summary{cursor:pointer}code{overflow-wrap:anywhere;display:block;color:#c3d2e0;margin:4px 0 10px}
dialog{background:#171b1e;border:1px solid #7f8995;color:white;max-width:94vw}dialog::backdrop{background:#080b0eda}
dialog div+div{overflow:auto;max-height:73vh}dialog img{display:block}
@media(max-width:700px){#grid{grid-template-columns:1fr}header span{font-size:13px}}
</style>
<main>
<header><b>ProbRAW <strong>·</strong> 0.4.4</b><span>Recuperación de sesiones · 17 de diciembre de 2026</span></header>
<h1>Una foto, tres versiones y un control</h1>
<nav><label>Sistema<select id="platform"><option value="windows">Windows x64</option><option value="linux">Ubuntu 22.04 · WSL2</option></select></label>
<label>Prueba<select id="test"></select></label></nav>
<p aria-live="polite" id="explain"></p><small>La coincidencia se calcula con los píxeles RGB del visor y los bytes del TIFF de 16 bits. Cada firma se ha verificado por separado.</small>
<div id="grid"></div>
<small>Carta sintética DNG de 720 × 480 píxeles. La ampliación muestra un píxel de la imagen por píxel CSS. Las huellas SHA-256 corresponden a los archivos y datos originales de cada ensayo.</small>
</main>
<dialog><div class="meta"><h2></h2><button id="back">Cerrar</button></div><div><img width="720" height="480" alt="Vista a escala original"></div></dialog>
<script id="source" type="application/json">SAMPLE_DATA</script>
<script>
const data=JSON.parse(document.querySelector('#source').textContent),platform=document.querySelector('#platform'),
test=document.querySelector('#test'),grid=document.querySelector('#grid'),modal=document.querySelector('dialog');
for(const [key,entry] of Object.entries(data.windows))test.add(new Option(key+' · '+entry.name,key));
function show(){
 const row=data[platform.value][test.value],control=row.frames[3];
 document.querySelector('#explain').textContent=row.text;
 grid.replaceChildren();
 for(const [i,frame] of row.frames.entries()){
  const card=document.createElement('article');
  const msg=(label,key)=>label+(frame[key]===control[key]?' igual':' distinto');
  const name=i===3?'Control · '+frame.name:frame.name;
  card.innerHTML='<div class="meta"><h2>'+name+'</h2><button>Ver 1:1</button></div>'+
  '<img width="720" height="480" alt="'+name+'" src="data:image/png;base64,'+frame.png+'">'+
  '<div class="meta">'+(i===3?'Imagen de referencia':msg('Visor','rgb')+' · '+msg('TIFF','tiff'))+'<strong>Firma válida</strong></div>'+
  '<details><summary>Huellas SHA-256</summary>Visor RGB<code>'+frame.rgb+'</code>TIFF<code>'+frame.tiff+'</code>Proof<code>'+frame.proof+'</code></details>';
  card.querySelector('button').onclick=()=>{modal.querySelector('img').src=card.querySelector('img').src;modal.querySelector('h2').textContent=name;modal.showModal()};
  grid.append(card);
 }
}
test.onchange=show;platform.onchange=show;document.querySelector('#back').onclick=()=>modal.close();show();
</script></html>
"""

if __name__ == "__main__":
    if len(sys.argv) > 1:
        build(Path(sys.argv[1]))
    else:
        check()
