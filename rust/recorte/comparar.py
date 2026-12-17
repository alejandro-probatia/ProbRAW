"""Vista local que lee planos RGB de los TIFF archivados, sin depender de una red."""

import base64
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from recorte.contrastar import OS, ROIS, TURNS, array, get, hash_bytes


def scenes():
    images = {}
    cards = {}

    def add(a):
        raw = a.astype("<u2", copy=False).tobytes()
        key = hash_bytes(raw)
        if key not in images:
            images[key] = {
                "shape": a.shape[:2],
                "data": base64.b64encode(raw).decode("ascii"),
            }
        return key

    for os in OS:
        for spec in ("interior100", "frontera175"):
            old, now, beta = [
                get(os, key + spec)["outputs"] for key in ("previo", "nuevo", "beta")
            ]
            x, y, w, h = ROIS[get(os, "nuevo" + spec)["case"]]
            full = array(now["entera"])
            roi = full[y : y + h, x : x + w]
            for key in ("salida", "giro", "repetida"):
                expected = add(np.rot90(roi, TURNS[key]))
                prior = add(array(old[key]))
                actual = add(array(now[key]))
                assert actual == expected
                if key != "repetida":
                    assert old[key]["tiff"] == beta[key]["tiff"]
                cards[f"{os}/{spec}/{key}"] = [expected, prior, actual]
    return json.dumps([cards, images], ensure_ascii=True, separators=(",", ":"))


