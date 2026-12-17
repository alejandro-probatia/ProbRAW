"""Cotejar en Windows las vías de apertura, los ajustes, la exportación y la distribución."""
import argparse
from collections import Counter
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
OLD = RUST / "cambio_foto"
RELEASE = RUST / "target/apertura-windows-3n10u7sh"
FOLDER = HERE / "results/windows"
sys.path[:0] = [str(RUST), str(RUST.parent)]
from apertura_windows import panel
from cambio_foto import comprobar as history
from cola_interrumpida.comprobar import check_cancelled, check_files, check_mixed, outcome

pkg, read, digest = history.pkg, history.read, history.digest
manifest, check, MANUALS = history.manifest, history.check, history.MANUALS


def sources():
    assert digest(OLD / "SHA256SUMS") == "f6f7fa350e2c5d39cae8885f38fffad981eff4ca7397192f85a59ee4003ca43e"
    for d in (HERE, OLD):
        pkg.prior.receipts(d, manifest(d / "SHA256SUMS"))
    past, now = (read(d / "sources.json") for d in (OLD, HERE))
    assert len(now) == 963 and now.keys() == past.keys() | {"rust/cambio_foto/SHA256SUMS"}
    assert {k for k in past if past[k] != now[k]} == {
        "rust/README.md", "rust/HANDOFF.md",
        *("rust/desktop/src/" + path for path in (
            "delivery.rs", "editor.rs", "editor/batch.rs", "editor/raster_cache.rs",
            "editor/selection.rs", "editor/white.rs", "tests.rs", "widgets.cpp"
        )),
    }
    pkg.prior.receipts(RUST.parent, now)


def queue(current):
    cases = {p.stem: read(p) for p in (FOLDER / "cola").glob("*.json")}
    originals = cases["actual"]["originals"]
    assert len(set(originals.values())) == 6 and len(cases) == 3
    for name, item in cases.items():
        assert item["originals"] == originals
        assert item["cli"] == current["cli"] and item["desktop"] == current["desktop"]
        assert item["workers"] == (2 if name == "cancelar" else 1)
        assert item["probe"] == cases["actual"]["probe"]
    mixed = cases["actual"]["runs"]["directo"]
    check_mixed(mixed["states"], 3)
    outputs = {"01-azul_v002.tiff", "03-ausente.tiff", "04-ámbar.tiff", "05-verde.tiff"}
    check_files(mixed, originals, outputs, "ADOBE_DEFLATE")
    compressed = {k: v["tiff"] for k, v in mixed["checks"].items()}
    reference = read(OLD / "results/windows/cola/actual.json")["runs"]["directo"]
    assert compressed == {k: v["tiff"] for k, v in reference["checks"].items()}
    check_cancelled(cases["cancelar"]["runs"], compressed, originals, True)
    failed = cases["sin-firma"]["runs"]["directo"]
    check_files(failed, originals, set(), None)
    outcome(failed["states"]["mixta"], "Error", "0 TIFF · 5 errores")
    rows = failed["states"]["reparada"]["queue"]
    assert len(rows) == 4
    for row in rows:
        msg = row[5]
        assert "pip install" not in msg and "c2pa\\c2pa_c.dll" in msg and "ZIP" in msg
    print("Cola verificada · reanudación, cuatro TIFF idénticos y diagnóstico sin C2PA.")


FILES = ("tiff", "png", "jpg", "rampa", "dng")
SHOTS = {
    "menu": ("tiff", "menu"), "miniatura": ("tiff", "miniatura"), "claro": ("historial", "claro"),
    "importada": ("importar", "importada"), "srgb": ("espacios", "srgb"),
    "sustituta": ("cambio", "sustituta"), "con": ("con", "lote"), "sin": ("sin", "lote"),
}


def pixels(report, key):
    return report["outputs"][key + ".tiff"]["pixels"]


def end(report, step):
    return report["states"][step]["end"]


