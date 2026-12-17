"""Check independent invariants and count literal matches to the beta separately."""

import hashlib
import json
from pathlib import Path

RUST = Path(__file__).resolve().parents[1]
ORIGINAL = "01_ORG/01_Muestra.png"
SENTINEL = hashlib.sha256(b"existing user's file\x00\x01").hexdigest()
DIALOG = {
    "proposed": "$ROOT/Ensayo/02_DRV/preview.png",
    "title": "Guardar vista previa PNG",
    "filter": "PNG (*.png)",
}
SAVED = {
    "menu",
    "atajo",
    "extension",
    "mayusculas",
    "sustituir",
    "previa",
    "ajustar",
    "real",
    "ampliada",
    "girar",
    "seleccion",
    "completa",
    "reabrir",
    "aceptar",
    "reducida",
    "detalle",
    "elegida",
}
PROMPTS = {
    "vacia": [["Info", "No hay vista previa para guardar."]],
    "original": [
        [
            "Error",
            "La vista previa no puede sustituir una imagen original. Elija otro destino.",
        ]
    ],
}
for key in ("rechazar", "aceptar", "cambio"):
    name = "protegido.png" if key == "cambio" else "existe.png"
    PROMPTS[key] = [
        [DIALOG["title"], name + " already exists.\nDo you want to replace it?"]
    ]


def read(file):
    return json.loads(file.read_bytes())


def file_at(state, step):
    return state["actual" if step["path"] != step["png"] else "selected"]


def inspect(current, win):
    ref, native = current["python"], current["rust"]
    assert native["originals"] == ref["originals"]
    assert not native["changed"]
    assert ref["changed"] == ([ORIGINAL] if "original" in native["states"] else [])
    files = {
        "01_Muestra.tiff": hashlib.sha256(b"preserve").hexdigest(),
        "existe.png": SENTINEL,
        "protegido.png": SENTINEL,
    }
    log = []
    actions = {}
    matches = 0
    views = 0
    for step in current["plan"]:
        label = step["label"]
        p, n = ref["states"][label], native["states"][label]
        shot = current["windows"][label]
        assert shot["sizes"] == [[1440, 960]] * 2 and shot["different"] > 0
        views += p["view"] == n["view"]
        if "via" not in step:
            continue
        assert p["hits"] == n["hits"] == 1 and not (p["timeout"] or n["timeout"])
        assert n["dialogs"] == ({} if label in ("vacia", "interrumpir") else DIALOG)
        path = "$ROOT/Ensayo/" + step["png"]
        if win:
            path = path.replace("/", "\\")
        expected = (
            [["Error", "No se pudo guardar: " + path]]
            if label == "error"
            else PROMPTS.get(label, [])
        )
        assert n["messages"] == expected
        if label not in ("interrumpir", "cambio", "original"):
            assert n["dialogs"] == p["dialogs"] and n["messages"] == p["messages"]
        delivered = file_at(n, step)
        if label in SAVED:
            assert delivered["bytes"] == delivered["opencv"]
            assert delivered["rgb"] == n["export"]
            if label != "reducida":
                assert delivered["rgb"] == n["srgb"]
            if win and label == "menu":
                assert n["rgb"] != n["srgb"] and n["rgb"] != delivered["rgb"]
            assert delivered["rgb"][:2] == n["rgb"][:2]
            if step["png"] != step["path"]:
                assert not n["selected"]
            assert n["status"] == p["status"] == "Vista previa guardada: " + path
            log.append("Vista previa guardada en: " + path)
            files[Path(step["png"]).name] = delivered["bytes"]
            matches += file_at(p, step) == delivered
        elif label in ("rechazar", "cambio"):
            assert delivered == {"bytes": SENTINEL}
        elif label == "original":
            assert delivered["bytes"] == native["originals"][ORIGINAL]
        else:
            assert label in ("cancelar", "vacia", "interrumpir", "error")
            assert not n["selected"] and not n["actual"]
        if label not in SAVED and label != "interrumpir":
            assert n["status"] == n["old"]
        assert n["log"] == n["monitor"] == log
        if label not in ("interrumpir", "elegida", "cambio", "error", "original"):
            assert p["log"] == p["monitor"] == log
        actions[label] = all(
            p[k] == n[k]
            for k in (
                "selected",
                "actual",
                "hits",
                "messages",
                "dialogs",
                "timeout",
                "status",
                "log",
                "monitor",
            )
        )
    assert native["outputs"] == files
    return actions, matches, views


