"""Matriz funcional de Windows. Las capturas son de las pruebas de esta revisión."""
import base64
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
RECENT = {
    1: ("Al abrir una sesión interrumpida se verifican sus entregas. Tres de las cuatro sesiones antiguas se recuperaron sin volver a crear una versión.",
        "Si la sesión antigua aún dice pendiente y carece del registro de entrega, puede repetirse una exportación. Revisar sesiones trasladadas y rutas largas."),
    4: ("Tras el cierre brusco y la reapertura del DNG de prueba se conserva una sola exportación en su archivo de ajustes. Antes figuraban dos.",
        "Ampliar la prueba a RAW de otras cámaras, ajustes antiguos y perfiles modificados bajo el mismo identificador."),
    8: ("Las posiciones de 25 controles coinciden con la edición Rust anterior en los cuatro tamaños. Tres difieren de la beta. De 48 capturas, 37 coinciden píxel a píxel con Rust anterior.",
        "Revisar las 11 capturas restantes, los textos largos, el foco y el cambio físico entre pantallas."),
    9: ("Se probaron ajustes de vista, giro y recorte a cinco escalas del 100 al 200 %. La prueba anterior incluyó 180 vistas al 100 % y 400 clics.",
        "Repetir la navegación rápida, el zoom con RAW grandes y los cambios de monitor."),
    11: ("Se verificaron los 50 TIFF de recorte, giro y nivelado. Coinciden con los anteriores. Los informes tienen distinta huella y coinciden al normalizar las rutas temporales.",
         "Contrastar las diferencias con la beta, los gestos bajo carga y recetas antiguas con giro."),
    23: ("Se evitaron 14 repeticiones en 9 de 16 escenarios. Al reabrir quedan solo los trabajos sin verificar. También se ensayó la cancelación con dos perfiles.",
         "Probar un volumen de ensayo lleno y cierres durante la escritura. En esta revisión se inyectó el error de Windows 112 y se bloqueó un archivo real."),
    24: ("Coinciden 4 TIFF con Python sin compresión y 4 con Rust anterior en ZIP. Con selección y carpeta coinciden 12 TIFF y, al fijar el reloj, 14 JSON.",
         "Revisar la compresión omitida por la beta y las diferencias de fecha y firma con el reloj real."),
    25: ("Las huellas de los originales y de la copia previa se conservaron. Se detectaron una firma alterada y un TIFF cambiado. Un cambio de perfil dejó la fila a la vista.",
         "Probar recursos de red, dos instancias escribiendo en el mismo destino y cortes durante la publicación."),
    27: ("Los dos programas verificaron los mismos 50 conjuntos válidos y 150 alterados. Coincidieron la salida normal, los errores y los códigos 0 y 2.",
         "Los nuevos documentos conservan fechas y firmas distintas. Revisar claves discordantes y contraseñas incorrectas."),
    28: ("Se detectó la ausencia de la biblioteca de C2PA y el lote quedó con cinco errores y cero TIFF. El ZIP completo contiene la biblioteca.",
         "El aviso de soporte ausente recomienda pip. En Windows se debe restaurar el paquete completo. Queda por adaptar el texto heredado de la beta."),
    31: ("Se comprobaron los 40 casos de consola, la ejecución del portátil y 695 archivos de la distribución. El instalador contiene el mismo programa.",
         "Instalar, actualizar y desinstalar en un Windows aislado. Repetir con usuario sin privilegios."),
    34: ("En once escenarios se terminó el proceso de prueba sin cerrar la sesión de forma normal. Al reabrir se recuperaron los trabajos verificados, incluso con dos entregas simultáneas.",
         "Quedan las pruebas de salida en escritorio físico, un corte de alimentación y un cierre mientras se escribe un archivo."),
}
VIEWS = [
    ("despues", "Una entrega", "Beta Python",
     "La beta muestra las cinco filas, incluida la foto entregada. Al repetir el lote crea otra versión.",
     "Quedan cuatro filas. El primer TIFF supera la verificación y se retira de la cola."),
    ("todas", "Dos errores", "Beta Python",
     "La beta vuelve a exportar tres fotos e indica «Completado» aunque hay dos errores.",
     "Las tres entregas verificadas se conservan. Tras reintentar, el resumen indica cero TIFF nuevos y dos errores."),
    ("paralelo", "En paralelo", "Rust anterior",
     "Los dos trabajos publicaron sus TIFF antes de que la ventana actualizara las filas. Al reabrir siguen las cinco.",
     "Se reconocen las dos entregas. Solo quedan tres trabajos para el próximo intento."),
    ("completa", "Lote terminado", "Rust anterior",
     "La cola muestra de nuevo tres fotos ya exportadas. Un segundo intento duplica el lote.",
     "Las tres parejas de TIFF y Proof superan la comprobación. La cola se abre vacía."),
    ("cambiada", "TIFF alterado", "Rust anterior",
     "Un TIFF cambió en un bit después de interrumpir el lote. El estado antiguo sigue dándolo por terminado.",
     "La fila se marca con error. El reintento conserva el TIFF alterado y genera una versión nueva."),
    ("bloqueo", "Sesión bloqueada", "Rust anterior",
     "Windows impidió guardar el estado del lote. La primera imagen ya estaba en el destino.",
     "Tras el bloqueo se identifica la entrega y quedan cuatro filas. El mensaje conserva el error de Windows."),
]


