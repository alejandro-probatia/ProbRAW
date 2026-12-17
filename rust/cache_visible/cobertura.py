"""Panel local de las pruebas de ProbRAW en Windows."""

import base64
import runpy
import sys
from collections import Counter
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
sys.path.insert(0, str(RUST))
from estado import generar as history

# Sólo se etiqueta como repetido el recorrido especificado en el informe.
RETESTED = {3, 8, 9, 11, 20, 29, 31}
ACTIONS = (
    ("0/cancelar-activa", "Preparar", "Hay cuatro RAW y un TIFF. El contador tiene cuatro pasos. Se muestra el nombre del archivo en curso."),
    ("0/cancelar-fin", "Detener", "El programa termina la primera foto y conserva su vista. Las otras tres quedan pendientes."),
    ("0/continuar", "Reanudar", "Al solicitar la carpeta de nuevo, se crean dos vistas y se aprovecha una. El cuarto DNG está dañado."),
    ("0/continuar-detalle", "Ver errores", "El detalle identifica el archivo. La prueba comprobó la copia del texto completo y que el original no cambió."),
    ("0/repetir", "Repetir", "Las tres vistas válidas se reutilizan. Se vuelve a intentar el archivo dañado y se informa del error."),
    ("1/escape-activa", "Usar Esc", "En la segunda apertura se vacía la caché y se detiene otra vez con Esc. Una foto termina y tres quedan pendientes."),
)


def render():
    matrix = runpy.run_path(str(RUST / "functional/matrix.py"))["ROWS"]
    items = (HERE / "recorridos.txt").read_text("utf8").splitlines()
    assert len(items) == len(matrix) == 34
    rows = []
    counts = Counter()
    for i, (item, cap) in enumerate(zip(items, matrix, strict=True), 1):
        name, kind, seen, todo, refs = item.split("|")
        assert name == cap.name
        counts[kind] += 1
        links = [f'<a href="../../docs/MANUAL_USUARIO.es.md#L{cap.manual}">Manual · línea {cap.manual}</a>']
        for ref in refs.split():
            path = history.PATHS.get(ref, ref if "." in ref else f"{ref}/RESULTADO.md")
            assert (RUST / path).is_file()
            label = "Informe actual" if ref == "cache_visible" else Path(ref).name.replace("_", " ")
            links.append(f'<a href="../{path}">{escape(label)}</a>')
        current = i in RETESTED
        label = "Ensayo actual" if current else "Historial"
        rows.append(f"""<article data-kind="{kind}" data-new="{int(current)}">
        <div><small>{i:02} · {kind} · {label}</small><h3>{escape(name)}</h3></div>
        <div>{escape(seen)}</div><div class="next">{escape(todo)}</div>
        <details><summary>Pruebas y manual</summary>{" · ".join(links)}</details></article>""")
    assert counts == {"Diferencia": 22, "Ampliar": 5, "Entorno": 6, "Documentación": 1}
    filters = "".join(f'<option value="{k}">{k} ({v})</option>' for k, v in counts.items())
    scenes = []
    buttons = []
    for i, (path, title, caption) in enumerate(ACTIONS):
        b64 = base64.b64encode((HERE / f"results/windows/cache/{path}.png").read_bytes()).decode()
        selected = "true" if not i else "false"
        buttons.append(f'<button data-i="{i}" aria-pressed="{selected}">{i+1} {title}</button>')
        scenes.append(f'<figure{"" if not i else " hidden"}><figcaption>{caption}</figcaption>'
                      f'<div class="pic"><img alt="{title} en ProbRAW" src="data:image/png;base64,{b64}"></div></figure>')
    return TEMPLATE.replace("@ROWS@", "\n".join(rows)).replace("@FILTERS@", filters).replace(
        "@BUTTONS@", "".join(buttons)).replace("@SCENES@", "\n".join(scenes))


