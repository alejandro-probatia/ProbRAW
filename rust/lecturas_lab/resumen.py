"""Build the self-contained review page from the two sets of readings."""

import json
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent


def render():
    runs = []
    for name in ("beta", "antes", "lecturas"):
        win, linux = [
            json.loads(
                (HERE / "results" / system / "lab" / (name + ".json")).read_bytes()
            )["states"]
            for system in ("windows", "linux")
        ]
        assert win == linux
        runs.append(win)
    beta, previous, now = runs
    oracle = json.loads((HERE / "results/windows/lab/calculo.json").read_bytes())[
        "runs"
    ]["lecturas"]["states"]
    parts = [
        """<!doctype html><html lang="es"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ProbRAW · Revisión de Muestras Lab</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f5f5ef;color:#172f36;font:16px/1.56 system-ui,sans-serif}
main{margin:auto;max-width:980px;padding:38px clamp(16px,4vw,55px) 70px}
header{border-top:5px solid #03695f;padding:24px 0 6px}
header strong{font-size:.86rem;letter-spacing:.07em;color:#01685e}
h1{font-size:clamp(2rem,5vw,3.2rem);line-height:1.1;margin:.35em 0}
h2{font-size:1.4rem;margin:36px 0 5px}p{max-width:78ch;margin:.5em 0 1em}
small{color:#486068}details{background:white;border:1px solid #c9d6d4;border-radius:8px;margin:10px 0;padding:0 18px 2px}
summary{padding:14px 0;cursor:pointer;font-weight:650}summary:focus-visible,a:focus-visible{outline:3px solid #1780bd}
div{overflow:auto;margin-bottom:15px}table{width:100%;font-variant-numeric:tabular-nums;border-collapse:collapse}
tr{border-bottom:1px solid #d3dedc}th{text-align:left;font-size:.85em;color:#34565b}
td,th{padding:8px;white-space:nowrap}td:not(:first-child){font-family:ui-monospace,monospace;font-size:.92em}
.ok{background:#e2f4ed;color:#084f43}.diff{background:#fff0dd;color:#893d09}
a{color:#006159;text-underline-offset:3px}b{font-weight:650}
@media print{body{background:white}details{break-inside:avoid}main{padding:0}}
</style>
<main><header><strong>PROBRAW · CONTROL DE COLOR</strong>
<h1>¿Qué cambia al elegir otra referencia?</h1>
<p>Se midieron los mismos puntos de una imagen TIFF de 16 bits en Windows y Ubuntu. Los dos sistemas dieron los mismos resultados en los 22 estados de cada versión.</p>
<small>16 de diciembre de 2026 · Se conserva la beta para el cotejo · Revisión pendiente</small></header>
<h2>La toma del píxel (50, 30)</h2>
<p>Los píxeles conservan su color. Al cambiar el conjunto de referencia, la distancia entre esa toma y la media del conjunto debe actualizarse. Despliega cada paso para contrastar los valores.</p>"""
    ]
    for step, title in (
        ("initial", "1 · Conjunto inicial"),
        ("reference", "2 · Cambio de referencia"),
        ("regroup", "3 · Reasignación de otra toma"),
        ("empty", "4 · Referencia sin mediciones"),
    ):
        wanted = oracle[step]["expected"][0]
        parts.append(
            f"<details{' open' if step == 'reference' else ''}><summary>{title}</summary><p>Referencia elegida · <b>{escape(now[step]['reference'])}</b></p><div><table><tr><th>Lectura</th><th>ΔE76</th><th>ΔE00</th><th>ΔC*</th></tr>"
        )
        for label, row in (
            ("Beta de Python", beta[step]["table"][0][-3:]),
            ("Rust anterior", previous[step]["table"][0][-3:]),
            ("Rust actual", now[step]["table"][0][-3:]),
            ("Cálculo independiente", wanted),
        ):
            kind = "ok" if row == wanted else "diff"
            parts.append(
                f"<tr><td>{label}</td>"
                + "".join(f'<td class="{kind}">{escape(value)}</td>' for value in row)
                + "</tr>"
            )
        parts.append("</table></div></details>")
    parts.append("""<p><small>El verde señala coincidencias con el cálculo independiente y el naranja señala discrepancias. La marca «--» indica que falta una referencia para el cálculo. Las cifras conservan el separador decimal de la aplicación.</small></p>
<h2>¿Qué queda al borrar una selección?</h2>
<p>Cada número representa la coordenada horizontal de una toma. El primer ensayo comienza con seis tomas y el segundo con cuatro. La beta y la versión anterior de Rust coinciden en ambos.</p>""")
    for title, stages in (
        (
            "Pulsar dos veces tras seleccionar una fila",
            (
                ("append", "Se elige 120"),
                ("delete", "Eliminar"),
                ("repeat", "Volver a pulsar"),
                ("undo", "Deshacer una vez"),
            ),
        ),
        (
            "Borrar dos filas separadas",
            (
                ("apart", "Se eligen 50 y 190"),
                ("removeApart", "Eliminar"),
                ("restoreApart", "Deshacer una vez"),
            ),
        ),
    ):
        parts.append(
            f"<details open><summary>{title}</summary><div><table><tr><th>Acción</th><th>Beta y Rust anterior</th><th>Rust actual</th></tr>"
        )
        for step, action in stages:

            def coords(data, step=step):
                return " · ".join(
                    str(int(row[4].split(",")[0])) for row in data[step]["table"]
                )

            assert coords(beta) == coords(previous)
            parts.append(
                f'<tr><td>{action}</td><td>{coords(beta)}</td><td class="ok">{coords(now)}</td></tr>'
            )
        parts.append("</table></div></details>")
    parts.append("""<h2>Alcance de la prueba</h2>
<p>Por sistema se comprobaron 258 diferencias de color, 86 fichas y 49 resúmenes de conjuntos en Rust. El cálculo usa las lecturas Lab y LittleCMS. La prueba no establece la precisión de una cámara o un monitor físicos.</p>
<p>Mientras se recalculan las muestras, la aplicación conserva las lecturas y muestra «Color Lab: calculando...». Hay que repetir la edición al finalizar.</p>
<p><a href="../target/lecturas-99iobxqb/ProbRAW-comparacion.html">Ver las capturas de la aplicación</a> · <a href="RESULTADO.md">Consultar las pruebas</a></p>
</main></html>
""")
    return "\n".join(parts)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Sin -O")
    with (HERE / "lecturas.html").open("x", encoding="utf-8", newline="\n") as file:
        file.write(render())
