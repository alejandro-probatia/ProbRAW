"""Render the 34 action groups alongside the direct differential comparisons."""

from html import escape as esc

from verify import BASE, HERE, ROWS, check, load

notes = {
    3: (
        "Probado",
        "Se recuperan +0,85 EV, brillo 31 y nitidez 55. Tras editar a +0,65 EV, la segunda copia abre a cero con balance de cámara. Reabrir la primera recupera +0,65 EV. La lectura parcial se ejercita en Rust.",
    ),
    6: (
        "Probado",
        "Se deshace y rehace −1,25 EV. Al deshacer intensidad y enfoque se recupera el plano anterior.",
    ),
    7: (
        "Parcial",
        "En tres tamaños coinciden 25 rectángulos por sistema. La ventana de 1366 × 768 crece en ambos programas y hay diferencias de texto, iconos y estado.",
    ),
    8: (
        "Parcial",
        "La vista A/B se abre y se cierra. Se contrastó el zoom sincronizado y el ajuste a ventana. Pendiente el uso humano en distintos monitores.",
    ),
    11: (
        "Parcial",
        "Brillo y nitidez cambian el visor y la exportación. La curva de luminancia de cuatro puntos da el mismo TIFF que Python al activarla y desactivarla. Quedan combinaciones de canales y filtros.",
    ),
    13: (
        "Parcial",
        "Se ensayaron los 13 métodos de LibRaw disponibles en Windows y los siete de Linux en consola y en el selector del escritorio con un DNG sintético. También se comprobó el NEF con AHD, balance fijo y metadatos de cámara. Faltan otros sensores y opciones de lectura.",
    ),
    14: (
        "Parcial",
        "La detección automática, el muestreo y el rechazo de la captura NEF se ejecutaron sin delegación. Las cuatro esquinas y los parches se probaron también con un DNG sintético. Al reservar capturas se conserva al menos una para entrenar y se excluyen las últimas, incluso en los rechazos. Falta completar el lote automático con capturas válidas.",
    ),
    15: (
        "Parcial",
        "Se abrió el DNG, se calibró la receta, se generó el ICC con ArgyllCMS y se incrustó en el TIFF. La carta saturada fue rechazada. Pendientes capturas físicas y validación independiente.",
    ),
    17: (
        "Parcial",
        "Se comprobó el ICC de los tres espacios de salida y del perfil de sesión en la etiqueta 34675. Faltan otros perfiles, sesiones y equipos.",
    ),
    18: (
        "Parcial",
        "Se comprobó el cambio de vista e histograma del NEF. Se contrastaron los dos planos RGB de la carta TIFF con el entorno de cada sistema. Falta un monitor físico calibrado.",
    ),
    21: (
        "Probado",
        "Los ficheros TIFF RGB de 16 bits de los tres espacios coinciden íntegramente con Python en un NEF y un DNG sintético por plataforma. Sin extrapolar a otras recetas.",
    ),
    22: (
        "Parcial",
        "Se ensayaron altas, eliminación, duplicados, cambios de estado y persistencia. Falta recorrer todas las combinaciones de perfiles y reintentos.",
    ),
    23: (
        "Parcial",
        "Se produjeron dos derivados, dos lineales, dos firmas y un manifiesto. La fila dañada acabó en error. Se conservó el destino ocupado. Dos lotes JPEG de 12 bits coincidieron al repetir los mismos instantes de firma.",
    ),
    24: (
        "Probado",
        "Se mantuvieron los originales, el destino ocupado y el TIFF versionado. Se comprueba el SHA-256 del original al abrir y al entregar.",
    ),
    26: (
        "Parcial",
        "Se verificaron las dos firmas de cola. El lote con identidad local generada en un directorio temporal coincide con Python al reutilizar su identidad e instante UTC. La hora cambia las firmas entre ejecuciones independientes.",
    ),
    4: (
        "Probado",
        "Se guardaron y recuperaron perfiles de color, detalle y exportación RAW. Se probó pegar el bloque copiado y aplicarlo a la selección sin alterar las fotografías originales.",
    ),
    10: (
        "Probado",
        "Se compararon con Python los TIFF del recorte de 360 × 240, el giro de 90°, el nivelado y el historial. Se utilizó una carta de 720 × 480 con la misma imagen base.",
    ),
    12: (
        "Diferencia",
        "En un borde sintético a 5° coinciden MTF50, MTF50P, MTF30 y MTF10. La acutancia difiere en coma flotante. Se abrió el gráfico, se extrajo el CSV y se borró la medición. Falta una carta física.",
    ),
    16: (
        "Diferencia",
        "El campo CREATED puede diferir entre ejecuciones independientes. Cuando Python recibe el instante registrado por Rust, el CGATS y las salidas de consola coinciden íntegramente.",
    ),
    19: (
        "Parcial",
        "Se tomaron dos muestras del plano sRGB y se calcularon Lab D50, ΔE76 y ΔE00. Se compararon cuatro parejas de perfiles y se cambiaron las vistas 2D y 3D y el corte L*. Faltan la agrupación de muestras y la comprobación con un monitor físico.",
    ),
    25: (
        "Diferencia",
        "Las copias creadas por cada proceso tienen fechas de archivo distintas. Sobre el mismo TIFF físico se comparó el informe completo de metadatos, con los mensajes originales de ambos procesos.",
    ),
    27: (
        "Parcial",
        "Se ejecutaron las comparaciones de lectura y verificación de C2PA. Queda la incrustación de C2PA en las salidas nativas. La firma Ed25519 de Proof se ensaya por separado.",
    ),
    28: (
        "Probado",
        "Se creó, reutilizó y limpió la caché 1:1 de un DNG aislado. Antes y después de reabrir se comprobó la imagen del visor. La exportación vuelve al origen.",
    ),
    29: (
        "Diferencia",
        "Se compara el informe completo, incluida la memoria libre que devuelve el sistema en ese momento. Su variación queda registrada en la tabla de consola.",
    ),
    30: (
        "Parcial",
        "Se comprobó check-tools en consola y se abrió el diagnóstico desde el escritorio. El resultado depende de las herramientas y bibliotecas disponibles en cada sistema.",
    ),
    31: (
        "Parcial",
        "Se abrió Configuración global, se guardó el idioma y el firmante y se verificó que la frase de desbloqueo no figuraba en el archivo. Se consultó el catálogo inglés. Falta revisar todas las traducciones y ajustes C2PA.",
    ),
    32: (
        "Parcial",
        "El asistente seleccionó un instalador simulado por plataforma y rechazó rutas y hashes inválidos. No se descargó ni ejecutó ningún instalador. Falta validar una actualización publicada en cada sistema.",
    ),
}
tags = {
    "matched": "Coincide",
    "matched_error": "Error coincidente",
    "different": "Difiere",
    "blocked": "Requiere Python",
}