def match(report, left, right):
    assert pixels(report, left) == pixels(report, right)
    for k in ("ev", "curve", "space", "icc", "recipe"):
        assert report["metrics"][left][k] == report["metrics"][right][k], (left, right, k)


def series(key, build, current, expected, before, contrast):
    items = {f.stem: read(f) for f in (FOLDER / key).glob("*.json")}
    assert items.keys() == contrast.keys()
    assert set(items) == (set(FILES) if not build else set(FILES) | {
        "cambio", "con", "curva", "detalles", "espacios", "historial", "importar", "perfil", "receta", "sin"
    })
    totals = tuple(sum(len(d.get(field, {})) for d in items.values())
                   for field in ("states", "outputs", "batch", "png"))
    assert totals == expected
    for name, d in items.items():
        assert d["cli"] == current["cli"]
        if build:
            assert d["desktop"] == build["desktop"] and d["probe"] == items["tiff"]["probe"]
            assert not any(state["errors"] for state in d["states"].values())
        if before:
            assert d["originals"] == before[name]["originals"]
            if build:
                assert d["states"].keys() == before[name]["states"].keys()
                assert d["outputs"].keys() == before[name]["outputs"].keys()
        assert d["outputs"].keys() == contrast[name].keys()
        for filename, data in d["outputs"].items():
            stem = filename.removesuffix(".tiff")
            measured = d["metrics"][stem]
            extra = contrast[name][filename]
            assert measured["signed"] and data["verified"] and data["dtype"] == "uint16"
            assert d["originals"][data["source"]] == data["original"]
            assert extra["origin"] == extra["requested"] == data["source"]
            assert all(measured[k] == extra[k] for k in ("icc", "recipe", "curve"))
        for stem, data in d["png"].items():
            assert d["screens"][stem + "-srgb.png"] == {k: data[k] for k in ("size", "rgb")}
    if build:
        from archivo_visor.probar import picture
        assert {k[0] for k in panel.VIEWS} == SHOTS.keys()
        for label, (case, name) in SHOTS.items():
            saved = picture(FOLDER / "capturas" / f"{label}-{key}.png")
            assert saved["size"] == (1440, 900)
            assert items[case]["screens"][name + ".png"] == {**saved, "size": list(saved["size"])}
    return items


def compare_files(actual, prior, beta, contrast):
    samples = 0
    for k in FILES:
        d, old, py = actual[k], prior[k], beta[k]
        now = contrast["actual"][k]
        assert set(d["metrics"]) == {"menu", "miniatura", "reabierta"}
        assert d["png"]["png_menu"] == d["png"]["png_tira"] == py["png"]["png_tira"]
        assert d["metrics"]["menu"] == d["metrics"]["miniatura"] == d["metrics"]["reabierta"]
        match(d, "menu", "miniatura")
        match(d, "menu", "reabierta")
        for field in ("before_signature", "settings", "recipe", "icc"):
            assert len({v[field] for v in now.values()}) == 1
        for field in ("tiff", "proof"):
            assert len({v[field] for v in d["outputs"].values()}) == 3
            assert d["outputs"]["miniatura.tiff"][field] != py["outputs"]["miniatura.tiff"][field]
        equal = now["miniatura.tiff"]["before_signature"] == contrast["python"][k]["miniatura.tiff"]["before_signature"]
        assert equal == (k == "dng")
        errors = py["states"]["miniatura"]["errors"]
        assert bool(errors) == (k != "rampa")
        if errors:
            assert len(errors) == 1 and "Fallo de paridad colorimetrica" in errors[0]
        rgb = d["metrics"]["menu"]["rgb"]
        if k == "dng":
            assert pixels(d, "menu") == pixels(old, "menu") == pixels(py, "miniatura")
            assert rgb["rounded"]["maximum"] == 0 and rgb["high_byte"]["maximum"] == 13
            assert rgb["rounded"]["samples"] == 1036800
            assert not py["history"]
            assert d["history"]["Uno/B.dng"]["outputs"] == ["menu.tiff", "miniatura.tiff", "reabierta.tiff"]
        else:
            assert old["metrics"]["menu"]["curve"] == "gamma:1.8"
            assert old["metrics"]["menu"]["rgb"]["decoded"]["maximum"] == 13970
            assert pixels(old, "menu") == pixels(py, "miniatura") != pixels(d, "menu")
            assert pixels(old, "miniatura") == pixels(d, "miniatura")
            assert rgb["decoded"]["maximum"] == rgb["high_byte"]["maximum"] == 0
            samples += rgb["decoded"]["samples"]
    assert samples == 778752
    print("Cinco originales · iguales por las tres vías antes de firmar. PNG idénticos a Python.")


