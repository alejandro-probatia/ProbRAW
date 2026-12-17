"""Coteja por identificador las pruebas de ProbRAW del 16 de diciembre de 2026."""

import argparse
import json
import runpy
import tomllib
from collections import Counter
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
PLATFORMS = ("windows", "linux")
TYPES = {
    "command": "Comandos",
    "flag": "Argumentos",
    "env": "Variables de entorno",
    "error": "Rutas de error",
    "export": "Símbolos de Python",
}
PATHS = {
    "ajustes": "ajustes/paneles.py",
    "camara": "camara/fotografia.py",
    "aplicar": "aplicar/acciones.py",
    "visor": "visor/abrir.py",
    "grupos": "grupos/lote.py",
}
LABELS = {
    "uncovered": "Pendiente",
    "matched": "Automático",
    "declared": "Vinculado",
    "extra": "Ensayo aislado",
}


def read(path):
    return json.loads(path.read_bytes())


def extract(path):
    data = read(path)
    assert data["schema"] == "rust-anything/evidence@1"
    assert data["sources"]["cli_cases"] == 73
    result = {r["id"]: r["state"] for r in data["entries"]}
    assert len(result) == len(data["entries"]) == 1306
    return result


def compare(sys, local):
    path = RUST / "paralelismo/results" / sys
    result = read(path / "resultado.json")
    inv = read(path / "obligaciones.json")
    cases = read(path / "casos.json")
    latest = RUST / "recuperacion/results" / sys
    direct = read(latest / "actual.json")
    recovery = read(latest / "sesion.json")["steps"]
    assert len(recovery) == 14 and not any(s["controls"] for s in recovery.values())
    assert sum(s["window"]["different"] == 0 for s in recovery.values()) == 5
    assert recovery["reinicio"]["window"]["different"] == 0
    failures = {name for name, c in direct.items() if c["python"] != c["rust"]}
    assert failures == set(read(latest / "diferencias.json")["differences"])
    assert len(direct) == 91 and len(failures) == 4
    assert len(cases) == result["passed"] == 84 and not result["fallback"]
    assert set(cases) <= direct.keys() - failures
    assert all(
        c["python"]["status"] == c["rust"]["status"]
        and c["python"]["stderr"] == c["rust"]["stderr"]
        for c in direct.values()
    )
    assert result["total"] == len(local) == 1306
    assert not inv["waived"] and not inv["attested"]
    pending = {k for k, s in local.items() if s == "uncovered"}
    assert len(pending) == inv["total"] == result["local_uncovered"]
    assert (
        Counter(
            ("error-path" if k.startswith("error:") else k.split(":")[0])
            for k in pending
        )
        == inv["uncovered"]
    )
    links = tomllib.loads((path / "obligations-bindings.toml").read_text("utf8"))[
        "bind"
    ]
    extra = set(result["new_vs_local"])
    assert extra == pending.intersection(a["obligation"] for a in links)
    assert len(extra) == len(result["new_vs_local"])
    for a in links:
        assert a["cases"] and all(c.removeprefix("cli:") in cases for c in a["cases"])
    for k in extra:
        local[k] = "extra"
    lots = read(path / "lotes/actual.json")["cases"]
    assert len(lots) == 24 and all(c["rust"] == c["control"] for c in lots.values())
    assert sum(c["python"] == c["rust"] for c in lots.values()) == (
        0 if sys == "windows" else 14
    )
    assert sum(len(c["verified"]) for c in lots.values()) == 64

    def tiffs(observation):
        return {k: v for k, v in observation["files"].items() if k.endswith(".tiff")}

    assert sum(len(tiffs(c["rust"])) for c in lots.values()) == 128
    assert all(tiffs(c["rust"]) == tiffs(c["python"]) for c in lots.values())
    layout = read(latest / "visual.json")
    assert len(layout) == 3
    for v in layout.values():
        assert len(v["windows"]) == 12 and not v["differences"]
        assert v["native"] == v["python"] and len(v["native"]) == 25
        assert not any(w["different_pixels"] for w in v["windows"].values())
    print(
        sys,
        len(pending),
        "locales pendientes,",
        len(extra),
        "vínculos adicionales,",
        len(pending - extra),
        "sin vínculo entre ambas series.",
    )
    return pending - extra


def groups():
    matrix = runpy.run_path(str(RUST / "functional/matrix.py"))["ROWS"]
    items = (HERE / "recorridos.txt").read_text("utf8").splitlines()
    assert len(matrix) == len(items) == 34
    rows = []
    for i, (cap, item) in enumerate(zip(matrix, items, strict=True), start=1):
        name, kind, seen, todo, refs = item.split("|")
        assert cap.name == name
        anchors = []
        for ref in refs.split():
            path = PATHS.get(ref, ref if "." in ref else f"{ref}/RESULTADO.md")
            assert (RUST / path).is_file(), path
            anchors.append(
                f'<a href="../{path}">{escape(Path(ref).name if "." in ref else ref)}</a>'
            )
        manual = f"../../docs/MANUAL_USUARIO.es.md#L{cap.manual}"
        rows.append(
            f'<tr data-kind="{kind}"><th><small>{i:02} · {kind}</small><a href="{manual}">{escape(name)}</a></th><td>{escape(seen)}</td><td>{escape(todo)}</td><td>{" · ".join(anchors)}</td></tr>'
        )
    return "".join(rows)


def domain(key):
    if key.startswith("env:"):
        return "Entorno"
    path = key.split(":", 1)[1].split("#")[0]
    if path.startswith("src/probraw/"):
        return "Aplicación"
    assert path.startswith(("scripts/", "packaging/"))
    return "Auxiliares"


def render():
    base = read(HERE / "base.json")
    assert len(base) == len({r[0] for r in base}) == 1306
    states = [{r[0]: r[i] for r in base} for i in (1, 2)]
    missing = [compare(s, z) for s, z in zip(PLATFORMS, states, strict=True)]
    assert missing[0] <= missing[1]
    assert [len(x) for x in missing] == [1137, 1146]
    assert all(sum(domain(k) == "Auxiliares" for k in x) == 163 for x in missing)
    totals = ""
    for code, title in TYPES.items():
        total = sum(k.startswith(code + ":") for k in states[0])
        w, l = [sum(k.startswith(code + ":") for k in x) for x in missing]
        totals += f"<tr><th>{title}</th><td>{total}</td><td>{w}</td><td>{l}</td></tr>"
    entries = []
    for key in states[0]:
        family = TYPES[key.split(":", 1)[0]]
        w, l = [LABELS[z[key]] for z in states]
        entries.append([family, domain(key), key, w, l])
    data = json.dumps(entries, ensure_ascii=False).replace("<", r"\u003c")
    return (
        (HERE / "plantilla.html")
        .read_text(encoding="utf8")
        .replace("%%GROUPS%%", groups())
        .replace("%%TOTALS%%", totals)
        .replace("%%DATA%%", data)
    )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar Python sin -O.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", nargs=2, metavar=("WINDOWS", "UBUNTU"))
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.evidence:
        win, linux = map(extract, map(Path, args.evidence))
        assert win.keys() == linux.keys()
        assert read(HERE / "base.json") == [
            [key, win[key], linux[key]] for key in sorted(win)
        ]
    result = render()
    target = HERE / "cobertura.html"
    if args.check:
        assert target.read_text(encoding="utf8") == result
    else:
        target.write_text(result, encoding="utf8", newline="\n")
    print(
        "34 grupos del manual y 1.306 identificadores cotejados. Equivalencia pendiente."
    )
