"""Panel local de los ensayos funcionales en Windows."""
import base64
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
RECENT = {
    1: ("En dos sesiones se exportó la misma imagen con y sin los ajustes de la cola. Las salidas conservaron el origen correcto.",
        "Probar sesiones antiguas trasladadas y cambios de ruta del ICC."),
    2: ("Cambiar de carpeta anuló la exportación pendiente. Dos fotos llamadas B.dng en carpetas distintas conservaron sus ajustes.",
        "Probar unidades extraíbles y pérdida de acceso durante la lectura."),
    3: ("Se probaron la primera y las últimas fotos de una carpeta de 512 TIFF, cambios rápidos y una foto dañada.",
        "Medir la respuesta con tarjetas y más cámaras."),
    4: ("La nitidez del 73 % se recuperó al volver a la foto. Una sustitución del archivo con el mismo nombre arrancó sin el ajuste anterior.",
        "Ampliar la prueba a ajustes antiguos y carpetas compartidas."),
    6: ("Al abrir una foto con receta sRGB o importarla después coinciden los píxeles, la curva, el ICC y la huella de la receta.",
        "Revisar el tratamiento de recetas científicas sobre una foto ya procesada."),
    7: ("Al sumar 1 EV, deshacer y rehacer, cambian el visor, el PNG y el TIFF. Se cotejaron 42 estados adicionales de historial en TIFF y DNG.",
        "Probar secuencias largas y sesiones de versiones anteriores."),
    8: ("En cuatro tamaños de ventana se conservaron las posiciones de los 25 controles de la revisión Rust anterior. Quedan tres diferencias con Python.",
        "Probar foco, escalado y varios monitores en un escritorio físico."),
    10: ("Los 20 PNG coinciden con la vista sRGB. Cinco archivos coinciden byte a byte con los exportados por la beta.",
         "Ampliar a dimensiones y configuraciones de monitor distintas."),
    12: ("En TIFF, PNG y JPEG se conserva el valor original sin ajustes. Los cambios de curva y exposición ya afectan también a la selección por miniatura.",
         "Ampliar a transparencia, otros perfiles y combinaciones de detalle."),
    18: ("Se asignaron sRGB, Adobe RGB y ProPhoto RGB. Deshacer y rehacer restauran el perfil incrustado sin aplicar otra curva.",
         "Revisar cuándo se debe convertir el color entre perfiles y cuándo basta con asignar el ICC."),
    22: ("En 60 TIFF se comprobó el origen solicitado. Al usar Abrir, la miniatura o la reapertura coinciden muestras, receta, ICC y bytes anteriores a la firma.",
         "Revisar las diferencias con la beta y los nombres propuestos."),
    23: ("Se canceló una cola en marcha y se completó el reintento sin sustituir entregas previas.",
         "El cierre forzado se comprobó en una versión anterior. Falta repetirlo en esta compilación."),
    24: ("Con ajustes se midió −1 EV y sin ellos 0 EV. La cola mixta informó de tres TIFF y dos errores antes de la reparación.",
         "Revisar compresión, mensajes y tiempos frente a la beta."),
    25: ("El cambio de contenido de la foto abierta impidió guardar el TIFF en las dos vías de apertura. Se mantuvieron intactos los originales de control.",
         "Probar pérdidas de conexión y permisos restrictivos durante la escritura."),
    27: ("Los 62 documentos Proof de estas pruebas pasaron la verificación local. Las cinco entregas de la beta permiten distinguir un fallo de color de una firma válida.",
         "Revisar las diferencias de historial, fechas y rutas auxiliares."),
    28: ("Se comprobó la firma de los TIFF. Sin la biblioteca C2PA se detuvo la entrega y se identificó el componente que falta.",
         "Quedan la confianza externa, la cadena de certificados y el sellado de tiempo."),
}
VIEWS = [
    ("menu", "Abrir imagen", "Rust anterior", "La pantalla parecía correcta. El TIFF guardado volvía a aplicar gamma 1,8. Algunas muestras cambiaban en 13.970 niveles de 65.535.",
     "Sin ajustes se conservan las 259.200 muestras de la foto de control al ampliar de 8 a 16 bits."),
    ("miniatura", "Miniatura", "Rust anterior", "La misma fotografía daba otro TIFF al elegirla desde la tira.",
     "Coinciden los píxeles, el perfil y la receta con Abrir imagen. La firma de cada entrega es distinta."),
    ("claro", "Subir 1 EV", "Rust anterior", "La interfaz indicaba el cambio de exposición, pero los valores del TIFF permanecían iguales.",
     "La foto se aclara. Cada muestra se duplica hasta el máximo. Deshacer y rehacer recuperan ambas versiones."),
    ("importada", "Importar receta", "Rust anterior", "La receta pedía sRGB y se mantenía ProPhoto RGB.",
     "La pantalla y el ICC del TIFF indican sRGB. Deshacer restaura ProPhoto RGB y Rehacer vuelve a sRGB."),
    ("srgb", "Asignar ICC", "Rust anterior", "La tira permitía cambiar el perfil. Se repite este control para vigilar el efecto del cambio de curva.",
     "Se asigna sRGB. Los valores RGB se mantienen y cambia su interpretación mediante el ICC."),
    ("sustituta", "Mismo nombre", "Rust anterior", "Se reemplazó el archivo y la foto nueva heredó la nitidez del 70 %.",
     "Se comprueba el contenido al reabrir. La foto nueva coincide con su copia de control sin ajustar."),
    ("con", "Lote con ajustes", "Rust anterior", "El lote registró −1 EV, aunque entregó los mismos píxeles que la foto sin editar.",
     "Las 259.200 muestras coinciden con el cálculo independiente de −1 EV y con el TIFF individual editado."),
    ("sin", "Lote sin ajustes", "Rust anterior", "El informe seguía indicando −1 EV aun con la opción de aplicar ajustes desactivada.",
     "El lote mantiene los píxeles originales y registra una exposición de 0 EV."),
]


