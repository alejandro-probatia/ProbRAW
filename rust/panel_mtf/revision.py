"""Verify independent measurement, usability and source preservation constraints."""

import hashlib
import json
from datetime import datetime
from pathlib import Path

from vista_png.revision import inspect as verify_preview

RUST = Path(__file__).resolve().parents[1]
LABELS = [
    "Seleccionar borde",
    "Actualizar",
    "Nitidez automática",
    "Ampliar",
    "Copiar datos",
    "Exportar CSV",
    "Limpiar",
]
SAMPLES = {
    "esf": 437,
    "lsf": 437,
    "mtf": 55,
    "mtf_extended": 110,
    "chromatic_aberration": 437,
    "chromatic_aberration_pixels": 100,
}
SENTINEL = hashlib.sha256(b"existing file\x00").hexdigest()
EXPORT = {
    "title": "Exportar MTF CSV",
    "proposed": "$ROOT/Ensayo/00_configuraciones/work/Borde_mtf.csv",
    "filter": "CSV (*.csv)",
}


def read(path):
    return json.loads(path.read_bytes())


def check_buttons(state, width):
    buttons = state["buttons"]
    assert [b["text"] for b in buttons] == LABELS
    left, _, size, height = state["graph"]
    assert size == width and height == 320
    previous = None
    for b in buttons:
        assert b["visible"] and b["enabled"] and b["full"]
        x, y, w, h = b["rect"]
        assert w >= b["hint"] >= b["ink"] > 0 and h > 0
        assert left <= x and x + w <= left + width
        if previous:
            px, py, pw, ph = previous
            assert y >= py + ph or (py == y and x >= px + pw)
        previous = b["rect"]


def check_csv(p, q, win):
    assert q["samples"] == p["samples"] == SAMPLES
    assert q["curves"] == p["curves"]
    assert q["records"] == p["records"] == 1 + 36 + sum(SAMPLES.values()) == 1613
    assert q["empty"] == q["double_cr"] == 0
    assert p["empty"] == p["double_cr"] == (1613 if win else 0)
    assert q["source"] == p["source"] and q["fields"] == p["fields"]
    assert q["except_time_and_eol"] == p["except_time_and_eol"]
    assert (q["except_time"] == p["except_time"]) == (not win)
    for result in (p, q):
        assert datetime.fromisoformat(result["measured_at"]).tzinfo


def measurement(item, win):
    current = item["current"]
    p = current["python"]["states"]
    q = current["rust"]["states"]
    old = item["previous"]["rust"]["states"]
    assert (
        q["elegir"]["buttons"][0]["checked"] and not q["medir"]["buttons"][0]["checked"]
    )
    assert len(q["medir"]["metrics"]) == 20
    assert q["ampliar"]["dialogs"] == {
        "tabs": ["ESF", "LSF", "MTF", "CA lateral"],
        "title": "Análisis MTF",
    }
    assert (
        q["sincsv"]["messages"]
        == q["final"]["messages"]
        == [["Info", "No hay medición MTF para exportar."]]
    )
    assert q["sincopia"]["messages"] == [["Info", "No hay medición MTF para copiar."]]
    assert all(p[label]["messages"] == q[label]["messages"] for label in q)
    assert {label for label in q if p[label]["status"] != q[label]["status"]} == (
        {"optimizar", "borrar", "final"} if win else {"optimizar"}
    )
    for key in ("copiar", "optima", "editar"):
        a, b = p[key]["clipboard"], q[key]["clipboard"]
        assert a["filename"] == b["filename"] == "Borde.tiff"
        assert a["source"] == b["source"] and a["except_time"] == b["except_time"]
        assert a["fields"] == b["fields"] and len(b["fields"]) == 34
        assert (
            a["curves"] == b["curves"]
            and {k: v["count"] for k, v in b["curves"].items()} == SAMPLES
        )
        assert b["fields"]["pixel_pitch_um"] == 4.0
        assert b["fields"]["image_dimensions_px"] == [480, 320]
        assert b["fields"]["roi"] == [190, 110, 99, 99]
        assert datetime.fromisoformat(b["measured_at"]).tzinfo
    values = [
        q[k]["clipboard"]["fields"]["mtf50"] for k in ("copiar", "optima", "editar")
    ]
    assert 0 < values[0] < values[2] < values[1] < 0.5
    for key, out, filename in (
        ("copiar", "exportar", "ensayo.csv"),
        ("editar", "datos", "edición ñ.csv"),
    ):
        written = q[out]["written"]
        check_csv(p[out]["written"], written, win)
        assert old[out]["written"]["double_cr"] == (1613 if win else 0)
        assert q[out]["dialogs"] == EXPORT
        assert written["fields"] == q[key]["clipboard"]["fields"]
        assert written["curves"] == q[key]["clipboard"]["curves"]
        assert written["source"] == q[key]["clipboard"]["source"]
        assert current["rust"]["outputs"][filename] == written["bytes"]
    return q["copiar"]["clipboard"]


