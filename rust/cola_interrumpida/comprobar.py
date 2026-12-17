"""Verifica la cola de revelado, sus archivos, el visor y los paquetes."""

import argparse
import sys
from pathlib import Path

from PIL import Image, ImageChops

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
OLD = RUST / "estado_muestras"
RELEASE = RUST / "target/cola-mixta-67k7n58a"
sys.path[:0] = [str(RUST), str(RUST.parent)]
from archivo_visor import comprobar as visor
from cola_interrumpida import cobertura as dashboard
from cola_interrumpida import comparar
from marcadores_lab import comprobar as markers

previous_run = visor.previous_run
RAW_CONTROLS = previous_run.RAW_CONTROLS

read, digest, manifest = previous_run.read, previous_run.digest, previous_run.manifest
pkg, lab, last = previous_run.pkg, previous_run.lab, previous_run.last
check, MANUALS = previous_run.check, previous_run.MANUALS


def sources():
    assert (
        digest(OLD / "SHA256SUMS")
        == "5473bddcb197ebefdb5a667a6e7418d7c02840ad02c86e01f06896f4cca48f6d"
    )
    for directory in (HERE, OLD):
        pkg.prior.receipts(directory, manifest(directory / "SHA256SUMS"))
    old, now = (read(d / "sources.json") for d in (OLD, HERE))
    assert len(now) == 954 and now.keys() == old.keys() | {
        "rust/estado_muestras/SHA256SUMS"
    }
    assert {p for p in old if old[p] != now[p]} == {
        "rust/desktop/src/main.rs",
        "rust/desktop/src/editor.rs",
        "rust/desktop/src/editor/batch.rs",
        "rust/desktop/src/editor/batch/direct.rs",
        "rust/desktop/src/session/queue.rs",
        "rust/desktop/src/direct.inc",
        "rust/desktop/src/queue_run.inc",
        "rust/desktop/src/layout.h",
        "rust/README.md",
        "rust/HANDOFF.md",
    }
    pkg.prior.receipts(RUST.parent, now)


def outcome(state, status, detail):
    task = state["tasks"][-1]
    text = status + ": " + detail
    assert task[1:] == ["Procesar cola de revelado", status, detail]
    assert state["global"] == [text, "Finalizado", "Sin tareas en ejecución", 1, 0]
    assert state["monitor"] == [1, 0] and state["status"] == text
    assert state["log"].splitlines()[-1] == task[1] + " · " + text


def check_files(run, originals, expected, compression):
    files = run["files"]
    outputs = run["checks"]
    assert outputs.keys() == expected
    previous = "01-azul.tiff"
    assert files[previous] == originals["02_DRV/" + previous]
    assert len(files) == 1 + len(outputs) * 2
    for name, values in outputs.items():
        raw = name.replace("_v002", "")
        key = "copia.tiff" if raw == "03-ausente.tiff" else "01_ORG/" + raw
        assert values["verified"] is True and values["compression"] == compression
        assert values["source"] == originals[key]
        assert values["tiff"] == files[name]
        assert values["proof"] == files[name + ".probraw.proof.json"]
        for field in ("pixels", "proof", "source", "tiff"):
            assert len(bytes.fromhex(values[field])) == 32


def check_mixed(states, count):
    outcome(states["mixta"], "Con errores", f"{count} TIFF · 2 errores")
    outcome(states["errores"], "Error", "0 TIFF · 2 errores")
    outcome(states["invalida"], "Error", "0 TIFF · 1 error")
    assert states["invalida"]["prompts"] == [
        ["Info", "No hay archivos válidos para procesar en la cola."]
    ]
    assert states["vacia"]["prompts"] == [["Info", "No hay elementos en cola."]]
    tasks = states["reparada"]["tasks"]
    assert states["vacia"]["tasks"] == tasks and len(tasks) == 4
    assert tasks[-1] == ["4", "Procesar cola de revelado", "Completado", "OK"]
    for key, n in (
        ("mixta", 2),
        ("errores", 2),
        ("invalida", 1),
        ("reparada", 0),
        ("vacia", 0),
    ):
        row = states[key]
        assert len(row["session"]) == len(row["queue"]) == int(row["count"]) == n
        assert all(r[2:4] == ["error", [100, "Error"]] for r in row["queue"])
    assert states["fin-cierre"] is True