PAGE = """<!doctype html>
<html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>ProbRAW · Recorte y giro</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#10161b;color:#e9edf0;font:16px/1.55 system-ui,sans-serif}
main{width:min(1180px,93%);margin:2rem auto}a,small{color:#90dfce}nav{display:flex;justify-content:space-between;gap:1rem;flex-wrap:wrap}
h1{font-size:clamp(1.8rem,4vw,2.6rem);margin:.7rem 0}p{max-width:82ch;color:#c4cdd4;margin:.6rem 0}
form{display:flex;flex-wrap:wrap;align-items:end;gap:1rem;margin:1.6rem 0}
label{font-size:.9rem;color:#ccdae1}select{display:block;background:#202a30;color:white;border:1px solid #62737d;border-radius:.4rem;padding:.6rem;font:inherit;margin-top:.2rem}
label:last-child{padding:.55rem 0}input{accent-color:#97e0ce}select:focus-visible,input:focus-visible{outline:3px solid #90dfce}
section{display:grid;grid-template-columns:repeat(3,1fr);gap:1rem;margin-bottom:1rem}
figure{margin:0;min-width:0;padding:1rem;background:#1d262e;border:1px solid #364551;border-radius:.65rem}
figure:last-child{border-color:#69c9b0}figure b{font-weight:600}figcaption{color:#becbd3;font-size:.9rem}
.frame{background:#344553;display:grid;place-items:center;min-height:236px;margin:.9rem 0}
canvas{display:block;max-width:100%;image-rendering:pixelated;outline:1px solid #94a7b3}
.large .frame{min-height:372px}.large canvas{width:var(--scale)}
strong{color:#99e4d1}code{font-size:.84rem;color:#9eb5c0}#result{min-height:2em}footer{padding-top:1.5em;border-top:1px solid #47545b;margin-top:1.7em}
@media(max-width:830px){section{grid-template-columns:1fr}main{margin-top:1rem}form{gap:.65rem}select{max-width:84vw}}
</style>
<main>
<nav><small>PROBRAW · PRUEBAS DE GEOMETRÍA</small><a href="cobertura.html">Cobertura funcional ↗</a></nav>
<h1>¿Qué se guardó en el TIFF?</h1>
<p>La referencia sale del revelado completo del mismo DNG. Se extrae la zona elegida y se reordenan sus píxeles. Cambia el caso para comparar el archivo guardado con ese resultado.</p>
<form>
<label>Sistema<select id="os"><option value="windows">Windows x64</option><option value="linux">Ubuntu 22.04</option></select></label>
<label>Selección<select id="case"><option value="interior100">Interior · 152 × 65</option><option value="frontera175" selected>Arrastre inverso · 179 × 133</option></select></label>
<label>Acción<select id="action"><option value="salida">Recortar</option><option value="giro" selected>Girar a la derecha</option><option value="repetida">Reabrir y exportar</option></select></label>
<label><input type="checkbox" id="large"> Ampliar píxeles</label>
</form>
<section></section>
<div role="status" id="result"></div>
<p id="note"></p>
<footer><p>Se comparan los tres canales de 16 bits y se muestran sus ocho bits superiores sin gestión de color. La huella abreviada identifica los valores RGB. El marco gris marca los bordes. Esta vista permite revisar la geometría.</p>
<p><a href="RESULTADO.md">Informe de validación</a> · <a href="../pixel_real/comparar.html">Zoom y cuentagotas</a></p></footer>
</main>
<script>
const [cases,images]=DATASET;
const pick=s=>document.getElementById(s),root=document.querySelector('section');
function render(){
 const action=pick('action').value, crop=pick('case').value;
 const rows=cases[[pick('os').value,crop,action].join('/')];
 root.replaceChildren();root.classList.toggle('large',pick('large').checked);
 const labels=['Resultado esperado',action==='repetida'?'Rust anterior':'Beta y Rust anterior','Rust actual'];
 const data=rows.map((key,index)=>{
  const {shape:[h,w],data}=images[key],raw=atob(data);
  const fig=document.createElement('figure'),canvas=document.createElement('canvas');
  fig.innerHTML='<b>'+labels[index]+'</b><div class="frame"></div><figcaption>'+w+' × '+h+' px · RGB 16<br><code>SHA-256 '+key.slice(0,16)+'</code></figcaption>';
  canvas.width=w;canvas.height=h;canvas.style.setProperty('--scale',w*2+'px');
  canvas.setAttribute('aria-label',labels[index]+' '+w+' por '+h);
  const ctx=canvas.getContext('2d'), rgba=ctx.createImageData(w,h);
  for(let j=0;j<w*h;j++){for(let k=0;k<3;k++)rgba.data[4*j+k]=raw.charCodeAt(6*j+2*k+1);rgba.data[4*j+3]=255;}
  ctx.putImageData(rgba,0,0);fig.querySelector('div').append(canvas);root.append(fig);
  return {raw,w,h};
 });
 function compare(a,b){
  if(a.w!==b.w||a.h!==b.h)return 'dimensiones distintas';
  let count=0;
  for(let j=0;j<a.raw.length;j+=6)if(a.raw.slice(j,j+6)!==b.raw.slice(j,j+6))count++;
  return count.toLocaleString('es-ES')+' píxeles distintos';
 }
 pick('result').innerHTML='<strong>Rust actual · '+compare(data[0],data[2])+'</strong> &nbsp; Anterior · '+compare(data[0],data[1]);
 pick('note').textContent=(crop==='frontera175'?'Con la pantalla al 175 %, el recorte anterior comenzaba un píxel antes en ambos ejes. ':'Con la pantalla al 100 %, la selección interior ya tenía el tamaño previsto. ')+(action==='salida'?'Se compara el segundo recorte después de deshacer y rehacer. ':'El giro anterior iba a la izquierda y dejaba la primera fila negra. ')+(action==='repetida'?'Se cerró y se abrió la sesión en otro proceso de Rust. La beta se midió en la primera exportación.':'En esta acción coincidían los TIFF de la beta y de la versión anterior de Rust.');
}
document.querySelector('form').addEventListener('change',render);render();
</script></html>"""


def render():
    return PAGE.replace("DATASET", scenes()) + "\n"


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O.")
    (HERE / "comparar.html").write_text(render(), encoding="utf8", newline="\n")