def coordinates(current, control):
    p = current["python"]["states"]["medir"]
    assert p["display"] == p["full"] == [720, 480]
    assert p["roi"] == [241, 148, 77, 77] and p["analysis"]["shape"] == [77, 77, 3]
    assert p["analysis"]["low"] == p["analysis"]["high"]
    assert "poco contraste" in p["hint"]
    large = current["rust"]["states"]["copiar"]["clipboard"]
    fields = large["fields"]
    assert fields["roi"] == fields["display_roi"] == [310, 190, 99, 99]
    assert (
        fields["display_dimensions_px"] == fields["image_dimensions_px"] == [720, 480]
    )
    assert fields.keys() == control["fields"].keys()
    assert {k for k in fields if fields[k] != control["fields"][k]} == {
        "roi",
        "display_roi",
        "display_dimensions_px",
        "image_dimensions_px",
    }
    assert large["curves"] == control["curves"]


def destination(item, win):
    current = item["current"]
    p = current["python"]["states"]
    q = current["rust"]["states"]
    assert (
        current["python"]["changed"]
        == item["previous"]["rust"]["changed"]
        == ["Borde.tiff"]
    )
    assert "written" not in q["cancelar"] and not q["cancelar"]["messages"]
    assert q["rechazar"]["written"] == {"bytes": SENTINEL}
    assert (
        q["aceptar"]["messages"]
        == q["rechazar"]["messages"]
        == [[EXPORT["title"], "existe.csv already exists.\nDo you want to replace it?"]]
    )
    check_csv(p["aceptar"]["written"], q["aceptar"]["written"], win)
    assert current["rust"]["outputs"] == {
        "existe.csv": q["aceptar"]["written"]["bytes"]
    }
    assert q["original"]["messages"] == [
        ["Error", "El CSV no puede sustituir una imagen original. Elija otro destino."]
    ]
    assert q["original"]["written"] == {
        "bytes": current["rust"]["originals"]["Borde.tiff"]
    }


def selection(item):
    current = item["current"]
    q = current["rust"]["states"]
    stale = item["previous"]["rust"]["states"]["inmediata"]
    assert (
        stale["source"] == "Otra.tiff" and stale["written"]["filename"] == "Borde.tiff"
    )
    assert q["inmediata"]["source"] == q["luego"]["source"] == "Otra.tiff"
    assert not q["inmediata"].get("written") and not q["inmediata"]["dialogs"]
    assert q["inmediata"]["messages"] == [
        ["Info", "No hay medición MTF para exportar."]
    ]
    assert q["luego"]["messages"] == [["Info", "No hay medición MTF para copiar."]]
    assert current["rust"]["outputs"] == {"existe.csv": SENTINEL}
    assert q["luego"]["clipboard"] == q["antes"]["clipboard"]
    assert q["recuperar"]["source"] == "Borde.tiff"
    assert (
        q["recuperar"]["clipboard"]["except_time"]
        == q["antes"]["clipboard"]["except_time"]
    )