def zoom(run, earlier):
    p = run["python"]["states"]
    now = run["rust"]["states"]
    old = earlier["rust"]["states"]
    assert old["elegida"]["zoom"] == "100%" and old["elegida"]["scale"] > 9
    assert old["regresar"]["zoom"] == "100%" and old["regresar"]["scale"] < 0.11
    for change, click, dims in (
        ("elegida", "comparar", [138, 102]),
        ("regresar", "comprobar", [1440, 960]),
    ):
        a, b = now[change], now[click]
        assert old[change]["view"] != old[click]["view"]
        assert a["view"] == b["view"] == p[click]["view"] == old[click]["view"]
        assert a["zoom"] == b["zoom"] == "100%"
        assert a["scale"] == b["scale"] == 1
        assert a["draw"] == b["draw"] == dims
    assert now["reducida"]["export"][:2] == [560, 373]
    assert p["detalle"]["selected"]["rgb"][:2] == [560, 373]
    assert now["detalle"]["selected"]["rgb"] == now["reducida"]["srgb"]
    assert now["detalle"]["scale"] == 1 and now["detalle"]["draw"] == [1440, 960]
    assert now["elegida"]["source"] == now["interrumpir"]["source"] == "01_Muestra.png"
    assert now["elegida"]["view"] == now["interrumpir"]["view"]
    assert p["interrumpir"]["selected"] and not now["interrumpir"]["selected"]


def verify(folder, run, win):
    system = "windows" if win else "linux"
    prev = read(RUST / "transiciones/results" / system / "packages.json")
    previous = next(iter(prev.values()))["run"]
    all_actions = {}
    results = {}
    matches = views = 0
    probes = set()
    for name, length in (
        ("dialogo", 8),
        ("edicion", 10),
        ("destino", 7),
        ("rapida", 8),
    ):
        item = read(folder / (name + ".json"))
        results[name] = item
        current = item["current"]
        assert len(current["plan"]) == len(current["windows"]) == length
        for program in ("desktop", "cli"):
            assert current[program] == run[program]
            if name != "rapida":
                assert item["previous"][program] == previous[program]
        probes.add(current["probe"])
        actions, exact, regions = inspect(current, win)
        assert not all_actions.keys() & actions.keys()
        all_actions.update(actions)
        matches += exact
        views += regions
    assert len(probes) == 1 and run["desktop"] not in probes
    assert len(all_actions) == 24 and len(SAVED) == 17
    assert (
        matches == 14
        and sum(all_actions.values()) == 16
        and views == (27 if win else 26)
    )
    different = {
        "ajustar",
        "detalle",
        "interrumpir",
        "elegida",
        "cambio",
        "error",
        "original",
    }
    different.add("mayusculas" if win else "seleccion")
    assert {label for label, same in all_actions.items() if not same} == different
    d = results["dialogo"]
    old = d["previous"]["rust"]["states"]
    now = d["current"]["rust"]["states"]
    assert old["menu"]["selected"]["rgb"] == now["menu"]["selected"]["rgb"]
    assert old["menu"]["selected"]["bytes"] != now["menu"]["selected"]["bytes"]
    common = now["menu"]["selected"]
    assert common == now["atajo"]["selected"] == now["mayusculas"]["selected"]
    assert common == now["extension"]["actual"] == now["sustituir"]["actual"]
    assert "copia.original.jpeg" in d["previous"]["rust"]["outputs"]
    out = d["current"]["python"]["outputs"]
    correct = "Cámara ñ.PNG"
    assert out[correct.encode().decode("cp1252") if win else correct] == common["bytes"]
    assert (correct in out) == (not win)
    conflict = results["destino"]
    assert conflict["previous"]["rust"]["changed"] == [ORIGINAL]
    assert conflict["current"]["python"]["outputs"]["protegido.png"] != SENTINEL
    assert not conflict["current"]["python"]["states"]["cambio"]["messages"]
    edition = results["edicion"]
    stale = edition["previous"]["rust"]["states"]
    assert (
        stale["seleccion"]["selected"]
        == stale["girar"]["selected"]
        != stale["completa"]["selected"]
    )
    p = edition["current"]["python"]["states"]
    n = edition["current"]["rust"]["states"]
    assert p["ajustar"]["selected"]["rgb"][:2] == [560, 373]
    assert n["ajustar"]["selected"]["rgb"][:2] == [720, 480]
    for stage in ("ajustar", "real", "ampliada", "girar", "reabrir"):
        assert n[stage]["selected"] == p["real"]["selected"]
    assert (
        n["seleccion"]["selected"]
        == n["completa"]["selected"]
        == p["completa"]["selected"]
    )
    assert n["seleccion"]["source"] == n["completa"]["source"] == "02_Azul.TIF"
    for label in ("completa", "volver"):
        assert n[label]["zoom"] == str(round(n[label]["scale"] * 100)) + "%"
        assert n[label]["view"] == p[label]["view"]
    zoom(results["rapida"]["current"], results["rapida"]["before_zoom"])
    print(
        f"{system} · 24 acciones, {sum(all_actions.values())} coincidencias literales de guardado, {matches}/17 archivos iguales, {views}/33 áreas del visor iguales. Originales intactos en Rust."
    )
