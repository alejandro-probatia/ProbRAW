"""Comparador local de capturas completas del escritorio, sin servicios externos."""

import json
from base64 import b64encode
from pathlib import Path

HERE = Path(__file__).resolve().parent

# Each scene names the two original screenshots. No image is reconstructed.
SCENES = [
    (
        "Lote mixto",
        "beta/mixta",
        "actual/mixta",
        "La beta indica éxito. Los tres TIFF generados se retiran de la lista y quedan dos errores.",
    ),
    (
        "Reintento",
        "beta/errores",
        "actual/errores",
        "Solo quedan la foto dañada y la ruta ausente. Este intento produce cero TIFF.",
    ),
    (
        "Ruta ausente",
        "beta/invalida",
        "actual/invalida",
        "Al quitar la foto dañada, el único archivo restante falla antes de iniciar el revelado.",
    ),
    (
        "Archivo recuperado",
        "beta/reparada",
        "actual/reparada",
        "La cola se vacía y el último intento termina bien. Los errores anteriores se conservan en el registro.",
    ),
    (
        "Nombres de archivo",
        "anterior/inicio",
        "actual/inicio",
        "Las dos versiones de Rust reciben cinco entradas. Ahora se conserva a la vista el final de cada ruta.",
    ),
    (
        "Sin biblioteca C2PA",
        "sin-firma-anterior/mixta",
        "sin-firma/mixta",
        "Se ha retirado la biblioteca de una copia de prueba. Fallan los cinco elementos. Los paquetes de distribución sí incluyen la biblioteca.",
    ),
    (
        "Cancelar al inicio",
        "cancelar-anterior/cero",
        "cancelar/cero",
        "Un archivo falla durante la validación. Quedan cuatro pendientes y no se ha creado ningún TIFF.",
    ),
    (
        "Cancelar en curso",
        "cancelar-anterior/parar",
        "cancelar/parar",
        "Dos trabajos ya habían empezado. Uno entrega un TIFF y el otro falla. Hay dos errores en total y dos pendientes.",
    ),
    (
        "Reabrir sesión",
        "cancelar-anterior/volver-reabrir",
        "cancelar/volver-reabrir",
        "Otro proceso abre la sesión guardada. Se mantienen dos errores y dos pendientes. El TIFF ya entregado queda fuera de la cola.",
    ),
    (
        "Reanudar",
        "cancelar-anterior/volver-mixta",
        "cancelar/volver-mixta",
        "Se entregan los dos TIFF pendientes y se conservan los dos errores.",
    ),
    (
        "Carpeta con perfil",
        "perfil/python",
        "perfil/rust",
        "Tras dos lotes correctos de selección, el directorio devuelve tres TIFF y un error. La cola persistente se mantiene intacta.",
    ),
    (
        "Carpeta manual",
        "manual/python",
        "manual/rust",
        "El ensayo con ajustes manuales conserva el resultado parcial en el monitor de tareas.",
    ),
]


def render():
    images = {}
    for system in ("windows", "linux"):
        for _, left, right, _ in SCENES:
            for name in (left, right):
                path = HERE / "results" / system / "cola" / (name + ".png")
                images[system + "/" + name] = "data:image/png;base64," + b64encode(
                    path.read_bytes()
                ).decode("ascii")
    return (
        """<!doctype html>
<html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>ProbRAW · Resultados de revelado</title>
<style>
*{box-sizing:border-box}body{margin:auto;max-width:1880px;padding:clamp(14px,3vw,44px);background:#12171c;color:#f5f5f3;font:16px/1.5 system-ui}
header,.options,nav{display:flex;gap:12px;align-items:center;flex-wrap:wrap}header{justify-content:space-between;border-bottom:1px solid #37424c;padding-bottom:16px}
small,footer{color:#adc2d2}h1{font-size:clamp(23px,3vw,34px);margin:0;letter-spacing:-.035em}
h2{font-size:15px;font-weight:600;color:#b6d7ee;margin:0 0 8px}
select,button{border:1px solid #41525e;padding:.48rem .68rem;color:#e3edf3;background:#1c2730;font:inherit;font-size:14px;border-radius:5px;cursor:pointer}
button[aria-pressed=true]{background:#9ae9ca;color:#142923;border-color:transparent;font-weight:600}button:hover,select:hover{border-color:#9ae9ca}
label{display:flex;align-items:center;gap:8px}nav{margin:18px 0 0;gap:6px}main{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:18px}
article{min-width:0}section{overflow:auto;border:1px solid #44535e;background:#222}img{display:block;width:100%;height:auto}
.real img{width:auto}.real{grid-template-columns:minmax(0,1fr)}
p{max-width:90ch;margin:18px 0}footer{margin-top:18px;font-size:14px}
@media(max-width:840px){main{grid-template-columns:minmax(0,1fr)}}
</style>
<header><div><small>ProbRAW 0.4.4 · Cola de revelado</small><h1>Qué pasó con cada archivo</h1></div>
<div class="options"><label>Sistema <select><option value="windows">Windows</option><option value="linux">Ubuntu</option></select></label><label><input type="checkbox">Tamaño real</label></div></header>
<nav aria-label="Ensayo"></nav><p role="status"></p>
<main><article><h2></h2><section tabindex="0"><img alt="Captura de referencia"></section></article><article><h2>Rust actual</h2><section tabindex="0"><img alt="Captura de esta revisión"></section></article></main>
<footer>Capturas completas de 1440 × 900 en Qt, a la misma escala. Las rutas temporales y los tiempos de cada ejecución pueden variar. La referencia se indica sobre cada imagen.</footer>
<script>
const scenes="""
        + json.dumps(SCENES, ensure_ascii=False)
        + """,images="""
        + json.dumps(images)
        + """;
const select=document.querySelector('select'),nav=document.querySelector('nav'),zoom=document.querySelector('input');
let current=0;
function show(i){
 current=i;
 const [name,a,b,description]=scenes[i];
 document.querySelector('[role=status]').innerText=description;
 document.querySelector('h2').innerText=a.startsWith('beta/')||a.endsWith('/python')?'Python beta':'Rust anterior';
 Array.from(nav.children).forEach((button,n)=>button.setAttribute('aria-pressed',String(n===i)));
 [a,b].forEach((key,n)=>{const img=document.images[n];img.src=images[select.value+'/'+key];img.alt=document.querySelectorAll('h2')[n].innerText+' · '+name;img.parentNode.scrollLeft=0});
}
scenes.forEach(([name],i)=>{const btn=document.createElement('button');btn.innerText=String(i+1)+' · '+name;btn.onclick=()=>show(i);nav.appendChild(btn)});
select.onchange=()=>show(current);
zoom.onchange=()=>document.querySelector('main').classList.toggle('real',zoom.checked);
show(0)
</script></html>
"""
    )


if __name__ == "__main__":
    (HERE / "comparar.html").write_text(render(), encoding="utf8", newline="\n")