def preview(folder, run, win, before):
    actions = {}
    matches = 0
    for key in ("dialogo", "destino", "edicion", "rapida"):
        name = key + ".json"
        old = read(before / name)["current"]
        now = read(folder / "previa" / name)["current"]
        assert all(now[k] == run[k] for k in ("cli", "desktop"))
        result, exact, _ = verify_preview(now, win)
        assert now["rust"]["outputs"] == old["rust"]["outputs"]
        if key == "edicion":
            a = now["python"]["states"]
            b = now["rust"]["states"]
            assert (
                a["seleccion"]["selected"]
                == a["girar"]["selected"]
                != a["completa"]["selected"]
            )
            assert (
                b["seleccion"]["selected"]
                == b["completa"]["selected"]
                == a["completa"]["selected"]
            )
            earlier = old["python"]["states"]
            assert (
                earlier["seleccion"]["selected"] == earlier["completa"]["selected"]
            ) == win
        actions.update(result)
        matches += exact
    assert len(actions) == 24 and matches == (13 if win else 14)
    print(
        f"{folder.name} · 24 acciones PNG. Se mantienen los 17 archivos de Rust. Coinciden con la beta {matches}/17."
    )


def verify(folder, run, win):
    previous = RUST / "vista_png/results" / folder.name
    earlier = next(iter(read(previous / "packages.json").values()))["run"]
    tests = {}
    clicks = []
    probes = set()
    for name, length in (
        ("panel", 9),
        ("medida", 26),
        ("cambio", 9),
        ("mapeo", 5),
        ("destino", 8),
    ):
        item = tests[name] = read(folder / (name + ".json"))
        now = item["current"]
        old = item["previous"]
        assert now["plan"] == old["plan"]
        for binary in ("cli", "desktop"):
            assert now[binary] == run[binary] and old[binary] == earlier[binary]
        probes.add(now["probe"])
        assert len(now["plan"]) == len(now["windows"]) == length
        assert not now["rust"]["changed"]
        assert (
            now["rust"]["originals"]
            == now["python"]["originals"]
            == old["rust"]["originals"]
        )
        for step in now["plan"]:
            label = step["label"]
            shot = now["windows"][label]
            assert shot["different"] > 0 and shot["sizes"][0] == shot["sizes"][1]
            p, q = (now[side]["states"][label] for side in ("python", "rust"))
            assert p["root"] == q["root"] == "$ROOT/Ensayo"
            assert p["selected"] == q["selected"] == "$ROOT/Ensayo/01_ORG"
            assert p["source"] == q["source"]
            assert p["dialogs"] == q["dialogs"]
            assert p["hits"] == q["hits"] == int("button" in step)
            if "button" in step:
                clicks.append(step["button"])
            if name == "medida":
                assert p["graph"] == q["graph"]
            if (name, label) not in {
                ("panel", "inicio"),
                ("mapeo", "medir"),
                ("mapeo", "copiar"),
            }:
                assert p["metrics"] == q["metrics"]
            check_buttons(q, step.get("width", 370))
    assert len(probes) == 1 and run["desktop"] not in probes
    assert len(clicks) == 28 and set(clicks) == set(range(7))
    panel = tests["panel"]
    assert sum(not s["different"] for s in panel["previous"]["windows"].values()) == 8
    for s in (panel["previous"]["rust"], panel["current"]["python"]):
        assert all(b["rect"][2] < b["hint"] for b in s["states"]["archivo"]["buttons"])
    states = panel["current"]["rust"]["states"]
    for label, lines in (
        ("ancho280", 3 if win else 4),
        ("ancho370", 2 if win else 3),
        ("ancho930", 1),
    ):
        assert len({b["rect"][1] for b in states[label]["buttons"]}) == lines
    control = measurement(tests["medida"], win)
    coordinates(tests["mapeo"]["current"], control)
    selection(tests["cambio"])
    destination(tests["destino"], win)
    print(
        f"{folder.name} · 57 estados, 28 pulsaciones, 6 curvas, 1576 muestras, 1613 registros CSV. Originales intactos en Rust."
    )
    preview(folder, run, win, previous)