def cell(status):
    kind = (
        "ok"
        if status in ("Probado", "Coincide", "Error coincidente")
        else "open"
        if status in ("Pendiente", "Diferencia", "Difiere", "Requiere Python")
        else "partial"
    )
    return f'<span class="{kind}">{esc(status)}</span>'


def render(validate=True):
    if validate:
        for platform in ("Windows", "Linux"):
            check(platform)
    groups = []
    states = {}
    for i, row in enumerate(ROWS):
        state, note = notes.get(i, (row.status, row.evidence))
        assert state != "Bloqueo"
        states[state] = states.get(state, 0) + 1
        actions = " · ".join(
            filter(
                None,
                [
                    row.buttons.replace("|", " · "),
                    row.shared.replace("|", " · "),
                    row.native.replace("|", " · "),
                    row.commands,
                ],
            )
        )
        if i in {10, 11, 19, 30, 31, 32}:
            actions += (
                " · "
                + {
                    10: "Seleccionar recorte · Limpiar recorte · Nivelar horizontal · Nivelar vertical · Limpiar nivelado",
                    11: "Editar curva…",
                    19: "Muestras Lab y diferencias de color · Gamut 3D y corte Lab 2D",
                    30: "Diagnóstico de herramientas",
                    31: "Restaurar receta por defecto · Configuración global...",
                    32: "Buscar actualizaciones...",
                }[i]
            )
        if i == 13:
            actions += " · Balance de cámara"
        controls = (
            f"<details><summary>Acciones asociadas</summary>{esc(actions)}</details>"
            if actions
            else ""
        )
        groups.append(
            f'<tr><th scope="row"><a href="../../docs/MANUAL_USUARIO.es.md#L{row.manual}">{esc(row.name)}</a></th><td>{cell(state)}</td><td>{esc(note)}{controls}</td></tr>'
        )
    assert sum(states.values()) == 34
    paths = [load(target, "paths")["tests"] for target in ("Windows", "Linux")]
    cases = []
    for name in BASE:
        cells = []
        for suite in paths:
            case = suite[name]
            description = list(dict.fromkeys([*case["differences"], *case["fields"]]))
            differences = (
                "<details><summary>Ver diferencias</summary>"
                + "<br>".join(map(esc, description))
                + "</details>"
                if description
                else ""
            )
            cells.append(
                f"<td>{cell(tags[case['status']])} <small>{case['python']['exit']} / {case['rust']['exit']}</small>{differences}</td>"
            )
        cases.append(
            f'<tr><th scope="row">{esc(name)}<details><summary>Argumentos</summary><code>{esc(" ".join(paths[0][name]["args"]))}</code></details></th>{"".join(cells)}</tr>'
        )
    template = (HERE / "matrix.template").read_text("utf8")
    matches = [
        sum(info["status"] in {"matched", "matched_error"} for info in suite.values())
        for suite in paths
    ]
    template = template.replace("@win@", str(matches[0])).replace(
        "@linux@", str(matches[1])
    )
    template = template.replace(
        "@stats@",
        " · ".join(
            str(states.get(state, 0)) + " " + title
            for state, title in [
                ("Probado", "probados"),
                ("Parcial", "parciales"),
                ("Inspección", "inspeccionados"),
                ("Diferencia", "con diferencias"),
                ("Pendiente", "pendientes"),
            ]
            if states.get(state, 0)
        ),
    )
    return template.replace("@groups@", "\n".join(groups)).replace(
        "@tests@", "\n".join(cases)
    )


if __name__ == "__main__":
    (HERE / "matriz.html").write_text(render(), encoding="utf8", newline="\n")