def editing(actual, prior, arithmetic):
    h = actual["historial"]
    assert pixels(prior["historial"], "base") == pixels(prior["historial"], "uno")
    match(h, "base", "cero")
    match(h, "uno", "otra_vez")
    assert pixels(h, "base") != pixels(h, "uno")
    assert h["png"]["repetir"] == h["png"]["claro"] != h["png"]["restaurar"]
    assert h["png"]["restaurar"] == actual["tiff"]["png"]["png_menu"]
    assert set(arithmetic) == {"historial/uno", "historial/otra_vez", "con/editada", "con/lote", "sin/lote"}
    for key, proof in arithmetic.items():
        case, step = key.split("/")
        d = actual[case]
        output = d["batch"]["A normal.tiff"] if step == "lote" else d["outputs"][step + ".tiff"]
        assert proof["actual"] == proof["expected"] == output["pixels"]
        assert proof["delta"]["maximum"] == 0 and proof["delta"]["samples"] == 259200
        assert proof["ev"] == (1 if case == "historial" else -1 if case == "con" else 0)
    for case, step, ev in (("con", "editada", -1), ("sin", "base", 0)):
        d, old = actual[case], prior[case]
        out = d["batch"]["A normal.tiff"]
        assert out["verified"] and out["original"] == d["originals"][out["source"]]
        assert out["ev"] == ev and out["curve"] == "linear"
        assert out["pixels"] == pixels(d, step) and out["icc"] == d["metrics"][step]["icc"]
        previous = old["batch"]["A normal.tiff"]
        assert previous["ev"] == -1 and previous["pixels"] == pixels(old, "base")
    c = actual["curva"]
    for a, b in (("ninguna", "miniatura"), ("srgb", "curva_tira"),
                 ("ev", "curva_tira_ev"), ("lineal", "lineal_tira")):
        match(c, a, b)
    assert len({pixels(c, k) for k in c["metrics"]}) == 4
    assert c["png"]["vista_srgb"] == c["png"]["visor_curva"] != c["png"]["vista_ev"]
    d = actual["detalles"]
    match(d, "antes", "reinicio")
    match(d, "nitidez", "volver")
    assert end(d, "regreso")["sharpen"] == 73 and end(d, "limpia")["sharpen"] == 0
    assert pixels(d, "antes") != pixels(d, "volver")
    d = actual["cambio"]
    assert end(prior["cambio"], "sustituta")["sharpen"] == 70
    assert end(d, "sustituta")["sharpen"] == 0
    assert d["screens"]["sustituta-srgb.png"] == d["screens"]["comprobar_b-srgb.png"]
    for step in ("cambiar", "tira_cambio"):
        assert "Ha cambiado el original" in end(d, step)["status"]
        assert step + ".tiff" not in d["outputs"]
    match(d, "inicial", "restaurada")
    match(d, "inicial", "recuperada")
    print("Exposición, curva, nitidez, sustitución y lote · cinco cálculos RGB exactos.")


