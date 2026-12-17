"""Compara regiones capturadas a 1:1, con el mismo número de píxeles en las tres columnas."""

import json
from base64 import b64encode
from pathlib import Path

HERE = Path(__file__).resolve().parent


def render():
    regions = {}
    for os in ("windows", "linux"):
        for percent in (100, 125, 150, 175, 200):
            root = HERE / "results" / os / "pixel"
            for scene in ("real", "girar"):
                row = []
                for side, kind in [
                    ("actual", "source"),
                    ("anterior", "panel"),
                    ("actual", "panel"),
                ]:
                    base = root / side / str(percent)
                    image = base / f"{scene}-{kind}.png"
                    shot = json.loads((base / "resultado.json").read_bytes())["states"][
                        scene
                    ]
                    hits = sum(p["source"] == p["display"] for p in shot["clicks"])
                    row.append(
                        [
                            "data:image/png;base64,"
                            + b64encode(image.read_bytes()).decode("ascii"),
                            hits,
                        ]
                    )
                regions[f"{os}/{percent}/{scene}"] = row
    return (
        """<!doctype html>
<html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>ProbRAW · Vista a tamaño real</title>
<style>
*{box-sizing:border-box}
body{margin:0 auto;max-width:1510px;padding:clamp(16px,3vw,54px);background:#11171e;color:#f1f6fa;font:16px/1.55 system-ui}
header,.options,nav,label{display:flex;align-items:center;flex-wrap:wrap;gap:10px}
header{justify-content:space-between;padding-bottom:22px;border-bottom:1px solid #344656}
h1{font-size:clamp(26px,3vw,39px);line-height:1.2;letter-spacing:-.035em;margin:6px 0}
small,footer{color:#a7c0d1}
h2{font-size:17px;line-height:1.4;margin:0 0 12px}
select,button{border:1px solid #43596b;border-radius:5px;background:#1c2731;color:inherit;padding:8px 11px;font:inherit;font-size:14px;cursor:pointer}
button[aria-pressed=true]{background:#a2ead2;color:#112c25;border-color:transparent;font-weight:650}
button:hover,select:hover{border-color:#b8f1da}
label{font-size:14px}nav{margin:23px 0 14px;gap:6px}
main{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:18px}
article{min-width:0;border:1px solid #344656;padding:18px;border-radius:8px;background:#17212a}
section{display:grid;place-items:center;min-height:165px;background:#0b1016;overflow:auto}
img{display:block;image-rendering:pixelated;max-width:100%;height:auto}
.big img{width:384px}output{display:block;color:#cddaea;margin-top:12px;font-size:15px}
article:last-child{border-color:#58947f}article:last-child output{color:#a2ead2}
footer{margin-top:22px;font-size:14px;max-width:96ch}p{max-width:90ch;margin:8px 0 22px}
a{color:#9fe3d1}
@media(max-width:920px){main{grid-template-columns:1fr}}
</style>
<header><div><small>ProbRAW · Ajustar · Visor</small><h1>Un píxel de la foto por píxel de pantalla</h1></div>
<div class="options"><label>Sistema <select><option value="windows">Windows</option><option value="linux">Ubuntu</option></select></label>
<label>Imagen <select><option value="real">Sin giro</option><option value="girar">Giro de 90°</option></select></label>
<label><input type="checkbox">Ampliar detalle</label></div></header>
<nav aria-label="Escala del escritorio"><span>Escala del escritorio</span></nav><p role="status"></p>
<main>
<article><h2>Imagen de referencia</h2><section><img alt="Centro de la imagen de origen"></section><output>Fragmento de 192 × 144 píxeles</output></article>
<article><h2>Rust anterior</h2><section><img alt="Centro del visor anterior"></section><output></output></article>
<article><h2>Rust actual</h2><section><img alt="Centro del visor corregido"></section><output></output></article>
</main>
<footer>Las tres columnas muestran regiones centrales del mismo tamaño. La referencia procede de la imagen preparada para el visor actual, con el giro aplicado cuando corresponde. El contador indica cuántos de los 16 clics centrales enviaron al cuentagotas el color RGB mostrado. Dos posiciones pueden compartir color. El ensayo también comprueba las coordenadas por separado.
<p><a href="cobertura.html">Volver a la cobertura</a> · <a href="RESULTADO.md">Consultar el ensayo</a></p></footer>
<script>
const regions="""
        + json.dumps(regions)
        + """;
const [os,photo]=document.querySelectorAll('select'),nav=document.querySelector('nav'),zoom=document.querySelector('input');
let scale=150;
function show(value){
 scale=value;
 const data=regions[[os.value,value,photo.value].join('/')];
 for(const button of nav.querySelectorAll('button'))button.setAttribute('aria-pressed',String(Number(button.value)===value));
 document.querySelector('p').innerText=value===100?'Al 100 % las dos versiones muestran la misma escala. Compara el color recibido por el cuentagotas.':'Con el escritorio al '+value+' %, el visor anterior amplía la foto al '+value+' % aunque indique 100 %. El actual mantiene el tamaño real.';
 data.forEach(([uri,n],i)=>{document.images[i].src=uri;if(i)document.querySelectorAll('article output')[i].innerText='RGB correcto en '+n+' de 16 clics'});
}
for(const v of [100,125,150,175,200]){const el=document.createElement('button');el.innerText=v+' %';el.value=v;el.onclick=()=>show(v);nav.appendChild(el)}
os.onchange=photo.onchange=()=>show(scale);
zoom.onchange=()=>document.querySelector('main').classList.toggle('big',zoom.checked);
show(scale)
</script></html>
"""
    )


if __name__ == "__main__":
    (HERE / "comparar.html").write_text(render(), encoding="utf8", newline="\n")