def check_cancelled(pair, reference, originals, updated):
    assert pair.keys() == {"cancelar", "volver"}
    part, end = pair["cancelar"], pair["volver"]
    a, b = part["states"], end["states"]
    for op in ("cero", "parar"):
        assert a[op + "-cierre"] is False and a[op + "-cerrando"] is False
        assert (
            a[op + "-espera"]["status"]
            == "Espere a que termine la tarea antes de cerrar."
        )
        assert a[op + "-espera"]["tasks"][-1][2] == "En curso"
    assert a["fin-cierre"] is b["fin-cierre"] is True
    assert [r[2] for r in a["parar-antes"]["queue"]] == [
        "processing",
        "processing",
        "error",
        "queued",
        "queued",
    ]
    assert a["parar"]["session"] == b["reabrir"]["session"]
    assert [r["status"] for r in b["reabrir"]["session"]] == [
        "error",
        "error",
        "pending",
        "pending",
    ]
    assert [r[0] for r in a["parar"]["queue"]] == [r[0] for r in b["reabrir"]["queue"]]
    if updated:
        outcome(a["cero"], "Cancelado", "0 TIFF · 1 error · 4 pendientes")
        outcome(a["parar"], "Cancelado", "1 TIFF · 2 errores · 2 pendientes")
        check_mixed(b, 2)
    else:
        assert a["parar"]["tasks"][-1][2:] == ["Cancelado", "Cola detenida"]
    check_files(part, originals, {"01-azul_v002.tiff"}, "ADOBE_DEFLATE")
    check_files(end, originals, set(reference), "ADOBE_DEFLATE")
    assert part["files"].items() <= end["files"].items()
    assert {k: v["tiff"] for k, v in end["checks"].items()} == reference


def check_direct(q, mode, data, current):
    assert data["manual"] == (mode == "manual") and data["strict_exit"] == 1
    assert data["desktop"] == current["desktop"] and data["cli"] == current["cli"]
    a, b, c = (data[t] for t in ("python", "rust", "control"))
    assert a["originals"] == b["originals"] == c["originals"]
    assert a["states"].keys() == b["states"].keys() == c["states"].keys()
    assert len(b["states"]) == 12
    assert a["results"] == b["results"] == c["results"] and len(b["results"]) == 6
    assert all(r["verified"] for r in b["results"].values())
    assert len(b["files"]) == 14 and b["files"] == c["files"]
    assert len(data["same_times"]) == len(data["direct"]) == 7
    assert not any(data["same_times"].values())
    for key, diff in data["direct"].items():
        expected = (
            [
                ".generated_at_utc",
                ".signature.signed_payload_sha256",
                ".signature.value",
            ]
            if key.endswith(".proof.json")
            else [".outputs[0].rendered_at", ".outputs[1].rendered_at", ".updated_at"]
        )
        assert diff == expected, (key, diff)
    for key, row in b["states"].items():
        assert row["count"] == "2"
        for field in ("queue", "session", "prompts", "summary"):
            assert row[field] == a["states"][key][field]
    first = a["states"]["monitor"]["tasks"]
    tasks = b["states"]["monitor"]["tasks"]
    assert tasks[:2] == first[:2] and all(t[2:] == ["Completado", "OK"] for t in first)
    assert tasks[-1] == [
        "3",
        "Lote desde directorio",
        "Con errores",
        "3 TIFF · 1 error",
    ]
    assert b["states"]["carpeta"]["status"] == "Con errores: 3 TIFF · 1 error"
    for side in ("python", "rust"):
        assert digest(q / mode / (side + ".png")) == data["screens"]["monitor"][side]


def controls(pair):
    s = pair["cancelar"]["states"]
    for n in ("cero", "parar"):
        before, waiting, after = [s[n + suffix] for suffix in ("-antes", "-espera", "")]
        assert before["controls"] == [False, False, False, True, False, False, False]
        assert waiting["controls"] == [False] * 7
        assert before["running"] and waiting["running"]
        assert before["button"] == waiting["button"] == "Cancelar tras esta imagen"
        assert not after["running"] and after["button"] == "Revelar cola"
        assert after["controls"] == [True] * 7
        assert before["page"] == waiting["page"] == after["page"] == 2
    assert pair["volver"]["states"]["reabrir"]["controls"] == [True] * 7