TEMPLATE = """<!doctype html>
<html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>ProbRAW · Pruebas funcionales en Windows</title>
<style>
*{box-sizing:border-box}body{margin:0;color:#172e3c;background:#f6f7f5;font:16px/1.53 'Segoe UI',sans-serif}
main,header>div{max-width:1220px;margin:auto;padding:28px 4%}header{background:#102b38;color:#eff8f6}
header a{color:#a5ebd6}h1,h2,h3{line-height:1.13;letter-spacing:-.025em;margin:.3em 0}
h1{font-size:clamp(2rem,4vw,3.8rem)}h2{font-size:1.7rem}h3{font-size:1.16rem}p{max-width:80ch}
a{color:#08665d;text-underline-offset:3px}small{font-size:.77rem;letter-spacing:.04em;font-weight:650;color:#136b63}
header small{color:#97decf}nav,.filters,section.nums{display:flex;gap:.45rem;flex-wrap:wrap;align-items:center}
.nums{justify-content:space-between;padding:1rem 0;border-top:1px solid #41626b}.nums b{font-size:1.6rem;display:block}
nav{margin:1rem 0}button,input,select{font:inherit;padding:.45rem .72rem;max-width:100%;min-width:0;background:#fff;border:1px solid #91a6ae;border-radius:6px;color:#163242}
:focus-visible{outline:3px solid #e89113;outline-offset:3px}button,select,summary{cursor:pointer}button[aria-pressed=true]{color:white;background:#12675e}
input{flex:1;min-width:min(100%,210px)}figure{margin:0}figcaption{margin-bottom:12px}.pic{max-height:62vh;overflow:auto;background:#202020;border:1px solid #546775}
.pic img{display:block;max-width:100%;max-height:60vh;margin:auto}.zoom img{max-width:none;max-height:none}#groups{margin-top:2.6rem}
article,.cols{display:grid;grid-template-columns:1fr 1.45fr 1.35fr;gap:12px 26px;padding:20px 0;border-top:1px solid #bccbcd}
.cols{font-weight:bold;font-size:.87rem;padding:10px 0}.next{color:#7a4415}article[data-kind=Diferencia] small{color:#8e4523}
details{grid-column:1/-1;font-size:.89rem}summary{color:#17665f}output{display:block;margin:1rem 0;font-weight:600}
[hidden]{display:none!important}footer{margin-top:28px;padding-top:14px;border-top:1px solid #aebdc1}
@media(max-width:730px){article{display:block}.cols{display:none}article div,.next{margin-bottom:.55rem}.next:before{content:'Por comprobar · ';font-weight:bold}.nums div{width:47%}nav button{font-size:.91rem}main,header>div{padding:22px 5%}}
</style>
<body><header><div><small>ProbRAW · 0.4.4 · Windows x64 · 17 dic 2026</small>
<h1>Pruebas funcionales</h1>
<p>El programa detecta un RAW sustituido y permite detener el precálculo sin perder las vistas terminadas. Quedan diferencias que revisar antes de retirar la beta.</p>
<section class="nums"><div><b>40 / 40</b>casos de consola</div><div><b>175 / 175</b>pruebas de escritorio</div>
<div><b>50 / 50</b>TIFF sin cambios¹</div><div><b>400 / 400</b>clics precisos a 1:1</div></section>
<a href="#groups">Explorar los 34 grupos</a> · <a href="RESULTADO.md">Informe técnico</a></div></header>
<main><p>¹ Comparados byte a byte con la compilación anterior de Rust en Windows. Las firmas son válidas. Las huellas de los informes y de las firmas difieren. El conjunto de consola incluye 20 errores esperados.</p>
<h2>Preparar la caché de una carpeta</h2>
<p>Capturas de la aplicación en una sesión de prueba con Qt fuera de pantalla. Se pueden ampliar para leer la barra inferior y el nombre del archivo.</p>
<nav aria-label="Pasos del ensayo">@BUTTONS@<button id="enlarge" aria-pressed="false">Tamaño real</button></nav>
<section id="gallery" aria-live="polite">@SCENES@</section>
<section id="groups"><h2>Qué se ha comprobado y qué falta</h2>
<p>Los 34 grupos proceden del manual. Siete tienen recorridos repetidos en esta compilación. El resto recoge pruebas anteriores. Cada grupo se clasifica por el trabajo pendiente más relevante. Una diferencia puede corresponder a una corrección de la beta.</p>
<div class="filters"><input type="search" aria-label="Buscar una función" placeholder="Buscar por función o resultado">
<select aria-label="Trabajo pendiente"><option value="">Todos los grupos</option>@FILTERS@</select>
<button id="new" aria-pressed="false">Solo ensayos actuales</button><button id="clear">Restablecer</button></div>
<output aria-live="polite"></output><div class="cols"><span>Función</span><span>Resultado observado</span><span>Por comprobar</span></div>@ROWS@</section>
<footer>Pruebas con datos de control. Falta validar la interacción en un escritorio físico de Windows. La integración de Ubuntu y la validación de macOS quedan aplazadas.</footer></main>
<script>
const one=s=>document.querySelector(s),all=s=>[...document.querySelectorAll(s)];
const key=s=>s.toLowerCase().normalize("NFD").replace(/[\\u0300-\\u036f]/g,"");
function toggle(b){const on=b.getAttribute("aria-pressed")!=="true";b.setAttribute("aria-pressed",on);return on}
function filter(){
 const q=key(one('input').value.trim()),k=one('select').value,live=one('#new').getAttribute('aria-pressed')==='true';
 let n=0;
 for(const r of all('article')){r.hidden=(live&&r.dataset.new!=='1')||(k&&r.dataset.kind!==k)||!key(r.textContent).includes(q);if(!r.hidden)n++}
 one('output').textContent=n+' de 34 grupos';
}
one('input').oninput=one('select').onchange=filter;one('#new').onclick=e=>{toggle(e.target);filter()};
one('#clear').onclick=()=>{one('input').value='';one('select').value='';one('#new').setAttribute('aria-pressed',false);filter()};
for(const b of all('[data-i]'))b.onclick=()=>{
 for(const a of all('[data-i]'))a.setAttribute('aria-pressed',a===b);
 all('figure').forEach((f,i)=>{f.hidden=i!==Number(b.dataset.i)})};
one('#enlarge').onclick=e=>{const on=toggle(e.target);one('#gallery').classList.toggle('zoom',on);e.target.textContent=on?'Ajustar al ancho':'Tamaño real'};
filter()
</script></body></html>
"""


if __name__ == "__main__":
    (HERE / "cobertura.html").write_text(render(), encoding="utf8", newline="\n")
