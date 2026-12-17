"""Añadir la contraprueba de Proof sin modificar la evidencia de la compilación."""

from pathlib import Path

HERE = Path(__file__).resolve().parent


def render():
    page = (HERE.parent / "cache_visible/cobertura.html").read_text("utf8")

    def change(original, updated):
        nonlocal page
        assert page.count(original) == 1
        page = page.replace(original, updated)

    change("Siete tienen recorridos repetidos", "Ocho tienen recorridos repetidos")
    change(
        'data-new="0">\n        <div><small>27 · Diferencia · Historial',
        'data-new="1">\n        <div><small>27 · Diferencia · Ensayo actual',
    )
    change(
        "Se verifican firmas y errores, incluidos formatos inválidos. Persisten diferencias de fechas y firmas derivadas.",
        "Se verificaron los mismos 50 conjuntos válidos y 150 alterados con la beta y el programa portátil. "
        "Coincidieron los informes de verificación, los errores y los códigos de salida. "
        "Al generar documentos nuevos, sus fechas y firmas difieren.",
    )
    change(
        '<a href="RESULTADO.md">Informe técnico</a>',
        '<a href="../cache_visible/RESULTADO.md">Informe técnico</a> · '
        '<a href="RESULTADO.md">Verificación de firmas</a>',
    )
    change(
        "<h2>Preparar la caché de una carpeta</h2>",
        """<h2>Qué ocurre al verificar una firma</h2>
<p>El programa portátil y Python coinciden en los 200 casos. Cuando el archivo no corresponde a la firma, el diagnóstico distingue si cambió el TIFF, el RAW o la propia firma. Se compararon ambas salidas completas antes de guardar sus huellas.</p>
<details id="proof"><summary>Ver los cuatro casos y los códigos de salida</summary>
<ul><li>50 conjuntos válidos · código 0.</li><li>50 copias de TIFF con un bit distinto · código 2.</li>
<li>50 comprobaciones con otro DNG · código 2.</li><li>50 documentos con un carácter de firma alterado · código 2.</li></ul>
<p>Estos ensayos comprueban la verificación de un mismo documento. La generación de documentos nuevos sigue produciendo firmas y fechas distintas.</p></details>
<p>La compilación limpia pasó los 40 casos de consola y la prueba DNG. Los ejecutables recompilados tienen otras huellas. El NEF externo se probó en la compilación de trabajo.</p>
<h2>Preparar la caché de una carpeta</h2>""",
    )
    return page


if __name__ == "__main__":
    (HERE / "analisis.html").write_text(render(), encoding="utf8", newline="\n")