def profiles(folder, current, baseline, full=False):
    target = folder / ("recuperar" if full else "perfiles")
    doc = read(target / "resultado.json")
    assert doc["probe"] == baseline["probe"]
    assert doc["cli"] == current["cli"] and doc["desktop"] == current["desktop"]
    assert doc["originals"] == baseline["originals"] and doc["workers"] == 2
    pair = doc["runs"]
    controls(pair)
    first, second = pair["cancelar"], pair["volver"]
    start, end = first["states"], second["states"]
    original = doc["originals"]
    assert [r["development_profile_id"] for r in start["inicio"]["session"]] == list(
        "AABBA"
    )
    assert end["reabrir"]["session"] == start["parar"]["session"]
    assert [r["development_profile_id"] for r in end["reabrir"]["session"]] == list(
        "AABBA" if full else "ABBA"
    )
    assert [r[1] for r in end["reabrir"]["queue"]] == [
        "Ajuste " + id_ for id_ in ("AABBA" if full else "ABBA")
    ]
    assert [r[0] for r in end["mixta-progress"] if r[2] == 5] == (
        [0, 1, 4, 3] if full else [0, 3, 2]
    )
    tiffs = {k: v["tiff"] for k, v in second["checks"].items()}
    if full:
        assert folder.name == "linux"
        record = read(target / "espacio.json")
        assert record["bytes"] == 12288 and record["errno"] == 28
        assert record["previous"] == original["02_DRV/01-azul.tiff"]
        assert record["remaining"] == ["01-azul.tiff"]
        assert "os error 28" in start["parar"]["queue"][0][-1]
        assert [r["status"] for r in end["reabrir"]["session"]] == ["error"] * 3 + [
            "pending"
        ] * 2
        outcome(start["parar"], "Cancelado", "0 TIFF · 3 errores · 2 pendientes")
        check_files(first, original, set(), None)
        check_mixed(end, 3)
        recipes = record["profiles"]
        assert not recipes["cancelar"]
        print(
            "Ubuntu · Se agotó el espacio de salida. Se conservaron las cinco filas y se recuperaron los cuatro TIFF sin residuos."
        )
    else:
        check_cancelled(pair, tiffs, original, True)
        recipes = read(target / "recetas.json")
        assert len(recipes["cancelar"]) == 1
        assert recipes["cancelar"].items() <= recipes["volver"].items()
    expected = {
        "01-azul_v002.tiff": -0.5,
        "03-ausente.tiff": 0.75,
        "04-ámbar.tiff": 0.75,
        "05-verde.tiff": -0.5,
    }
    check_files(second, original, set(expected), "ADOBE_DEFLATE")
    assert len(recipes["volver"]) == 4
    by_ev = {}
    for name, ev in expected.items():
        r = recipes["volver"][name + ".probraw.proof.json"]
        assert r["exposure_compensation"] == ev and r["output_space"] == "srgb"
        h = r["recipe_sha256"]
        assert len(bytes.fromhex(h)) == 32 and by_ev.setdefault(ev, h) == h
        assert (
            second["checks"][name]["pixels"]
            == baseline["runs"]["volver"]["checks"][name]["pixels"]
        )
    assert len(set(by_ev.values())) == 2
    return tiffs, by_ev