def render():
    prior = (HERE.parent / "contraprueba_windows/analisis.html").read_text("utf8")
    top = prior.split("</style>")[0]
    groups, controls = prior.split('<section id="groups">')[1].split("<script>")
    before, *rows = groups.split("<article")
    assert len(rows) == 34
    before = before.replace("Ocho tienen recorridos repetidos en esta compilación.",
                            f"Se han repetido pruebas de {len(RECENT)} grupos en esta compilación de Windows.")
    matrix = []
    for i, row in enumerate(rows, 1):
        active = i in RECENT
        row = re.sub('data-new="[01]"', f'data-new="{int(active)}"', row)
        row = re.sub(' · (Ensayo actual|Historial)</small>',
                     ' · ' + ('Ensayo actual' if active else 'Historial') + '</small>', row)
        row = row.replace(">Informe actual</a>", ">Caché y visor</a>")
        if active:
            check, pending = RECENT[i]
            row = row.split('</h3></div>')[0] + '</h3></div>\n' + (
                f'<div>{check}</div><div class="next">{pending}</div>\n<details>'
                '<summary>Pruebas y manual</summary><a href="RESULTADO.md">Informe de la cola</a> · '
            ) + row.split('Pruebas y manual</summary>')[1]
        matrix.append("<article" + row)
    body = """
.switch{display:flex;gap:.45rem;flex-wrap:wrap;margin:0 0 .85rem}
#enlarge{margin-left:auto}#gallery{padding:1rem;background:white;border:1px solid #d5dfde;border-radius:.5rem}
.note{padding:1em 1.2em;border-left:4px solid #b67a23;background:#fff5e3;max-width:none}
h2{margin-top:1.45rem}figcaption{min-height:3em}header nav a{margin-right:1rem}
@media(max-width:730px){#gallery{padding:.75rem}#enlarge{margin-left:0}figcaption{min-height:6rem}}
</style><body><header><div><small>ProbRAW · Windows x64 · 17 dic 2026</small>
<h1>Reanudar la cola de revelado</h1>
<p>Al abrir una sesión interrumpida, ProbRAW comprueba las fotos entregadas y mantiene a la vista las que necesitan revisión.</p>
<nav><a href="#pruebas">Comparar las pantallas</a><a href="#groups">Ver los 34 grupos de funciones</a><a href="RESULTADO.md">Informe técnico</a></nav>
<section class="nums"><div><b>16</b>escenarios de cola</div><div><b>14</b>copias evitadas</div><div><b>40 / 40</b>casos de consola</div><div><b>180 / 180</b>pruebas de escritorio</div></section>
</div></header><main>
<h2>Qué cambia al volver al trabajo</h2>
<p>En nueve escenarios se volvía a exportar al menos una imagen. Tras los mismos reintentos, el total pasó de 65 a 51 TIFF. Coinciden los bytes de los 51 archivos comunes. Se detectaron un TIFF alterado y una firma modificada a propósito. No se sobrescribió la versión anterior.</p>
<p class="note"><strong>Sesiones antiguas.</strong> Si se cerraron antes de registrar una entrega, la foto puede figurar como pendiente. Conviene revisar la carpeta de destino antes de reintentar. En una de cuatro pruebas con sesiones antiguas se creó una versión adicional.</p>
<h2 id="pruebas">Antes y después</h2>
<p>Elige una situación y alterna las dos versiones. Las capturas proceden de pruebas en Windows con Qt en segundo plano. Los cierres se provocaron en copias de prueba.</p>
<nav aria-label="Situación">"""
    views = []
    for i, (name, title, earlier, prior_text, now) in enumerate(VIEWS):
        body += f'<button data-i="{i}" aria-pressed="{str(i==0).lower()}">{title}</button>'
        for side, label, caption in (("antes", earlier, prior_text), ("actual", "Rust actual", now)):
            path = HERE / "results/windows/capturas" / f"{name}-{side}.png"
            img = base64.b64encode(path.read_bytes()).decode("ascii")
            hidden = "" if i == 0 and side == "actual" else " hidden"
            views.append(
                f'<figure data-case="{i}" data-side="{side}" data-label="{label}"{hidden}>'
                f'<figcaption><strong>{label} · {title}.</strong> {caption}</figcaption>'
                f'<div class="pic" tabindex="0"><img alt="{label} · {title}" src="data:image/png;base64,{img}"></div></figure>'
            )
    body += """</nav><div id="gallery"><div class="switch">
<button id="prior" aria-pressed="false">Beta Python</button><button id="now" aria-pressed="true">Rust actual</button>
<button id="enlarge" aria-pressed="false">Tamaño real</button></div><div aria-live="polite">""" + "\n".join(views)
    body += """</div></div>
<h2>Archivos y firmas</h2>
<p>Los 50 TIFF de recorte, giro y nivelado coinciden con Rust anterior. Al verificar los mismos conjuntos con la beta y la consola del ZIP coincidieron las 200 respuestas, incluidas las 150 pruebas con un archivo o una firma incorrectos.</p>
<details><summary>Qué sigue siendo distinto</summary>
<p>Al generar nuevos documentos cambian las fechas y las firmas. En lotes sin compresión coinciden cuatro TIFF con la beta. Con ZIP, Rust aplica la compresión solicitada y la beta la omite. Los mensajes de los lotes con errores también difieren.</p>
<p>La prueba de disco lleno reproduce el error 112 en una copia de desarrollo. El bloqueo del archivo de sesión sí se produjo en Windows. El instalador se inspeccionó sin instalarlo.</p></details>
<section id="groups">"""
    switch = """
function show(i,side){
 for(const a of all('[data-i]'))a.setAttribute('aria-pressed', Number(a.dataset.i)===i);
 for(const f of all('figure')){
   f.hidden=Number(f.dataset.case)!==i||f.dataset.side!==side;
   if(Number(f.dataset.case)===i&&f.dataset.side==='antes')one('#prior').textContent=f.dataset.label
 }
 one('#prior').setAttribute('aria-pressed',side==='antes');
 one('#now').setAttribute('aria-pressed',side==='actual')
}
for(const b of all('[data-i]'))b.onclick=()=>show(Number(b.dataset.i),'actual');
one('#prior').onclick=()=>show(Number(one('[data-i][aria-pressed=true]').dataset.i),'antes');
one('#now').onclick=()=>show(Number(one('[data-i][aria-pressed=true]').dataset.i),'actual');
"""
    controls = controls.split("for(const b of all('[data-i]'))")[0] + switch + "one('#enlarge').onclick" + controls.split("one('#enlarge').onclick")[1]
    return top + body + before + "".join(matrix) + "<script>" + controls


if __name__ == "__main__":
    (HERE / "analisis.html").write_text(render(), encoding="utf8", newline="\n")
