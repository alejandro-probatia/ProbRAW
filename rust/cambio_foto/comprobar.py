"""Cotejar en Windows el cambio de foto, la exportación, la cola y la distribución."""
import argparse
from collections import Counter
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
OLD = RUST / "cola_windows"
RELEASE = RUST / "target/foto-windows-sgun41nk"
FOLDER = HERE / "results/windows"
sys.path[:0] = [str(RUST), str(RUST.parent)]
from cambio_foto import panel
from cola_windows import comprobar as history
from cola_interrumpida.comprobar import check_cancelled, check_files, check_mixed, outcome

pkg, read, digest = history.pkg, history.read, history.digest
manifest, check, MANUALS = history.manifest, history.check, history.MANUALS


def sources():
    assert digest(OLD / "SHA256SUMS") == "f29323ad83a35ac992a67797a08999b8c985fea7de863e20e191914b85a0887a"
    for d in (HERE, OLD):
        pkg.prior.receipts(d, manifest(d / "SHA256SUMS"))
    past, now = (read(d / "sources.json") for d in (OLD, HERE))
    assert len(now) == 962 and now.keys() == past.keys() | {"rust/cola_windows/SHA256SUMS"}
    assert {k for k in past if past[k] != now[k]} == {
        "rust/README.md", "rust/HANDOFF.md",
        *("rust/desktop/src/" + path for path in (
            "delivery.rs", "editor.rs", "editor/batch.rs", "main.rs", "tests.rs", "widgets.cpp"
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


DELIVERIES = {
    "rapida": "A B menu tecla boton doble guardar",
    "cambio": "valida primera segunda",
    "carpeta": "en_dos en_uno despues",
    "lectura": "pendiente estable",
    "ajustes": "edicion reabrir reabrir_B reabrir_C gemela restaurada",
    "raster": "tiff_base tiff_otra tiff_rapida tiff_despues",
    "grande": "ultima penultima a_lista",
    "perfil": "estandar configurada siguiente",
    "beta": "fija menu estable",
    "formatos": "png jpg de_png_a_jpg de_jpg_a_png",
}


def photographs(previous, current):
    compare = read(FOLDER / "contraste.json")
    reports = {}
    for key, build, expected in (("antes", previous, (60, 51, 29)), ("actual", current, (60, 38, 0)),
                                 ("python", None, (5, 4, 0))):
        series = reports[key] = {p.stem: read(p) for p in (FOLDER / key).glob("*.json")}
        assert series.keys() == compare[key].keys() == ({"beta"} if not build else DELIVERIES.keys())
        totals = Counter()
        for case, report in series.items():
            assert report["cli"] == current["cli"]
            if build:
                assert report["desktop"] == build["desktop"]
                assert report["probe"] == series["beta"]["probe"]
            assert report["originals"] == reports["antes"][case]["originals"]
            states, files = report["states"], report["outputs"]
            assert states.keys() == reports["antes"][case]["states"].keys()
            assert files.keys() == compare[key][case].keys()
            totals.update(actions=len(states), files=len(files))
            if key == "actual":
                assert files.keys() == {name + ".tiff" for name in DELIVERIES[case].split()}
                raws = Counter(n for row in report["history"].values() for n in row["outputs"])
                assert raws == Counter(n for n, file in files.items() if file["source"].endswith(".dng"))
                for state in states.values():
                    assert state["when"]["fileOpen"] and state["when"]["fileExport"]
            for name, file in files.items():
                info = compare[key][case][name]
                state = states[Path(name).stem]
                source = file["source"]
                assert info["origin"] == source and info["requested"] == state["when"]["selected"]
                totals["wrong"] += source != info["requested"]
                assert file["original"] == report["originals"][source]
                assert file["verified"] and file["dtype"] == "uint16" and file["shape"][-1] == 3
                assert info["identity"] == "local_self_issued" and info["offset"] > 0
                if key != "actual":
                    continue
                assert len(state["prompt"]) == 1 and not state["errors"]
                prompt = state["prompt"][0]
                assert prompt["shown"] == prompt["selected"] == source
                assert prompt["suggestion"] == Path(source).stem + "_revelado.tiff"
                assert state["end"]["status"].startswith("TIFF exportado")
                if source.endswith(".dng"):
                    assert name in report["history"][source]["outputs"]
                else:
                    assert info["curve"] == "linear"
            if build:
                for image, details in report["screens"].items():
                    if image.endswith("-visor.png"):
                        continue
                    from archivo_visor.probar import picture
                    path = FOLDER / "capturas" / f"{Path(image).stem}-{key}.png"
                    assert picture(path) == {**details, "size": (1440, 900)} and details["size"] == [1440, 900]
        assert tuple(totals[t] for t in ("actions", "files", "wrong")) == expected
    assert reports["antes"]["beta"]["probe"] != reports["actual"]["beta"]["probe"]
    new = reports["actual"]
    rapid = new["rapida"]
    for name in ("menu", "tecla", "boton", "doble"):
        moment = rapid["states"][name]["when"]
        assert moment["delay"] and moment["choice"] and moment["shown"] == "Uno/A.dng"
        assert moment["selected"] == "Uno/B.dng"
        assert rapid["outputs"][name + ".tiff"]["pixels"] == rapid["outputs"]["B.tiff"]["pixels"]
        assert reports["antes"]["rapida"]["outputs"][name + ".tiff"]["source"] == "Uno/A.dng"
    assert rapid["outputs"]["A.tiff"]["pixels"] != rapid["outputs"]["B.tiff"]["pixels"]
    assert rapid["outputs"]["guardar.tiff"]["source"] == "Dos/B.dng"
    assert len(rapid["states"]["cancelar"]["prompt"]) == 1
    assert new["carpeta"]["states"]["salir"]["end"]["status"].startswith("Directorio actual")
    assert new["carpeta"]["outputs"]["en_dos.tiff"]["pixels"] != new["carpeta"]["outputs"]["en_uno.tiff"]["pixels"]
    for n in ("fallo", "primer_fallo"):
        status = new["cambio"]["states"][n]
        assert not status["prompt"] and status["end"]["status"].startswith("Error de vista previa")
    for n in ("dentro", "deseleccion"):
        assert len(new["lectura"]["states"][n]["prompt"]) == 1
    for n, v in (("ultima", 511), ("penultima", 510), ("a_lista", 300)):
        end = new["grande"]["states"][n]["end"]
        assert end["count"] == 512 and end["lazy"] and 0 < end["tiles"] < 512
        assert new["grande"]["outputs"][n + ".tiff"]["source"] == f"Grande/{v:04d}.tiff"
    edited = new["ajustes"]["outputs"]
    assert [edited[k + ".tiff"]["detail"] for k in DELIVERIES["ajustes"].split()] == [.73, .73, .42, .25, 0, .67]
    assert edited["edicion.tiff"]["pixels"] == edited["reabrir.tiff"]["pixels"]
    print("60 acciones · 29 orígenes erróneos en la versión anterior, 38 de 38 correctos en la nueva.")
    color_and_proof(compare, reports)


def color_and_proof(compare, reports):
    actual = compare["actual"]
    for k in ("fija", "menu", "estable"):
        name = k + ".tiff"
        a, b = [compare[side]["beta"][name] for side in ("python", "actual")]
        for field in ("origin", "icc", "recipe", "before_signature", "offset", "identity"):
            assert a[field] == b[field], field
        for field in ("signature_block", "profile", "settings"):
            assert a[field] != b[field], field
        assert a["offset"] == 2076580
        assert compare["antes"]["beta"][name]["recipe"] != a["recipe"]
        x, y = [reports[side]["beta"]["outputs"][name] for side in ("python", "actual")]
        assert x["pixels"] == y["pixels"] and x["tiff"] != y["tiff"] and x["proof"] != y["proof"]
    beta = reports["python"]["beta"]
    assert beta["history"].keys() == {"Uno/A.dng"}
    for k in ("menu", "estable", "rapida"):
        assert "paridad colorimetrica" in beta["states"][k]["errors"][0]
    assert "rapida.tiff" in beta["outputs"] and "fallida.tiff" not in beta["outputs"]
    for case, values in actual.items():
        for name, info in values.items():
            custom = case == "perfil" and name != "estandar.tiff"
            assert info["args"] == ["-qh" if custom else "-qm", "-al", "-u", "-R"]
            assert info["reference"] == (
                "$CASE/Carta local.json" if custom else "colorchecker24_colorchecker2005_d50.json"
            )
            if case == "perfil":
                assert info["profile"] == "probraw_session/00_configuraciones/profiles/standard/ProPhoto.icm"
    frames = [v["view"] for d in actual.values() for v in d.values() if "view" in v]
    assert len(frames) == 20
    decoded = [v["decoded"] for v in frames if "decoded" in v]
    assert len(decoded) == 10 and sum(v["samples"] for v in decoded) == 1817856
    assert all(v["different"] == 0 for v in decoded)
    assert max(v["rounded"]["maximum"] for v in frames) == 3
    assert max(v["high_byte"]["maximum"] for v in frames) == 14
    before = compare["antes"]["raster"]["tiff_base.tiff"]["view"]
    assert before["decoded"]["different"] > 0 and before["high_byte"]["mean"] > 34
    assert actual["raster"]["tiff_base.tiff"]["view"]["high_byte"]["maximum"] == 1
    print("Color · 1 817 856 muestras RGB iguales. Tres TIFF coinciden con la beta hasta el bloque C2PA.")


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
        "editor::tests::tiff_export_never_uses_the_previous_raster_during_thumbnail_selection",
        "editor::tests::tiff_export_rejects_a_stale_dialog_even_with_the_same_basename",
        "editor::tests::export_snapshot_contains_the_visible_chart_and_argyll_without_editing_the_photo",
        "delivery::tests::only_a_filmstrip_raster_skips_the_raw_tone_curve",
    }
    assert set(tests["normal"]) == set(past["normal"]) | added
    assert len(set(tests["normal"])) == len(tests["normal"]) == 182
    assert set(tests["normal"]).isdisjoint(tests["nef"])
    print("Windows · 40 casos de consola y 184 pruebas del escritorio. ZIP e instalador identificados.")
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
    assert sum(frame["pixels"] == 0 for p in pairs.values() for frame in p["frames"].values()) == 37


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
    print("Pendientes en Windows · firma y fecha, historial de la beta, cancelaciones, compresión, mensajes y escritorio físico.")
    return int(args.strict)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O.")
    sys.exit(main())