def check_values(folder, previous, current):
    q = folder / "cola"
    data = {p.stem: read(p) for p in q.glob("*.json")}
    assert len(data) == 11
    for mode in ("perfil", "manual"):
        check_direct(q, mode, data.pop(mode), current)
    originals = data["actual"]["originals"]
    assert len(set(originals.values())) == 6
    for name, item in data.items():
        assert item["originals"] == originals
        assert item["workers"] == (2 if name.startswith("cancelar") else 1)
        assert item["cli"] == current["cli"] == previous["cli"]
        if name.startswith("beta"):
            assert item["side"] == "python"
        else:
            prior = name.endswith("anterior")
            assert item["side"] == "rust"
            assert item["desktop"] == (previous if prior else current)["desktop"]
            assert item["probe"] == data["anterior" if prior else "actual"]["probe"]
    assert data["actual"]["probe"] != data["anterior"]["probe"]
    runs = {
        k: v["runs"]["directo"] for k, v in data.items() if not k.startswith("cancelar")
    }
    ref = runs["actual"]["states"]
    check_mixed(ref, 3)
    assert len(ref["mixta-progress"]) == 18 and len(ref["inicio"]["queue"]) == 5
    assert ref["mixta"]["queue"][0][5].startswith("cannot identify image file")
    assert (
        ref["mixta"]["queue"][1][5] == "Archivo no encontrado o extensión incompatible"
    )
    outputs = {"01-azul_v002.tiff", "03-ausente.tiff", "04-ámbar.tiff", "05-verde.tiff"}

    def hashes(key, field):
        return {k: v[field] for k, v in runs[key]["checks"].items()}

    compressed = hashes("actual", "tiff")
    simple = hashes("beta", "tiff")
    assert all(compressed[n] != simple[n] for n in outputs)
    for k in ("beta", "beta-simple", "anterior", "actual", "actual-simple"):
        states = runs[k]["states"]
        zip_mode = k in ("anterior", "actual")
        if k.endswith("-simple"):
            assert data[k]["compression_override"] == "none"
        check_files(
            runs[k], originals, outputs, "ADOBE_DEFLATE" if zip_mode else "NONE"
        )
        assert hashes(k, "tiff") == (compressed if zip_mode else simple)
        assert hashes(k, "pixels") == hashes("actual", "pixels")
        if k.startswith("actual"):
            check_mixed(states, 3)
        else:
            for step in ("mixta", "errores"):
                assert states[step]["global"][0] == "Completado: OK"
                assert states[step]["tasks"][-1][2:] == ["Completado", "OK"]
            assert states["invalida"]["tasks"] == states["errores"]["tasks"]
        assert states["mixta-progress"] == ref["mixta-progress"]
        for step in ("inicio", "mixta", "errores", "invalida", "reparada", "vacia"):
            for field in ("queue", "summary", "count", "prompts", "session"):
                assert states[step][field] == ref[step][field], (k, step, field)
    for k in ("sin-firma", "sin-firma-anterior"):
        check_files(runs[k], originals, set(), None)
        failure = runs[k]["states"]["mixta"]
        assert (
            len(failure["queue"]) == 5
            and sum("C2PA" in r[5] for r in failure["queue"]) == 3
        )
        if k == "sin-firma":
            outcome(failure, "Error", "0 TIFF · 5 errores")
        else:
            assert failure["tasks"][-1][2:] == ["Completado", "OK"]
    for k in ("cancelar", "cancelar-anterior"):
        check_cancelled(data[k]["runs"], compressed, originals, k == "cancelar")
    print(
        folder.name,
        "· cola, cancelación, reapertura y lotes comprobados. Cuatro TIFF idénticos sin compresión. Diferencias de ZIP, fechas y mensajes registradas.",
    )
    controls(data["cancelar"]["runs"])
    results, recipes = profiles(folder, current, data["cancelar"])
    if folder.name == "linux":
        assert profiles(folder, current, data["cancelar"], True) == (results, recipes)
    return originals, hashes("actual", "pixels"), recipes


def frames():
    for system, label, base in (
        ("windows", "Windows", ""),
        ("linux", "Ubuntu", "ubuntu/"),
    ):
        for size, shot in read(HERE / "results" / system / "visual.json").items():
            for key, pair in shot["windows"].items():
                yield (
                    label + " · Escritorio",
                    size,
                    key,
                    base + system + "/" + size + "/{}-" + key + ".png",
                    pair["python_sha256"],
                    pair["rust_sha256"],
                    pair["different_pixels"],
                )


def verify_keys(folder, keys):
    assert (
        keys["strict_exit"] == 1
        and keys["size"] == [1440, 900]
        and keys["scale"] == 1
        and keys["dpi"] == 96
    )
    assert (
        keys["screens"].keys()
        == keys["python"].keys()
        == keys["rust"].keys()
        == {"sesion", "ajustar", "cola"}
    )
    for name, info in keys["screens"].items():
        images = []
        for side in ("python", "rust"):
            stats = keys[side][name].copy()
            file = folder / "teclado" / (side + "-" + name + ".png")
            assert digest(file) == info[side] == stats.pop("png")
            assert stats == {"dialog": [535, 355, 350, 110], "title": "Info"}
            with Image.open(file) as img:
                assert img.format == "PNG" and list(img.size) == keys["size"]
                images.append(img.convert("RGB"))
        diff = ImageChops.difference(*images)
        r, g, b = diff.split()
        assert (
            sum(ImageChops.lighter(r, ImageChops.lighter(g, b)).histogram()[1:])
            == info["pixels"]
        )
        if name == "ajustar":
            assert list(diff.getbbox()) == info["bounds"] == [122, 154, 1436, 874]
            # The shorter empty caption is included in the full count.
            # Require every changed pixel in the centre to be in this label.
            areas = (
                (0, 285, (122, 176, 276, 210)),
                (285, 1066, (643, 158, 710, 169)),
                (1066, 1440, (0, 154, 370, 874)),
            )
            counts = []
            for x0, x1, bounds in areas:
                region = diff.crop((x0, 0, x1, 900))
                assert region.getbbox() == bounds
                r, g, b = region.split()
                counts.append(
                    sum(ImageChops.lighter(r, ImageChops.lighter(g, b)).histogram()[1:])
                )
            assert sum(counts) == info["pixels"] and counts[:2] == [2432, 351]
            assert counts[2] == {"deb1": 149730, "deb2": 149729}[folder.name]
            assert diff.crop((285, 180, 1066, 900)).getbbox() is None
        else:
            assert (
                info["pixels"] == 0
                and info["bounds"] is None
                and diff.getbbox() is None
            )
    print(
        "Ubuntu · Ctrl+R abre el mismo diálogo en las tres pestañas. La captura de Ajustar difiere en el explorador, en el aviso de selección y en el panel derecho."
    )


