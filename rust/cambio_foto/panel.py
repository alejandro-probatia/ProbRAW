"""Panel local de los ensayos funcionales en Windows."""
import base64
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
RECENT = {
    1: ("Al exportar desde una sesión nueva se conserva una copia del perfil ProPhoto en la carpeta de configuración. Se cotejaron el archivo y el ICC incrustado.",
        "Comprobar el traslado de sesiones antiguas y los perfiles externos que cambian de ruta."),
    2: ("Cambiar de carpeta o recargarla anula una exportación pendiente. Dos fotos llamadas B.dng en directorios distintos conservaron sus ajustes.",
        "Repetir con carpetas de red, unidades extraíbles y pérdida de acceso durante la lectura."),
    3: ("Se comprobó la primera y la última selección de una carpeta de 512 TIFF, los saltos rápidos y la recuperación al elegir una foto dañada.",
        "Medir la respuesta con tarjetas reales, RAW de mayor tamaño y más modelos de cámara."),
    4: ("La nitidez aplicada durante la lectura reapareció en la foto correcta. La ficha de ajustes de cada DNG registra sus exportaciones sin duplicados.",
        "Ampliar el ensayo a otros controles y archivos de ajustes antiguos."),
    6: ("Las tres recetas comunes a la beta y a Rust tienen la misma huella. La referencia de carta y los argumentos de Argyll cambian al editar sus controles.",
        "Probar recetas importadas que tengan opciones antiguas o incompletas."),
    8: ("En cuatro tamaños de ventana coinciden las posiciones de 25 controles con Rust anterior. Se midieron tres diferencias con Python. El menú Archivo ofrece abrir una imagen y exportar el TIFF.",
        "Revisar el foco, el escalado y las ventanas físicas con varios monitores."),
    12: ("En los TIFF, PNG y JPEG de control el revelado individual conservó todas las muestras RGB. La nitidez de B se mantuvo al reabrir el archivo.",
         "Ampliar a formatos con transparencia, perfiles distintos y varias combinaciones de ajustes."),
    22: ("Las 38 entregas corresponden a la foto elegida. En tres TIFF de control coinciden con Python los bytes anteriores a la firma.",
         "Revisar los nombres propuestos, las firmas y la cancelación al elegir una tercera fotografía."),
    23: ("Se canceló una cola en marcha y se recuperaron las tareas pendientes. Las entregas anteriores conservaron sus nombres.",
         "El cierre brusco se ensayó en la revisión anterior. Queda repetirlo con interrupciones físicas y carpetas remotas."),
    24: ("El lote mixto informó de tres TIFF y dos errores. Tras reparar los archivos se procesaron los pendientes. En ausencia de C2PA no se generó ningún TIFF.",
         "Contrastar con Python las opciones de compresión, los mensajes y los tiempos."),
    25: ("Las huellas de los originales permanecieron intactas. Al cambiar de selección con el diálogo de guardado abierto no se produjo una entrega.",
         "Probar permisos limitados, nombres reservados y desconexión de la unidad."),
    27: ("La consola verificó la firma de Proof y las huellas del origen y del TIFF en las 38 salidas de la prueba de selección.",
         "La beta dejó archivos firmados fuera del historial al fallar una comprobación de color. Revisar la diferencia y ensayar identidades externas."),
    28: ("Se registró C2PA en las 38 salidas. En una copia sin la biblioteca, la interfaz identificó el componente que falta y explicó cómo recuperar el paquete.",
         "La identidad de ensayo es local. Queda validar la confianza externa, la cadena y el sellado de tiempo."),
}
VIEWS = [
    ("menu", "Exportar B", "Rust anterior", "Se eligió B y se firmó A. El archivo y su firma eran válidos, aunque pertenecían a otra foto.",
     "La orden espera a que se cargue B. La selección, el nombre sugerido y el origen de Proof coinciden."),
    ("otra", "Elegir C", "Rust anterior", "Se guardó A al pedir B y elegir C de inmediato.",
     "El visor muestra C y se anula la petición anterior. No se guarda ningún archivo."),
    ("fallo", "DNG dañado", "Rust anterior", "Al solicitar el DNG ilegible se exportó A, la fotografía previa.",
     "Se informa del error de lectura y se conserva la imagen anterior sin exportarla."),
    ("cambio", "Otra carpeta", "Rust anterior", "Se exportó A antes de abrir la segunda carpeta.",
     "La orden de la carpeta anterior se anula. Los dos archivos B.dng se tratan por separado."),
    ("edicion", "Nitidez", "Rust anterior", "La salida pertenecía a A y su nitidez era 0.",
     "El archivo corresponde a B y registra una nitidez de 0,73. Al reabrir se obtienen los mismos píxeles."),
    ("tiff_rapida", "TIFF", "Rust anterior", "Se guardó la foto B y se aplicó una curva de revelado a la imagen ya procesada.",
     "La salida es C. Todos sus valores RGB coinciden tras ampliar la profundidad de 8 a 16 bits."),
    ("penultima", "512 fotos", "Rust anterior", "Se pidió la foto 0510 y el registro de Proof identificó la 0509.",
     "Se exportó la foto 0510. Las imágenes de control comparten píxeles y se distinguen por la ruta registrada."),
    ("configurada", "Carta e ICC", "Rust anterior", "La receta de Proof omitía la carta y los argumentos de Argyll que se ven en el panel.",
     "La receta registra Carta local.json y la calidad alta. El ICC de la sesión coincide con el perfil incrustado."),
]


