"""Build the self-contained comparison using unscaled crops of the native panel."""

import json
from base64 import b64encode
from pathlib import Path

HERE = Path(__file__).resolve().parent


def render():
    images = {}
    for system in ("windows", "linux"):
        for kind in ("dng", "tiff"):
            for version in ("anterior", "actual"):
                for step in ("original", "painted", "ready", "superseded", "last"):
                    for view in ("table", "plot"):
                        name = f"{system}/{kind}/{version}/{step}-{view}.png"
                        folder = HERE / "results" / system / "panel"
                        images[name] = "data:image/png;base64," + b64encode(
                            (folder / name.split("/", 1)[1]).read_bytes()
                        ).decode("ascii")
    return (
        """<!doctype html>
<html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>ProbRAW · Lecturas de color</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#15171b;color:#eef0f3;font:16px/1.45 system-ui,sans-serif}
main{max-width:1080px;margin:auto;padding:clamp(15px,3vw,40px)}header,.filters,.row,nav{display:flex;gap:12px;align-items:center;flex-wrap:wrap}
header{justify-content:space-between;padding-bottom:12px;border-bottom:1px solid #3e424b}
small,footer,label{font-size:14px;color:#bec8d1}a{color:#70d5df}h1{font-size:clamp(24px,3vw,34px);margin:22px 0 0;letter-spacing:-.02em}
h2{font-size:18px;margin:0 0 12px}p{max-width:75ch}p#note{min-height:48px;color:#dde6ed}
button,select{border:1px solid #535763;padding:7px 12px;border-radius:6px;background:#21252a;color:inherit;font:inherit;cursor:pointer}
select{margin-left:6px;color:#fff}button[aria-pressed=true]{background:#86d9d4;color:#142424;border-color:#86d9d4}
button:hover,select:hover{border-color:white}nav{margin:16px 0;gap:8px}
.grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}
article{padding:16px;background:#23262b;border:1px solid #424651;border-radius:10px}
article:last-child h2{color:#86d9d4}.row{align-items:flex-start;justify-content:center}
img{display:block}footer{border-top:1px solid #41454b;margin-top:22px;padding-top:12px}
@media(max-width:965px){.grid{grid-template-columns:1fr}p#note{min-height:0}}
</style>
<main>
<header><b>ProbRAW · Muestras</b><small>17 dic 2026 &nbsp; / &nbsp; <a href="cobertura.html">Cobertura</a> &nbsp; <a href="RESULTADO.md">Informe</a></small></header>
<h1>Qué ocurre al cambiar la exposición</h1>
<p>Compara dos versiones de Rust en el mismo instante del cálculo. La tabla y el gráfico proceden del panel real, a escala original.</p>
<div class="filters">
<label>Sistema<select id="os"><option value="windows">Windows</option><option value="linux">Ubuntu</option></select></label>
<label>Foto<select id="kind"><option value="dng">DNG</option><option value="tiff">TIFF</option></select></label>
</div>
<nav aria-label="Momento del cálculo">
<button data-key="original">1 · Inicio</button>
<button data-key="painted" aria-pressed="true">2 · En espera</button>
<button data-key="ready">3 · Primera lectura</button>
<button data-key="superseded">4 · Cambios rápidos</button>
<button data-key="last">5 · Lectura final</button>
</nav>
<p id="note" role="status"></p>
<div class="grid">
<article id="anterior"><h2>Versión anterior</h2><div class="row"><img alt="Tabla anterior"><img alt="Gráfico anterior"></div></article>
<article id="actual"><h2>Versión actual</h2><div class="row"><img alt="Tabla actual"><img alt="Gráfico actual"></div></article>
</div>
<footer>Los recortes muestran la tabla desplazada hasta RGB. La columna Lab continúa hacia la derecha. En Ubuntu hay pequeños cambios en la altura de las filas. Los quince campos de cada fila se contrastan por separado. La comparación con la beta Python se detalla en el informe.</footer>
</main>
<script>
const images="""
        + json.dumps(images, separators=(",", ":"))
        + """;
const info={
 original:"A 0 EV se ven las dos muestras originales en la tabla y en el gráfico.",
 painted:"La imagen ya está a −0,75 EV. La versión anterior aún indica los valores de 0 EV. La actual espera a que termine la medición.",
 ready:"Termina la medición a −0,75 EV. Ambas versiones muestran los mismos valores y los dos puntos actualizados.",
 superseded:"Se pasa de +0,50 a −1,25 EV sin esperar. La versión actual descarta el cálculo intermedio y mantiene el aviso.",
 last:"A −1,25 EV reaparecen los valores y los puntos de la exposición definitiva."};
let key="painted";
const select=id=>document.getElementById(id);
function update(){
 document.querySelectorAll("button").forEach(b=>b.setAttribute("aria-pressed",b.dataset.key===key));
 select("note").textContent=info[key];
 for(const v of ["anterior","actual"]){
  select(v).querySelectorAll("img").forEach((img,i)=>{
   img.src=images[[select("os").value,select("kind").value,v,key+"-"+(i?"plot":"table")+".png"].join("/")];
  });
 }
}
document.querySelectorAll("button").forEach(b=>b.addEventListener("click",()=>{key=b.dataset.key;update()}));
document.querySelectorAll("select").forEach(s=>s.addEventListener("change",update));
update();
</script></html>
"""
    )


if __name__ == "__main__":
    (HERE / "comparar.html").write_text(render(), encoding="utf8", newline="\n")
