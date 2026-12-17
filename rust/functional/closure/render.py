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
        "El cambio de intensidad y nitidez modifica el visor y el TIFF. Se recuperaron brillo y nitidez de la mochila. Falta la equivalencia de todas las combinaciones de filtros y curvas.",
    ),
    13: (
        "Parcial",
        "El NEF de prueba, el balance fijo, el balance de cámara y AHD se han cotejado con Python. Quedan otras cámaras y opciones de revelado.",
    ),
    14: (
        "Parcial",
        "Se midieron los parches con cuatro esquinas. El recorrido de calibración utilizó una carta DNG sintética que ocupa la imagen. La detección automática aún depende de Python.",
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
        "La cola produjo dos TIFF finales, dos lineales, dos firmas verificadas y un manifiesto. Un tercero corrupto quedó en error. En consola se comprobaron lotes NEF, genérico y con dos trabajadores. Falta JPEG de 12 bits.",
    ),
    24: (
        "Probado",
        "Se mantuvieron los originales, el destino ocupado y el TIFF versionado. Se comprueba el SHA-256 del original al abrir y al entregar.",
    ),
    26: (
        "Parcial",
        "Se verificaron las dos firmas de la cola con sus derivados y las pruebas de manipulación de Proof. Las firmas de las ejecuciones independientes difieren al cambiar el instante de generación.",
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
        if i == 13:
            actions += " · Balance de cámara"
        controls = (
            f"<details><summary>Acciones asociadas</summary>{esc(actions)}</details>"
            if actions
            else ""
        )
        groups.append(
            f'<tr><th scope="row"><a href="../../../docs/MANUAL_USUARIO.es.md#L{row.manual}">{esc(row.name)}</a></th><td>{cell(state)}</td><td>{esc(note)}{controls}</td></tr>'
        )
    if states != {
        "Probado": 6,
        "Parcial": 15,
        "Inspección": 3,
        "Diferencia": 3,
        "Pendiente": 7,
    }:
        raise ValueError("Revisar los recuentos de la matriz y el informe")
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
    return template.replace("@groups@", "\n".join(groups)).replace(
        "@tests@", "\n".join(cases)
    )


if __name__ == "__main__":
    (HERE / "matriz.html").write_text(render(), encoding="utf8", newline="\n")