def render():
    prior = (HERE.parent / "cola_windows/analisis.html").read_text("utf8")
    top = prior.split("</style>")[0]
    groups, controls = prior.split('<section id="groups">')[1].split("<script>")
    before, *rows = groups.split("<article")
    assert len(rows) == 34
    before = before.replace("pruebas de 12 grupos", f"pruebas de {len(RECENT)} grupos")
    matrix = []
    for i, row in enumerate(rows, 1):
        active = i in RECENT
        row = re.sub('data-new="[01]"', f'data-new="{int(active)}"', row)
        row = re.sub(' · (Ensayo actual|Historial)</small>',
                     ' · ' + ('Ensayo actual' if active else 'Historial') + '</small>', row)
        row = row.replace('href="RESULTADO.md"', 'href="../cola_windows/RESULTADO.md"')
        if active:
            check, pending = RECENT[i]
            row = row.split('</h3></div>')[0] + '</h3></div>\n' + (
                f'<div>{check}</div><div class="next">{pending}</div>\n<details>'
                '<summary>Pruebas y manual</summary><a href="RESULTADO.md">Ensayo actual</a> · '
            ) + row.split('Pruebas y manual</summary>')[1]
        matrix.append("<article" + row)
    body = """
</style><body><header><div><small>ProbRAW · Windows x64 · 17 dic 2026</small>
<h1>¿Qué foto se exportó?</h1>
<p>Al pasar de A a B y guardar enseguida, la versión anterior podía exportar y firmar A. Ahora la orden espera a que se cargue B y se cancela si cambia la selección.</p>
<nav><a href="#pruebas">Comparar las pantallas</a><a href="#groups">Ver los 34 grupos</a><a href="RESULTADO.md">Informe técnico</a></nav>
<section class="nums"><div><b>60</b>acciones por versión</div><div><b>38 / 38</b>orígenes correctos</div><div><b>40 / 40</b>casos de consola</div><div><b>184 / 184</b>pruebas de escritorio</div></section>
</div></header><main>
<h2>Por qué se comprueba la selección</h2>
<p>En 29 de las 51 salidas anteriores la foto identificada en Proof no era la seleccionada al pulsar Exportar. Las firmas eran válidas. Este ensayo fuerza cambios rápidos, errores y cancelaciones para detectar el fallo. Las cifras no estiman su frecuencia en el uso diario.</p>
<p class="note"><strong>Qué revisar en entregas anteriores.</strong> Si se guardó una imagen mientras se cargaba otra, cotejar el nombre, la ruta y la huella del original que figura en Proof con la foto que se quería revelar.</p>
<h2 id="pruebas">Antes y después</h2>
<p>Elige una acción y alterna las dos versiones. Las capturas muestran el estado final de Qt. Los textos explican qué archivo se escribió y qué quedó registrado en Proof.</p>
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
<h2>Color y firma</h2>
<p>En diez comparaciones con TIFF, PNG y JPEG coinciden los 1.817.856 valores RGB comprobados. Para los originales de ocho bits se ha usado su valor equivalente en dieciséis bits. Las tres exportaciones de DNG comparadas con Python producen los mismos píxeles y la misma receta.</p>
<details><summary>Qué sigue siendo distinto</summary>
<p>Las firmas C2PA y las fechas cambian en cada ejecución. Sin sesión activa también cambia la ruta auxiliar del ICC. En dos entregas de B, Python mostró un error de color después de firmar el TIFF y no actualizó el historial.</p>
<p>Si se elige C mientras se carga B, Rust descarta la orden pendiente. La beta ya había empezado a exportar B. Estas diferencias se mantienen abiertas para revisión.</p>
<p>Qt se ejecutó en segundo plano. Siguen pendientes los diálogos de Windows en el escritorio físico, la instalación real y la confianza de los certificados externos.</p></details>
<section id="groups">"""
    return top + body + before + "".join(matrix) + "<script>" + controls


if __name__ == "__main__":
    (HERE / "analisis.html").write_text(render(), encoding="utf8", newline="\n")