def profiles(actual, prior):
    space = actual["espacios"]
    match(space, "inicial", "prophoto")
    match(space, "srgb", "anterior")
    match(space, "adobe", "avanzar")
    assert len({v["icc"] for v in space["metrics"].values()}) == 3
    assert len({v["pixels"] for v in space["outputs"].values()}) == 1
    direct, imported = actual["perfil"], actual["importar"]
    assert end(prior["importar"], "importada")["space"] == "ProPhoto RGB"
    assert [end(imported, n)["space"] for n in ("inicial", "importada", "antes", "despues", "otra")] == [
        "ProPhoto RGB", "sRGB", "ProPhoto RGB", "sRGB", "ProPhoto RGB"
    ]
    match(imported, "inicial", "antes")
    match(imported, "importada", "despues")
    match(direct, "estandar", "sin_cambio")
    match(direct, "variante", "volver")
    assert pixels(direct, "estandar") == pixels(imported, "importada") != pixels(direct, "variante")
    assert direct["metrics"]["estandar"] == imported["metrics"]["importada"]
    assert direct["png"]["vista"] == imported["png"]["vista_importada"]
    scientific = actual["receta"]
    for k in ("salida_lineal", "salida_oscura"):
        m = scientific["metrics"][k]
        assert m["curve"] == "linear" and m["space"] == "srgb" and m["icc"] == space["metrics"]["srgb"]["icc"]
    assert pixels(scientific, "salida_lineal") == pixels(scientific, "sin_ev")
    assert pixels(scientific, "salida_oscura") == pixels(actual["con"], "editada")


def regression(current):
    totals = Counter()
    for name in history.DELIVERIES:
        doc = read(FOLDER / "regresion" / (name + ".json"))
        past = read(OLD / "results/windows/actual" / (name + ".json"))
        assert doc["desktop"] == current["desktop"] and doc["cli"] == current["cli"]
        for field in ("states", "originals"):
            assert doc[field] == past[field]
        assert doc["outputs"].keys() == past["outputs"].keys()
        for file, result in doc["outputs"].items():
            for field in ("source", "original", "detail", "shape", "dtype", "pixels"):
                assert result[field] == past["outputs"][file][field]
            assert result["verified"] and result["original"] == doc["originals"][result["source"]]
        assert doc["history"].keys() == past["history"].keys()
        for file, data in doc["history"].items():
            assert data["outputs"] == past["history"][file]["outputs"]
        totals.update(actions=len(doc["states"]), files=len(doc["outputs"]))
    assert totals == {"actions": 60, "files": 38}
    for case, count in (("tiff", 19), ("dng", 23)):
        doc = read(FOLDER / "historial" / (case + ".json"))
        past = read(RUST / "historial_receta/results/windows" / ("actual-" + case + ".json"))
        assert doc == {**past, "desktop": current["desktop"], "probe": doc["probe"]}
        assert len(doc["states"]) == count
    print("Regresión · 60 acciones de selección, 38 entregas y 42 estados de historial.")


def photographs(previous, current):
    data = read(FOLDER / "contraste.json")
    prior = series("antes", previous, current, (112, 60, 2, 20), None, data["antes"])
    actual = series("actual", current, current, (112, 60, 2, 20), prior, data["actual"])
    beta = series("python", None, current, (15, 5, 0, 5), prior, data["python"])
    compare_files(actual, prior, beta, data)
    editing(actual, prior, data["aritmetica"])
    profiles(actual, prior)
    regression(current)
    print("Resultados de Windows · 112 acciones, 60 TIFF individuales, 2 de lote y 20 PNG.")


