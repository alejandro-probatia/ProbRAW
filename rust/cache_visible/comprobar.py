"""Verificación de la entrega para Windows y de las diferencias pendientes."""

import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
OLD = RUST / "recorte"
RELEASE = RUST / "target/cache-windows-4lsyyw6k"
sys.path[:0] = [str(RUST), str(RUST.parent)]
from recorte import comprobar as history
from recorte import contrastar
from cache_visible import cobertura

pkg, read, digest = history.pkg, history.read, history.digest
manifest, check, MANUALS = history.manifest, history.check, history.MANUALS
FOLDER = HERE / "results/windows"


def sources():
    assert digest(OLD / "SHA256SUMS") == "dbbb6c88437f8e44aaa6aab2d032ac935d6a110fc1d02698fa8ee8e00bce3f5f"
    for d in (HERE, OLD, RUST / "color_dng"):
        pkg.prior.receipts(d, manifest(d / "SHA256SUMS"))
    past, now = (read(d / "sources.json") for d in (OLD, HERE))
    assert len(now) == 958 and now.keys() == past.keys() | {
        "rust/recorte/SHA256SUMS", "rust/color_dng/SHA256SUMS",
    }
    assert {k for k in past if past[k] != now[k]} == {
        "rust/desktop/src/main.rs", "rust/desktop/src/editor.rs",
        "rust/desktop/src/editor/cache.rs", "rust/desktop/src/widgets.cpp",
        "rust/desktop/src/viewer_icons.h", "rust/README.md", "rust/HANDOFF.md",
    }
    pkg.prior.receipts(RUST.parent, now)


def cache(previous, current):
    reference, before, now = (
        read(FOLDER / f"{key}.json") for key in ("referencia", "anterior-cache", "cache")
    )
    assert reference["source"] == digest(RUST.parent / "src/probraw/ui/window/preview_load.py")
    assert before["probe"] != now["probe"]
    for record, pack in ((before, previous), (now, current)):
        assert record["desktop"] == pack["desktop"] and record["cli"] == pack["cli"]
        assert record["cleanup"] == {"keep": [True] * 3, "removed": True}
        a, b = [record[k]["inputs"] for k in "01"]
        assert len(a) == len(b) == 18 and a.keys() == b.keys()
        assert {k for k in a if a[k] != b[k]} == {"mixta/03_Tercera.dng.probraw.json"}
        assert a["mixta/01_Primera.dng"] == a["mixta/03_Tercera.dng"] != a["mixta/02_Segunda.dng"]
        for stage, count in (("0", 4), ("1", 3)):
            entries = record[stage]["entries"]
            assert len(entries) == count and len(set(entries.values())) == 3
    past = before["0"]["states"]
    assert not past["rechazar"]["prompts"] and "3 creadas" in past["rechazar"]["after"]["status"]
    assert "1 reutilizadas" in past["sustituir"]["after"]["status"]
    states = {**now["0"]["states"], **now["1"]["states"]}
    assert len(states) == 17 and len(reference["steps"]) == 6
    for key, expected in reference["steps"].items():
        assert states[key]["prompts"] == expected["prompts"]
        if not expected["start"]:
            event = states[key]
            assert not event["start"]["busy"] and event["before"]["status"] == event["after"]["status"]
        else:
            assert len(expected["start"]) == states[key]["start"]["max"]
    for event in states.values():
        end = event["after"]
        assert end["available"] and not any(end[k] for k in ("busy", "timer", "cancel", "visible"))
    for name in ("cancelar", "escape"):
        step = states[name]
        start, stopping = step["start"], step["stopping"]
        assert step["refused"] and not start["available"] and start["busy"] and start["timer"]
        assert start["visible"] and start["readable"] and start["cancel"]
        assert start["file_count"] == 5 and start["max"] == 4 and start["value"] == 0
        assert "01_Primera.dng" in start["phase"] and "Esc" in start["button"]
        assert not stopping["cancel"] and stopping["busy"] and not stopping["available"]
        assert "Deteniendo" in stopping["phase"]
        assert step["after"]["status"] == "Caché detenida · 1 de 4 · 1 nueva · 0 reutilizadas · 0 errores · 3 pendientes"
    assert states["cancelar"]["hit"]
    assert states["actual"]["after"]["status"] == "Caché lista · 1 de 1 · 1 nueva · 0 reutilizadas · 0 errores"
    assert states["reusar"]["after"]["status"] == "Caché lista · 1 de 1 · 0 nuevas · 1 reutilizada · 0 errores"
    error = states["sustituir"]
    assert "0 reutilizadas · 1 error" in error["after"]["status"]
    assert "Ha cambiado el original" in error["detail"]["text"]
    for key, text in {
        "continuar": "2 nuevas · 1 reutilizada", "reanudar": "2 nuevas · 1 reutilizada",
        "cambio": "1 nueva · 2 reutilizadas", "repetir": "0 nuevas · 3 reutilizadas",
        "intacta": "0 nuevas · 3 reutilizadas", "cacheada": "0 nuevas · 3 reutilizadas",
    }.items():
        step = states[key]
        assert step["after"]["status"] == "Caché con errores · 4 de 4 · " + text + " · 1 error"
        detail = step["detail"]
        assert step["after"]["details"] and detail["copied"] and detail["readOnly"]
        assert "04_Dañada.dng" in detail["text"] and detail["text"] in step["events"]
        assert step["prompts"] == reference["steps"]["continuar"]["prompts"]
    for tag in ("continuar", "repetir"):
        assert states[tag]["detail"]["captured"]
        assert (FOLDER / "cache/0" / (tag + "-detalle.png")).is_file()
    assert states["confirmar"]["prompts"][0][2] is False and states["limpiar"]["prompts"][0][2] is True
    assert states["confirmar"]["message"] == states["cambio"]["after"]["status"]
    assert "14 archivos" in states["limpiar"]["message"]
    assert digest(FOLDER / "cache/0/foto.png") != digest(FOLDER / "cache/0/carpeta.png")
    print("Caché · 17 acciones en dos aperturas. Seis decisiones contrastadas con la beta.")