def verify_deb(root, package, archive, files):
    reports = []
    for name in ("deb1", "deb2"):
        folder = root / name
        data = read(folder / "result.json")
        assert (
            data["package"] == package["sha256"] and data["exercise"] == package["run"]
        )
        assert data["installed"]["query"] == "install ok installed 0.4.4~rust1 amd64"
        tree = data["installed"]["files"]
        assert len(tree) == 236 and len(data["installed"]["icons"]) == 8
        assert {
            k.removeprefix("/opt/probraw/"): v
            for k, v in tree.items()
            if k.startswith("/opt/probraw/")
        } == files
        for exe in ("probraw", "probraw-ui"):
            assert tree["/usr/bin/" + exe] == files[exe]
        assert (
            data["user_before"]
            == read(last.OLD / "results/linux/deb1/result.json")["user_before"]
        )
        assert data["user_after"] == {
            **data["user_before"],
            "resultado.tiff": package["run"]["editor"]["resultado.tiff"],
        }
        phases = ["--install", "--install", "--remove", "--install", "--purge"]
        for i, (kind, row) in enumerate(zip(phases, data["actions"], strict=True)):
            assert row["operation"] == kind and row["exit"] == 0 and not row["stderr"]
            assert row["user"] == data["user_after" if i else "user_before"]
        assert data["absent_after_purge"]
        assert data["keyboard"]["desktop"] == package["run"]["desktop"]
        verify_keys(folder, data["keyboard"])
        reports.append(data)
    assert reports[0]["installed"] == reports[1]["installed"]
    if archive:
        assert last.installed_files(archive) == tree
        last.modes(archive, files)
    print(
        "Ubuntu · Dos ciclos completos de dpkg con 236 archivos y enlaces en cada instalación. Se conserva la discrepancia de Ctrl+R."
    )