def validate(system, hashes, packages):
    assert system == "windows"
    folder = FOLDER
    old = OLD / "results/windows"
    payload = manifest(folder / "payload.sha256")
    ancestor = manifest(old / "payload.sha256")
    assert ancestor.keys() == payload.keys()
    assert {k for k in ancestor if ancestor[k] != payload[k]} == {"probraw-ui.exe"}
    assert check(system, payload) == {**{k: [21, 13] for k in MANUALS}, "LEEME.md": [2, 0]}
    records = read(folder / "packages.json")
    assert records.keys() == pkg.PACKAGES[system].keys()
    previous = next(iter(read(old / "packages.json").values()))["run"]
    current = {
        **previous,
        "manifest": digest(folder / "payload.sha256"),
        "desktop": payload["probraw-ui.exe"],
        "cli": payload["probraw.exe"],
    }
    assert len(payload) == current["files"] == 695
    assert hashes.keys() == {pkg.WIN, pkg.SETUP}
    assert records["zip"] == {"sha256": hashes[pkg.WIN], "run": current}
    installers = read(folder / "instalador.json")
    built = installers["original"]
    assert built["installer"] == hashes[pkg.SETUP] and built["zip"] == hashes[pkg.WIN]
    assert built["files"] == len(payload) + 1 and built["manifest"] == current["manifest"]
    assert built["installer"] != installers["second"]["installer"]
    assert {**installers["second"], "installer": built["installer"]} == built
    if packages:
        from diseno.instalador import inspect
        pkg.prior.receipts(RELEASE, hashes)
        pkg.prior.archive(RELEASE / pkg.WIN, payload)
        assert inspect(RELEASE / pkg.WIN, RELEASE / pkg.SETUP, folder / "payload.sha256") == built
    lines = read(folder / "autonomia.json")
    assert len(lines) == 21 and lines == read(old / "autonomia.json")
    assert sum("all 4 files matched byte for byte" in s for s in lines) == 10
    assert "Native matches: 40/40 (20 successful, 20 expected errors)" in lines
    tests, past = [read(d / "escritorio.json") for d in (folder, old)]
    assert tests["clippy"] and tests["nef"] == past["nef"] and len(tests["nef"]) == 2
    added = {
        "delivery::tests::raster_batch_proof_records_only_the_tone_actually_applied",
        "delivery::tests::raster_exports_use_the_visible_controls_and_keep_the_icc",
        "editor::tests::a_raster_recipe_loaded_from_the_menu_restores_its_icc_on_undo_and_redo",
        "editor::tests::neutral_tiff_has_the_same_balance_in_the_menu_strip_and_pending_panel",
        "editor::tests::opening_a_replaced_tiff_never_reuses_edits_by_filename",
        "editor::tests::raster_strip_exposure_is_rendered_and_survives_history",
    }
    replaced = {"delivery::tests::only_a_filmstrip_raster_skips_the_raw_tone_curve"}
    assert set(tests["normal"]) == (set(past["normal"]) - replaced) | added
    assert len(set(tests["normal"])) == len(tests["normal"]) == 187
    assert set(tests["normal"]).isdisjoint(tests["nef"])
    print("Windows · 40 casos de consola y 189 pruebas del escritorio. ZIP e instalador identificados.")
    photographs(previous, current)
    queue(current)
    assert "c2pa/c2pa_c.dll" in payload
    pairs = read(folder / "parejas.json")
    assert len(pairs) == 4 and sum(len(entry["frames"]) for entry in pairs.values()) == 48
    for size, data in pairs.items():
        assert data["before"] == previous["desktop"] and data["after"] == current["desktop"]
        assert data["requested"] == size
        assert data["previous"] == data["native"] and len(data["native"]) == 25
        assert data["old_differences"] == data["differences"] and len(data["differences"]) == 3
    assert sum(frame["pixels"] == 0 for p in pairs.values() for frame in p["frames"].values()) == 38


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packages", action="store_true")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    sources()
    validate("windows", manifest(HERE / "paquetes.sha256"), args.packages)
    assert (HERE / "analisis.html").read_text("utf8") == panel.render()
    assert read(HERE / "results/navegador.json") == [
        {"width": w, "groups": 34, "images": 16, "overflow": 0, "actual": len(panel.RECENT)}
        for w in (1440, 390)
    ]
    print("Pendientes en Windows · perfiles, firmas, fechas, historial, cancelaciones, compresión, mensajes e instalación física.")
    return int(args.strict)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O.")
    sys.exit(main())