def crops(current):
    previous = OLD / "results/windows/casos"
    cases = sorted(p.name for p in previous.glob("nuevo*"))
    assert len(cases) == 8 and sorted(p.name for p in (FOLDER / "casos").iterdir()) == cases
    count, hashes = 0, set()
    for name in cases:
        original = read(previous / name / "resultado.json")
        candidate = read(FOLDER / "casos" / name / "resultado.json")
        assert original["originals"] == candidate["originals"]
        assert candidate["desktop"] == current["desktop"] and candidate["cli"] == current["cli"]
        assert candidate["outputs"].keys() == original["outputs"].keys()
        assert candidate["states"].keys() == original["states"].keys()
        for key, state in candidate["states"].items():
            earlier = original["states"][key]
            if key not in candidate["outputs"]:
                assert state == earlier
            else:
                assert {**state, "report_sha256": earlier["report_sha256"]} == earlier
        for key, item in candidate["outputs"].items():
            old = original["outputs"][key]
            assert old == {**item, "proof": old["proof"]}
            assert item["proof"] != old["proof"] and item["exit"] == 0
            assert digest(OLD / "results/tiff" / (item["tiff"] + ".tiff")) == item["tiff"]
            a, b = candidate["states"][key], original["states"][key]
            assert a["report"] == b["report"] and a["report_sha256"] != b["report_sha256"]
            hashes.add(item["proof"])
            count += 1
        # The independent model reopens each stored TIFF and measures crop and rotation.
        contrastar.check_case("windows", "nuevo", name[5:], original["desktop"],
                              original["cli"], contrastar.profile_of("windows"))
        for key in ("segundo", "derecha", "real"):
            if key in candidate["states"] and "view" in candidate["states"][key]:
                assert candidate["states"][key]["view"] == original["states"][key]["view"]
    assert count == len(hashes) == 50
    print("50 TIFF idénticos al Rust anterior. Firmas válidas. Difieren los bytes de Proof y de los informes.")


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
        "cancellation_before_first_item_leaves_all_pending_and_new_task_can_resume",
        "cancellation_drains_current_file_and_never_opens_the_next_one",
        "selected_file_is_checked_by_content_before_a_hit",
        "stopping_during_last_item_never_invents_pending_work",
    }
    assert set(tests["normal"]) == set(past["normal"]) | {
        "editor::cache::activity_tests::" + name for name in added
    }
    assert len(set(tests["normal"])) == len(tests["normal"]) == 173
    assert set(tests["normal"]).isdisjoint(tests["nef"])
    print("Windows · 40 casos de consola y 175 pruebas del escritorio. ZIP e instalador identificados.")
    cache(previous, current)
    crops(current)
    earliest = next(iter(read(RUST / "informes_qa/results/windows/packages.json").values()))["run"]
    history.visor.selection(folder, earliest, current)
    reference = next(iter(read(RUST / "cola_interrumpida/results/windows/packages.json").values()))["run"]
    history.check_values(folder, reference, current)
    pairs = read(folder / "parejas.json")
    assert len(pairs) == 4 and sum(len(entry["frames"]) for entry in pairs.values()) == 48
    scenes = read(folder / "visual.json")
    for size, data in pairs.items():
        assert data["before"] == previous["desktop"] and data["after"] == current["desktop"]
        assert data["requested"] == size
        scene = scenes[data["actual"]]
        differences = scene["lab"]["differences"]
        assert differences == read(old / "visual.json")[data["actual"]]["lab"]["differences"]
        assert len(differences) == 19
        assert [(d[2], d[3]) for d in differences if d[1] == "table"] == [
            (r, c) for r in range(5) for c in (12, 13, 14)
        ]
        assert sum(d[1] == "samples" for d in differences) == 2
        assert sum(d[1] == "message" for d in differences) == 2
        assert data["previous"] == data["native"] == scene["native"]
        assert data["beta"] == scene["python"] and len(data["native"]) == 25
        for key in ("native0.png", "native2.png"):
            assert data["frames"][key]["pixels"] == 0
    history.markers.design(folder)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packages", action="store_true")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    sources()
    validate("windows", manifest(HERE / "paquetes.sha256"), args.packages)
    assert (HERE / "cobertura.html").read_text("utf8") == cobertura.render()
    assert read(HERE / "results/panel.json") == [
        {"width": w, "groups": 34, "images": 6, "overflow": 0}
        for w in (1440, 390)
    ]
    print("34 grupos revisados en la matriz. Pendientes en Windows, incluidas diferencias de selección, lecturas, informes y firmas.")
    return int(args.strict)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O.")
    sys.exit(main())
