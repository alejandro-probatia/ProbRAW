"""Publish current scope while keeping the earlier Rust Anything inventory immutable."""

import argparse
import runpy
import sys
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
sys.path.insert(0, str(RUST))
from estado import generar as history


def current_groups():
    matrix = runpy.run_path(str(RUST / "functional/matrix.py"))["ROWS"]
    items = (HERE / "recorridos.txt").read_text("utf8").splitlines()
    assert len(items) == len(matrix) == 34
    for i, (item, cap) in enumerate(zip(items, matrix, strict=True), 1):
        name, kind, seen, todo, refs = item.split("|")
        assert name == cap.name and kind in (
            "Diferencia",
            "Ampliar",
            "Entorno",
            "Documentación",
        )
        links = []
        for ref in refs.split():
            path = history.PATHS.get(ref, ref if "." in ref else f"{ref}/RESULTADO.md")
            assert (RUST / path).is_file()
            label = Path(ref).name if "." in ref else ref.replace("_", " ")
            links.append(f'<a href="../{path}">{escape(label)}</a>')
        manual = f"../../docs/MANUAL_USUARIO.es.md#L{cap.manual}"
        yield f'<tr data-kind="{kind}"><th><small>{i:02} · {kind}</small><a href="{manual}">{escape(name)}</a></th><td>{escape(seen)}</td><td>{escape(todo)}</td><td>{" · ".join(links)}</td></tr>'


def render():
    # Keep the old test universe, filters and denominators. A GUI test does
    # not establish a binding to every Python function it might have called.
    html = history.render()
    for system in history.PLATFORMS:
        folder = HERE / "results" / system
        visual = history.read(folder / "visual.json")
        frames = [f for v in visual.values() for f in v["windows"].values()]
        assert len(frames) == 48 and sum(not f["different_pixels"] for f in frames) == 8
        assert (
            "Native matches: 40/40 (20 successful, 20 expected errors)"
            in history.read(folder / "autonomia.json")
        )
        hits = 0
        for level in ("100", "125", "150", "175", "200"):
            states = history.read(
                folder / "pixel" / "actual" / level / "resultado.json"
            )["states"]
            assert states["real"]["result"]["physical"] == 1
            for frame in states.values():
                for point in frame.get("clicks", []):
                    assert (
                        point["mapped"] == point["sample"]
                        and point["display"] == point["source"]
                    )
                    hits += 1
        assert hits == 400
        outputs = [
            record
            for p in (folder / "casos").glob("nuevo*/resultado.json")
            for record in history.read(p)["outputs"].values()
        ]
        assert len(outputs) == 50 and all(rec["exit"] == 0 for rec in outputs)
    start = html.index("<header>")
    end = html.index('<h2 id="manual">', start)
    content = """<header><div>
<small>ProbRAW 0.4.4 · 17 dic 2026 · Migración a Rust</small>
<h1>Qué falta por comprobar</h1>
<p>Esta fase cubre Windows x64 y Ubuntu 22.04 en WSL2. La validación de macOS queda para otra fase y se excluye del recuento.</p>
<nav><a href="comparar.html">Comparar los recortes ↗</a><a href="#manual">34 grupos de uso</a><a href="#tecnico">Inventario técnico</a><a href="#filtro">Buscar una entrada</a><a href="RESULTADO.md">Informe actual ↗</a><a href="../target/recorte-fd228owr/ProbRAW-comparacion.html">Comparar las ventanas ↗</a></nav>
</div></header>
<main>
<section class="cards">
<article><small>Consola · por sistema</small><strong>40 de 40</strong>Casos de control reproducidos. Se probaron 20 éxitos y 20 errores esperados.</article>
<article><small>Interfaz · dos sistemas</small><strong>16 de 96</strong>Ventanas completas idénticas a la beta. Coinciden los píxeles de la zona medida del visor en las 96.</article>
<article><small>Geometría · por tamaño</small><strong>22 de 25</strong>Controles en la misma posición que la beta. Difieren tres del formulario RAW.</article>
<article><small>Recorte · por sistema</small><strong>50 de 50</strong>TIFF verificados con el RAW y su prueba firmada. La serie incluye ocho reaperturas de sesión.</article>
</section>
<p><b>Cómo interpretar el resultado.</b> Las cifras de arriba corresponden a esta revisión. La tabla también conserva ensayos anteriores, con su evidencia. La <a href="../estado/cobertura.html">serie del 16 de diciembre</a> usó otros controles y escenas. Los resultados de ambas series se leen por separado.</p>
<p class="note"><b>La equivalencia estricta sigue abierta.</b> Cada grupo puede necesitar varios ensayos. La beta giraba el TIFF al revés y añadía una fila negra. Con el escritorio ampliado, el zoom 1:1 de la beta agrandaba la imagen. La beta también daba por buenos los lotes fallidos e ignoraba la compresión de la cola. Quedan por revisar esas correcciones, las firmas, las lecturas de color, los ajustes RAW, la selección de fotos y el diseño.</p>
"""
    html = html[:start] + content + html[end:]
    start = html.index("<tbody>", html.index('id="groups"')) + len("<tbody>")
    end = html.index("</tbody>", start)
    html = html[:start] + "".join(current_groups()) + html[end:]
    assert html.count("macOS") == 1 and html.count('data-kind="') == 34
    return html


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    target = HERE / "cobertura.html"
    if parser.parse_args().check:
        assert target.read_text(encoding="utf8") == render()
    else:
        target.write_text(render(), encoding="utf8", newline="\n")