def render():
    prior = (HERE.parent / "cambio_foto/analisis.html").read_text("utf8")
    top = prior.split("</style>")[0]
    groups, controls = prior.split('<section id="groups">')[1].split("<script>")
    before, *rows = groups.split("<article")
    assert len(rows) == 34
    before = before.replace("pruebas de 13 grupos", f"pruebas de {len(RECENT)} grupos")
    matrix = []
    for i, row in enumerate(rows, 1):
        active = i in RECENT
        row = re.sub('data-new="[01]"', f'data-new="{int(active)}"', row)
        row = re.sub(' · (Ensayo actual|Historial)</small>',
                     ' · ' + ('Ensayo actual' if active else 'Historial') + '</small>', row)
        row = row.replace('<a href="RESULTADO.md">Ensayo actual</a>', '<a href="../cambio_foto/RESULTADO.md">Selección anterior</a>')
        if active:
            check, pending = RECENT[i]
            row = row.split('</h3></div>')[0] + '</h3></div>\n' + (
                f'<div>{check}</div><div class="next">{pending}</div>\n<details>'
                '<summary>Pruebas y manual</summary><a href="RESULTADO.md">Ensayo actual</a> · '
            ) + row.split('Pruebas y manual</summary>')[1]
        matrix.append("<article" + row)
    body = """
</style><body><header><div><small>ProbRAW · Windows x64 · 17 dic 2026</small>
<h1>¿Cambia la foto según cómo se abre?</h1>
<p>En la versión anterior, guardar desde Archivo podía aclarar una foto que ya estaba procesada. Al elegir la misma imagen desde la tira, algunos ajustes no tenían efecto. Ahora coinciden los resultados de las dos vías.</p>
<nav><a href="#pruebas">Comparar las pantallas</a><a href="#groups">Ver los 34 grupos</a><a href="RESULTADO.md">Informe técnico</a></nav>
<section class="nums"><div><b>112</b>acciones por versión Rust</div><div><b>62 / 62</b>TIFF verificados</div><div><b>20 / 20</b>PNG iguales a la vista</div><div><b>189</b>pruebas de escritorio</div></section>
</div></header><main>
<h2>Cómo se comprobó el resultado</h2>
<p>Abrimos cinco archivos desde el menú, la tira de miniaturas y el menú de nuevo. En las tres rutas coinciden los píxeles, la receta, el perfil ICC y los bytes del TIFF previos a la firma. Los originales procesados se conservan sin ajustes. El DNG se revela con su receta.</p>
<p class="note"><strong>Qué revisar en entregas anteriores.</strong> Comparar los TIFF guardados desde Archivo con la imagen vista. Si se aplicó exposición en la tira o en un lote, comprobar el efecto en los píxeles además del valor registrado en Proof.</p>
<h2 id="pruebas">Antes y después</h2>
<p>Elige una acción y alterna las capturas. Algunas pantallas se ven iguales. El pie de cada imagen explica qué se comprobó en el archivo guardado.</p>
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
<button id="prior" aria-pressed="false">Rust anterior</button><button id="now" aria-pressed="true">Rust actual</button>
<button id="enlarge" aria-pressed="false">Tamaño real</button></div><div aria-live="polite">""" + "\n".join(views)
    body += """</div></div>
<h2>Qué queda abierto</h2>
<p>Las cinco vistas PNG coinciden con Python. En cuatro casos, la beta escribió un TIFF firmado y luego mostró un error. En el DNG, redondear a 8 bits como el visor elimina la diferencia de la comprobación de color. En los cuatro archivos ya procesados se corrigió la segunda curva.</p>
<details><summary>Alcance de la comprobación</summary>
<p>Son pruebas en Windows con Qt en segundo plano. La consola pasó 40 casos y se repitieron 60 acciones de selección rápida. Los resultados incluyen controles de calidad y pruebas diseñadas para provocar fallos. Las cifras no son un porcentaje de migración.</p>
<p>Siguen en revisión los perfiles y el color, las firmas, el historial, los mensajes, la cancelación y la compresión. También faltan la instalación y las pruebas con ventanas físicas.</p></details>
<section id="groups">"""
    return top + body + before + "".join(matrix) + "<script>" + controls


if __name__ == "__main__":
    (HERE / "analisis.html").write_text(render(), encoding="utf8", newline="\n")