def validate(system, hashes, packages):
    folder = HERE / "results" / system
    old = OLD / "results" / system
    win = system == "windows"
    filename = "probraw-ui" + (".exe" if win else "")
    payload, ancestor = [manifest(d / "payload.sha256") for d in (folder, old)]
    assert ancestor.keys() == payload.keys() and {
        k for k in ancestor if ancestor[k] != payload[k]
    } == {filename}
    assert check(system, payload) == {
        **{k: [21, 13] for k in MANUALS},
        "LEEME.md": [2, 0],
    }
    records = read(folder / "packages.json")
    assert records.keys() == pkg.PACKAGES[system].keys()
    previous = next(iter(read(old / "packages.json").values()))["run"]
    current = {
        **previous,
        "manifest": digest(folder / "payload.sha256"),
        "desktop": payload[filename],
        "cli": payload["probraw" + (".exe" if win else "")],
    }
    assert len(payload) == current["files"] == (695 if win else 221)
    for kind, name in pkg.PACKAGES[system].items():
        assert records[kind] == {"sha256": hashes[name], "run": current}
        if packages and kind != "deb":
            pkg.prior.archive(RELEASE / name, payload)
    if win:
        from diseno.instalador import inspect

        installers = read(folder / "instalador.json")
        built = installers["original"]
        assert (
            built["installer"] == hashes[pkg.SETUP] and built["zip"] == hashes[pkg.WIN]
        )
        assert (
            built["files"] == len(payload) + 1
            and built["manifest"] == current["manifest"]
        )
        assert built["installer"] != installers["second"]["installer"]
        assert {**installers["second"], "installer": built["installer"]} == built
        if packages:
            assert (
                inspect(
                    RELEASE / pkg.WIN, RELEASE / pkg.SETUP, folder / "payload.sha256"
                )
                == built
            )
        print(
            "Windows · Bloque de datos del instalador reproducido desde el ZIP.",
            built["bytes"],
            "bytes.",
        )
    if not win:
        files = {**payload, "SHA256SUMS": current["manifest"]}
        if packages:
            pkg.debian(RELEASE / pkg.DEB, files, folder / "control")
        verify_deb(
            folder, records["deb"], RELEASE / pkg.DEB if packages else None, files
        )
    lines = read(folder / "autonomia.json")
    baseline = read(old / "autonomia.json")
    assert lines == baseline
    assert (
        len(lines) == 21
        and sum("all 4 files matched byte for byte" in s for s in lines) == 10
    )
    assert (
        "Inspector: 5 reports matched, including valid and mismatched TIFF, navigation and read-only inputs"
        in lines
    )
    assert (
        "DNG reference TIFF matched: f6dc2b5b87ce65ad4c1d69b2e27f94ba716d0321f70c2a3758ed85cf2d169746"
        in lines
    )
    assert (
        "NEF reference TIFF matched: 8fda6121e46938ee5b71f464db286d7260f9ab06f7c8254ddc8acffebcb2df5d"
        in lines
    )
    assert "Native matches: 40/40 (20 successful, 20 expected errors)" in lines
    tests = read(folder / "escritorio.json")
    past = read(old / "escritorio.json")
    assert tests["clippy"] and tests["nef"] == past["nef"] and len(tests["nef"]) == 2
    added = {
        "session::queue::tests::monitor_counts_validation_errors_and_worker_failures_in_one_run",
        "session::queue::tests::monitor_never_reports_incomplete_or_repeated_rows_as_a_success",
        "session::queue::tests::monitor_includes_rejected_inputs_when_cancelled_before_start",
    }
    assert set(tests["normal"]) == set(past["normal"]) | added
    assert len(set(tests["normal"])) == len(tests["normal"]) == (161 if win else 163)
    assert set(tests["normal"]).isdisjoint(tests["nef"])
    earliest = next(
        iter(read(RUST / "informes_qa/results" / system / "packages.json").values())
    )["run"]
    inputs = visor.selection(folder, earliest, current)
    if not win:
        visor.mouse(folder, earliest, current, inputs)
    markers.design(folder)
    previous_run.paired(folder, previous["desktop"], current["desktop"])
    return inputs, check_values(folder, previous, current)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packages", action="store_true")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    sources()
    assert (HERE / "cobertura.html").read_text("utf8") == dashboard.render()
    assert (HERE / "comparar.html").read_text("utf8") == comparar.render()
    assert read(HERE / "results/visor.json") == {
        "results": [{"width": w, "count": 24, "pics": 96} for w in (1440, 390)],
        "errors": [],
    }
    hashes = manifest(HERE / "paquetes.sha256")
    previous = manifest(OLD / "paquetes.sha256")
    assert hashes.keys() == previous.keys() and len(previous) == 10
    assert {k for k in hashes if hashes[k] != previous[k]} == {
        pkg.WIN,
        pkg.LINUX,
        pkg.DEB,
        pkg.SETUP,
        lab.HTML,
    }
    if args.packages:
        pkg.prior.receipts(RELEASE, hashes)
    windows, linux = (
        validate(os, hashes, args.packages) for os in ("windows", "linux")
    )
    assert windows == linux
    rows = list(frames())
    assert len(rows) == 96 and sum(not r[-1] for r in rows) == 16
    assert read(HERE / "results/panel.json") == [
        {
            "width": w,
            "counts": {
                "win": "1137 de 1306 entradas",
                "linux": "1146 de 1306 entradas",
                "diff": "9 de 1306 entradas",
                "all": "1306 de 1306 entradas",
            },
            "overflow": 0,
        }
        for w in (1440, 390)
    ]
    assert read(HERE / "results/navegador.json") == {
        "cases": [
            {"width": w, "height": h, "fit": 96, "real": 96, "exact": 16}
            for w, h in ((1440, 900), (390, 844))
        ],
        "errors": [],
    }
    if args.packages:
        lab.viewer.check(RELEASE / lab.HTML, rows)
        lab.check_gallery(RELEASE / lab.HTML, HERE / "results")
    print("Integridad verificada. 16 de 96 capturas completas idénticas.")
    if args.strict:
        print(
            "Pendientes de revisión los mensajes de lote, la compresión de la cola, las firmas y fechas, el restablecimiento de RAW, la ruta de la receta, los marcadores, las lecturas tras cambios rápidos, el retorno a TIFF, la selección de imágenes y las diferencias funcionales y visuales previas en Windows y Ubuntu."
        )
        return 1
    return 0


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O.")
    raise SystemExit(main())
