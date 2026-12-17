"""Generate a standalone, filterable action matrix from the reviewed inventory."""
from collections import Counter
from html import escape
import json

from audit import BASE, HERE, ROWS, TARGETS, check_commands, examine


LABELS = {
    "blocked":"Requiere Python", "different":"Diferencia",
    "matched_error":"Mismo error", "matched":"Coincide",
}
ORDER = ["Bloqueo", "Parcial", "Pendiente", "Diferencia", "Inspección", "Probado"]


def render():
    commands = check_commands()
    runs = {}
    for name in TARGETS:
        directory = HERE/"results"/name
        examine(directory, name, commands)
        runs[name] = json.loads((directory/"paths.json").read_bytes())["tests"]
    counts = Counter(row.status for row in ROWS)
    parts = ["""<!doctype html>
<html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>ProbRAW · Comprobación funcional</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f3f5f6;color:#163140;font:16px/1.52 system-ui,sans-serif}
main,header>div{max-width:1140px;margin:auto;padding:30px 26px}
header{background:#102f41;color:white;border-bottom:5px solid #1a9389}
nav,p{margin:.75rem 0}header p{color:#d1e1e9;max-width:78ch}header small{font-weight:700;letter-spacing:.16em;color:#8ee8d5}
h1,h2,h3{margin:0;line-height:1.2}h1{font-size:clamp(1.65rem,4vw,2.65rem);margin:.5rem 0}h2{margin-top:1.4em}
header a{color:#baf4e8}a{color:#00586a;text-underline-offset:.2em}a:hover{text-decoration-thickness:2px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(235px,100%),1fr));gap:14px}
.grid>div,article,.table{background:white;border-radius:9px;padding:20px;border:1px solid #d6dfe4}
.grid>div{border-top:4px solid #b33f32}.grid b{font-size:1.13rem}.grid p{margin:.4rem 0 0}
article{margin:10px 0;display:grid;grid-template-columns:minmax(208px,29%) 1fr;gap:22px}
article p{margin:0 0 .5rem}article h3{font-size:1.05rem;margin:.45rem 0}
span{display:inline-block;color:#38556d;background:#e8eef3;font-weight:650;font-size:.86rem;border-radius:5px;padding:2px 8px}
.s0,.blocked{background:#fce5df;color:#952a1a}.s1,.s3,.different{background:#fff0ca;color:#764300}
.s5,.matched,.matched_error{background:#d6f4e9;color:#125649}
code{font: .89rem/1.45 ui-monospace,monospace;background:#eff3f6;padding:2px 4px;overflow-wrap:anywhere}
summary{cursor:pointer;color:#065869;font-weight:600;font-size:.93rem}
details p{margin:.5rem 0;color:#364e5d;font-size:.92rem}
input{position:absolute;opacity:0}label{display:inline-block;margin:3px 4px 5px 0;padding:6px 13px;border-radius:24px;background:white;border:1px solid #aec2cd;cursor:pointer;font-size:.92rem}
input:checked+label{background:#12495a;border-color:#12495a;color:white}
input:focus-visible+label,summary:focus-visible{outline:3px solid #c37612}
.table{overflow:auto;padding:12px}table{width:100%;border-collapse:collapse;text-align:left}
td,th{padding:9px;border-bottom:1px solid #dee6ea}small{font-size:.83rem}
@media(max-width:680px){article{display:block}article p{margin-top:.6rem}main,header>div{padding:18px 14px}}
@media print{header{background:white;color:black}header p,header a,header small{color:#163140}input,label{display:none}
article{display:grid!important}article,tr,.grid>div{break-inside:avoid}.table{overflow:visible}body{font-size:11pt}}
"""]
    for i in range(len(ORDER)):
        parts.append(f"#f{i}:checked ~ section article:not(.r{i}){{display:none}}")
    parts.append("""</style></head><body>
<header><div><small>PROBRAW 0.4.4 &nbsp; / &nbsp; 14 DIC 2026</small>
<h1>Comprobación funcional de la versión Rust</h1>
<p>La migración sigue en verificación. Mantener Python como referencia y para los flujos de trabajo que requieren exportación completa.</p>
<nav><a href="#matriz">Acciones</a> &nbsp; · &nbsp; <a href="#casos">Pruebas de consola</a> &nbsp; · &nbsp; <a href="#datos">Evidencias</a> &nbsp; · &nbsp; <a href="INFORME.md">Informe técnico</a></nav></div></header>
<main><div class="grid">
<div><b>Ajustes por foto</b><p>La mochila indica +0,85 EV. Rust mantiene −1,25 EV de la foto anterior. El siguiente NEF sin mochila hereda +0,65 EV.</p></div>
<div><b>Color de los TIFF</b><p>Para cada original, elegir sRGB o ProPhoto RGB produce el mismo archivo de 16 bits, sin ICC. Ocurre con un TIFF y con un NEF.</p></div>
<div><b>Entrega del lote</b><p>Se pudo añadir una imagen. El botón para procesar la cola está inactivo. Generar un ICC desde la interfaz también está pendiente.</p></div>
</div>
<h2 id="matriz">Matriz de acciones</h2>
<p>Contraste entre el manual, los menús de Python y Rust y los botones de Rust. Cada grupo puede incluir varias acciones. La valoración se limita al alcance descrito. Un comando relacionado puede cubrir solo una parte.</p>""")
    parts.append(f'<input id="all" name="filter" type="radio" checked><label for="all">Todos · {len(ROWS)}</label>')
    for i, state in enumerate(ORDER):
        parts.append(f'<input id="f{i}" name="filter" type="radio"><label for="f{i}">{state} · {counts[state]}</label>')
    parts.append('<section aria-label="Acciones por función">')
    for row in sorted(ROWS, key=lambda r: ORDER.index(r.status)):
        i = ORDER.index(row.status)
        parts.append(f'<article class="r{i}"><div><span class="s{i}">{row.status}</span>'
                     f'<h3>{escape(row.name)}</h3><small><a href="../../docs/MANUAL_USUARIO.es.md#L{row.manual}">'
                     f'Manual · línea {row.manual}</a></small></div><div><p>{escape(row.evidence)}</p>')
        if row.commands:
            parts.append("<p>"+" ".join(f"<code>{c}</code>" for c in row.commands.split())+"</p>")
        items = [(label, value) for label, value in (
            ("Menú en ambas interfaces",row.shared), ("Solo en el menú Python",row.original),
            ("Solo en el menú Rust",row.native), ("Botones Rust",row.buttons)) if value]
        if items:
            parts.append("<details><summary>Ver acciones registradas</summary>")
            for label,value in items:
                parts.append(f'<p><b>{label}</b><br>'+escape(value.replace("|"," · ").replace("*"," ×"))+"</p>")
            parts.append("</details>")
        parts.append("</div></article>")
    parts.append("""</section><h2 id="casos">Consola sin delegación</h2>
<p>Los 28 escenarios se ejecutaron en cada entorno. Los números corresponden a los códigos de salida de Python y Rust, en ese orden. El código 125 exige recurrir a la referencia. Un error idéntico cuenta como coincidencia del diagnóstico.</p>
<div class="table"><table><thead><tr><th>Escenario</th><th>Windows</th><th>Linux bajo WSL2</th></tr></thead><tbody>""")
    for case in BASE:
        parts.append(f'<tr><th scope="row">{case}</th>')
        for os in TARGETS:
            item = runs[os][case]
            status = item["status"]
            parts.append(f'<td><span class="{status}">{LABELS[status]}</span> '
                         f'<small>{item["python"]["exit"]} / {item["rust"]["exit"]}</small></td>')
        parts.append('</tr>')
    parts.append("""</tbody></table></div><h2 id="datos">Evidencias</h2>
<p>Ensayos locales sin pantalla en Windows y Ubuntu 22.04 bajo WSL2. Un único NEF real, reutilizado para probar el cambio de fotografía. Sin validación de macOS, de un monitor físico ni de la calibración con una carta real.</p>""")
    for target in TARGETS:
        parts.append(f"<h3>{target}</h3><p>"+" · ".join(
            f'<a href="results/{target}/{p.stem}.json">{p.stem}</a>'
            for p in sorted((HERE/"results"/target).glob("*.json")))+"</p>")
    parts.append('<p><a href="SHA256SUMS">Huellas de verificación</a> · <a href="INFORME.md">Alcance y criterios de aceptación</a></p></main></body></html>')
    (HERE/"matriz.html").write_text("\n".join(parts)+"\n", encoding="utf8", newline="\n")


if __name__ == "__main__":
    render()
