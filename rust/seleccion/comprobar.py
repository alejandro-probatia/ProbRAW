"""Check rapid selection, saved rasters, reports, controls, packages and open discrepancies."""

import argparse
import hashlib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
sys.path[:0] = [str(RUST), str(RUST.parent)]
from aumento import comprobar as earlier
from configuracion.comprobar import signing
from distribucion import comprobar as history
from encuadre.comprobar import inspect_exports, inspect_geometry
from instalacion import comprobar as installation
from seleccion.comparar import HTML, RELEASE, read, records, viewer


def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def origin():
    previous = RUST / "encuadre/sources.json"
    assert (
        digest(previous)
        == "93856997a853ef1a592283630a12c1967b65518d5e6d945c1bfa6f4ef9031aad"
    )
    before = read(previous)
    after = read(HERE / "sources.json")
    assert set(after) == set(before) | {
        "rust/encuadre/SHA256SUMS",
        "rust/desktop/src/editor/selection.rs",
    }
    assert {k for k in before if before[k] != after[k]} == {
        "rust/HANDOFF.md",
        "rust/README.md",
        "rust/desktop/README.md",
        *(
            "rust/desktop/src/" + f
            for f in [
                "editor.rs",
                "editor/white.rs",
                "main.rs",
                "editor/batch/direct.rs",
                "tests.rs",
                "direct.inc",
                "widgets.cpp",
            ]
        ),
    }
    history.prior.receipts(RUST.parent, after)


def distribution(folder, hashes, packages, win):
    system = folder.name
    inventories = read(folder / "packages.json")
    assert inventories.keys() == history.PACKAGES[system].keys()
    run = next(iter(inventories.values()))["run"]
    assert run["manifest"] == digest(folder / "payload.sha256")
    payload = history.manifest(folder / "payload.sha256")
    assert len(payload) == run["files"] == (678 if win else 208)
    ext = ".exe" if win else ""
    assert payload["probraw" + ext] == run["cli"]
    assert payload["probraw-ui" + ext] == run["desktop"]
    assert not any(
        n.lower().endswith((".py", ".pyc", ".pyd", ".pem", ".key", ".nef"))
        for n in payload
    )
    assert run["version"] == {"exit": 0, "output": "probraw 0.4.4"}
    assert run["gamut"]["counts"] == run["gamut"]["expected"]
    assert all(run[k]["exit"] == 0 for k in ("help", "tools", "c2pa"))
    assert run["amaze"] == (
        {"status": "ok", "exit": 0} if win else {"status": "missing_gpl3", "exit": 2}
    )
    for kind, name in history.PACKAGES[system].items():
        assert inventories[kind] == {"sha256": hashes[name], "run": run}
        if packages:
            if kind == "deb":
                history.debian(
                    RELEASE / name,
                    {**payload, "SHA256SUMS": run["manifest"]},
                    folder / "control",
                )
            else:
                history.prior.archive(RELEASE / name, payload)
    if win and packages:
        installer = (RELEASE / history.SETUP).read_bytes()
        assert (
            installer.startswith(b"MZ")
            and b"Inno Setup Setup Data (6.7.0)" in installer
        )
    diagnostics = read(folder / "diagnostico.json")
    assert diagnostics["cli"] == run["cli"]
    for name in ("amaze", "c2pa"):
        check = diagnostics["check-" + name]
        assert check["python"]["exit"] == check["rust"]["exit"] == run[name]["exit"]
        assert check["equal"]["stderr"]
        if name == "amaze":
            assert (
                check["python"] == check["rust"]
                and check["rust"]["status"] == run[name]["status"]
            )
            assert all(check["equal"].values()) and not check["different"]
        else:
            assert check["different"] == ["module_path", "native_libraries"]
            assert not check["equal"]["file"] and not check["equal"]["stdout"]
            assert check["python"]["module"] == "__init__.py"
            assert check["rust"]["libraries"] == [check["rust"]["module"]]
    signing(folder, run)
    assert all(
        t["observed"]["remaining"] == 0
        for t in read(folder / "firmas.json")["tests"].values()
    )
    regression = read(folder / "regression.json")
    for kind in ("cli", "desktop"):
        assert regression[kind] == run[kind]
    tests = regression["tests"]
    assert len(tests) == 4 and all(test["exit"] == 0 for test in tests.values())
    assert (
        sum(
            "all 4 files matched byte for byte" in row
            for row in tests["rust/desktop/tests/verify.py"]["stdout"]
        )
        == 10
    )
    assert len(tests["rust/desktop/tests/sessions.py"]["stdout"]) == 6
    checks = read(folder / "checks.json")
    assert checks["clippy"] and checks["build"] == [
        "Native matches: 40/40 (20 successful, 20 expected errors)",
        f"Standalone checks passed with {3 if win else 8} pinned libraries and 23 command switches",
    ]
    assert checks["camera"] == [
        f"{name} (5520, 8288, 3) all 4 files matched byte for byte"
        for name in ("nef", "nef-wb")
    ]
    success = checks["tests2"]
    assert not success["failed"] and not success["blas"]
    previous = RUST / "encuadre/results" / system
    before = read(previous / "checks.json")["tests2"]["ok"]
    for suite in ("app", "chart"):
        assert not checks[suite]["failed"] and not checks[suite]["blas"]
        assert checks[suite]["ok"] == read(previous / "checks.json")[suite]["ok"]
    additions = {
        "editor::batch::direct::tests::direct_batch_uses_highlighted_controls_before_strip_timer_fires",
        "editor::tests::pending_selection_targets_new_sliders_before_loading_any_pixels",
        "editor::tests::replacing_a_raster_during_selection_does_not_inherit_pending_edits",
        "editor::tests::returning_before_decode_restores_the_original_controls_without_a_cross_file_undo",
        "editor::tests::selection_rejects_an_unrelated_raw_sidecar_without_changing_the_open_document",
    }
    assert success["ok"] == sorted(set(before) | additions)
    assert len(success["ok"]) == (105 if win else 106)
    assert (
        run["desktop"]
        != next(iter(read(previous / "packages.json").values()))["run"]["desktop"]
    )
    if not win:
        installation.METRICS = folder
        installs = []
        for name in ("deb1", "deb2"):
            installation.verify(
                folder / name, RELEASE / history.DEB if packages else None
            )
            installs.append(read(folder / name / "result.json"))
        assert installs[0].pop("keyboard") != installs[1].pop("keyboard")
        assert installs[0] == installs[1]
        for name in ("general", "teclado"):
            check = read(folder / (name + ".json"))
            assert (
                check["desktop"] == run["desktop"]
                and check["dpi"] == 96
                and check["scale"] == 1
            )
            if name == "teclado":
                assert check["python"] == check["rust"]
                assert set(check["screens"]) == {"sesion", "ajustar", "cola"}
            else:
                assert sum(len(v) for v in check["sizes"].values()) == 43
    return run


def inspect_inventory(folder, run, win):
    replay = read(folder / "replay.json")
    earlier_replay = read(RUST / "contratos/results" / folder.name / "resultado.json")
    assert replay == {**earlier_replay, "cli": run["cli"]}
    assert replay["replay"] == {"native": 40, "reference": 40, "fallback": 0, "wild": 0}
    assert replay["registry"] == 1306
    current = read(folder / "obligaciones.json")
    assert current == {
        "schema": "rust-anything/standing@1",
        "language": "python",
        "exit": 1,
        "uncovered": {
            "command": 10 if win else 11,
            "env": 26,
            "error-path": 227,
            "export": 803 if win else 804,
            "flag": 147,
        },
        "total": 1213 if win else 1215,
        "waived": 0,
        "attested": 0,
    }
    assert current["total"] == sum(current["uncovered"].values())
    column = 2 if win else 3
    table = (
        (RUST / "HANDOFF.md")
        .read_text(encoding="utf-8")
        .split("## Control automático", 1)[1]
    )
    mapping = {
        "Exportaciones": "export",
        "Rutas de error": "error-path",
        "Opciones": "flag",
        "Variables de entorno": "env",
        "Comandos": "command",
    }
    for title, key in mapping.items():
        row = next(
            line for line in table.splitlines() if line.startswith(f"| {title} |")
        )
        assert int(row.split("|")[column]) == current["uncovered"][key]
    row = next(line for line in table.splitlines() if line.startswith("| **Total** |"))
    assert int(row.split("|")[column].strip(" *").replace(".", "")) == current["total"]
    print(
        f"{folder.name} · Rust Anything, 40 de 40 casos nativos. Quedan {current['total']} entradas de 1306 sin cubrir."
    )
    return current["total"]


def differences(a, b, path=""):
    if isinstance(a, dict) and isinstance(b, dict) and a.keys() == b.keys():
        for key in sorted(a):
            yield from differences(a[key], b[key], path + "." + key)
    elif isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        for i, (x, y) in enumerate(zip(a, b, strict=True)):
            yield from differences(x, y, f"{path}[{i}]")
    elif a != b:
        yield path


def verify_screen(data, label):
    raw = data["screens"][label]
    replay = data["aligned"][label]
    assert raw["rust"] == replay["rust"]
    for row in (raw, replay):
        assert row["dimensions"] == [1440, 900]
        assert bool(row["pixels"]) == (row["bounds"] is not None)
        if row["pixels"]:
            x, y, r, b = row["bounds"]
            assert 0 <= x < r <= 1440 and 870 <= y < b <= 900
        else:
            assert row["python"] == row["rust"]
    entry = data["edits"][label]
    assert (entry["python"] != entry["rust"]) == bool(entry["fields"])
    assert set(entry["fields"]) <= {
        ".updated_at",
        *(f".outputs[{n}].rendered_at" for n in range(3)),
    }
    panel = data["panels"][label]
    assert panel["pixels"] == 0 and panel["python"] == panel["rust"]
    return (
        int(bool(raw["pixels"]))
        + int(bool(replay["pixels"]))
        + int(bool(entry["fields"]))
    )


def check_outputs(data, baseline):
    p, r = data["python"], data["rust"]
    assert p["issued"] == r["issued"]
    issued = [
        name
        for label, _, _ in data["steps"]
        for name in p["states"][label].get("report", {}).get("names", [])
    ]
    assert issued == p["issued"] and len(issued) == len(set(issued))
    assert (
        set(issued)
        == p["outputs"].keys()
        == r["outputs"].keys()
        == data["tiffs"].keys()
    )
    assert "01_Muestra.tiff" not in issued
    for label, state in p["states"].items():
        if "report" in state:
            report = state["report"]
            assert (
                report == r["states"][label]["report"]
                and len(bytes.fromhex(report["sha"])) == 32
                and report["bytes"] > 0
            )
    if not baseline:
        control = data["control"]
        assert control["outputs"] == r["outputs"] and control["issued"] == issued
    for name in issued:
        a, b = p["outputs"][name], r["outputs"][name]
        metric = data["tiffs"][name]
        assert (
            a["shape"]
            == b["shape"]
            == ([960, 1440, 3] if name.startswith("01_Muestra") else [102, 138, 3])
        )
        assert a["bits"] == b["bits"] == 16 and a["verify"] == b["verify"] == 0
        assert (a["sha"] == b["sha"]) == metric["equal"]
        assert (a["pixels"] == b["pixels"]) == (metric["count"] == 0)
        if not baseline:
            assert metric == {"count": 0, "max": 0, "equal": True}
            assert set(data["proof_fields"][name]) == {
                ".generated_at_utc",
                ".signature.signed_payload_sha256",
                ".signature.value",
            }
            assert set(differences(a, b)) == {".time", ".proof"}
    return len(issued)


def inspect_selection(folder, run, win):
    previous = RUST / "encuadre/results" / folder.name
    old = next(iter(read(previous / "packages.json").values()))["run"]
    samples = read(folder / "serie0.json")["python"]["source"]
    assert (
        len(samples) == 7
        and samples["01_Muestra.dng"]
        == "bc159b9abc53bcb3b5c69820087648e330376f92619494c0f8bace9f9ade93a1"
    )
    bad = [(4146805, 57189), (4146805, 57189), (42227, 6587)]
    expected = [
        bad,
        [(0, 0)] * 3,
        [(768160 if win else 766297, 1544), (3053, 119)],
        [*bad[:2], (0, 0), bad[-1], (0, 0)],
    ]
    past = set()
    for i, errors in enumerate(expected):
        baseline = read(folder / f"antes{i}.json")
        for key in ("cli", "desktop"):
            assert baseline[key] == old[key]
        past.add(baseline["probe"])
        assert (
            baseline["controller"]
            == "ff7948543065e4df761bc272082aa4330d99047668146e9a65ebcc7783dd1ffe"
        )
        assert baseline["reference"] == digest(HERE / "referencia.py")
        assert baseline["steps"] == read(folder / f"serie{i}.json")["steps"]
        assert baseline["python"]["source"] == baseline["rust"]["source"] == samples
        assert check_outputs(baseline, True) == len(errors)
        assert [(d["count"], d["max"]) for d in baseline["tiffs"].values()] == errors
    probes = set()
    total = actions = reports = files = direct = common = edits = 0
    observed = []
    for i, delay in enumerate((0, 0, 75, 75, 0, 140, 0, 500)):
        data = read(folder / f"serie{i}.json")
        assert data["desktop"] == run["desktop"] and data["cli"] == run["cli"]
        probes.add(data["probe"])
        assert data["controller"] == digest(HERE / "dialog.inc")
        assert data["reference"] == digest(HERE / "referencia.py")
        p, r, c = (data[k] for k in ("python", "rust", "control"))
        assert p["source"] == r["source"] == c["source"] == samples
        labels = [s[0] for s in data["steps"]]
        pauses = [
            v for _, events, _ in data["steps"] for verb, v in events if verb == "pause"
        ]
        assert pauses == [delay] * [0, 0, 2, 3, 0, 2, 0, 2][i]
        assert len(set(labels)) == len(labels) == [7, 7, 8, 8, 8, 7, 8, 7][i]
        assert (
            set(labels)
            == p["states"].keys()
            == r["states"].keys()
            == c["states"].keys()
        )
        for key in (
            "photos",
            "panels",
            "screens",
            "aligned",
            "changes",
            "edits",
            "elapsed",
        ):
            assert set(data[key]) == set(labels)
        files += check_outputs(data, False)
        for label, events, _ in data["steps"]:
            total += 1
            actions += len(events)
            a, b, ctrl = (side["states"][label] for side in (p, r, c))
            assert not b["prompts"]
            assert (
                len(a["events"])
                == len(b["events"])
                == len(ctrl["events"])
                == len(events)
            )
            reports += int("report" in b)
            fields = list(differences(a, b))
            assert sorted(fields) == sorted(data["changes"][label])
            for seq, event in enumerate(b["events"]):
                if event != a["events"][seq]:
                    observed.append((i, label, seq))
            for state in (a, ctrl):
                assert set(differences(state, b)) <= {
                    f".events[{j}].{key}"
                    for j in range(len(events))
                    for key in ("message", "switching")
                }
            photo = data["photos"][label]
            assert photo["pixels"] == 0 and photo["python"] == photo["rust"]
            verify_screen(data, label)
            t1, t2, t3 = data["elapsed"][label]
            assert bool(data["screens"][label]["pixels"]) == (t1 != t2)
            assert (
                bool(data["aligned"][label]["pixels"])
                == (t2 != t3)
                == (win and i == 1 and label == "real")
            )
            direct += int(t1 != t2)
            common += int(t2 != t3)
            edits += int(bool(data["edits"][label]["fields"]))
        states = r["states"]
        sharp = {k: v["values"]["sharpen"] for k, v in states.items()}
        if i in (0, 5, 7):
            assert sharp["tiff"] == 0 and sharp["raw"] == sharp["final"] == 191
        elif i == 1:
            assert (sharp["primero"], sharp["segundo"], sharp["final"]) == (
                185,
                139,
                143,
            )
        elif i in (2, 4):
            assert sharp["convertir"] == 67 and sharp["final"] == 79
        else:
            assert len(states["ambas"]["selected"]) == 2 and sharp["ambas"] == 191
            assert (
                len(states["resultados"]["selected"]) == 2 and sharp["resultados"] == 0
            )
    assert (
        len(probes) == len(past) == 1
        and probes.isdisjoint(past)
        and run["desktop"] not in probes
    )
    assert (total, actions, reports, files) == (60, 117, 22, 26)
    assert (direct, common, edits) == (52, int(win), 51)
    assert observed == (
        [
            (3, "ambas", 3),
            (5, "tiff", 2),
            (5, "raw", 2),
            (6, "ambas", 2),
            (7, "tiff", 1),
            (7, "tiff", 2),
        ]
        if win
        else []
    )
    print(
        f"{folder.name} · Selección. Antes cambiaban 8 de 13 TIFF. Ahora coinciden {files} TIFF, {reports} informes, {total} fotos y {total} paneles. {len(observed)} eventos difieren de {actions}."
    )
    return direct + common + edits + len(observed) + files


def inspect_viewports(folder, run):
    count = 0
    photos = 0
    for path in ("pausa", "doblepausa"):
        data = read(folder / (path + ".json"))
        assert data["cli"] == run["cli"] and data["desktop"] == run["desktop"]
        assert data["controller"] == digest(RUST / "encuadre/dialog.inc")
        assert data["reference"] == digest(RUST / "encuadre/referencia.py")
        assert (
            data["steps"]
            == read(RUST / "encuadre/results" / folder.name / (path + ".json"))["steps"]
        )
        count += inspect_exports(data)
        for side in ("python", "rust", "control"):
            inspect_geometry(data[side]["states"], path == "doblepausa")
        pictures = read(folder / (path + "-visor.json"))
        assert len(pictures) == (32 if path == "doblepausa" else 23)
        photos += len(pictures)
        for item in pictures.values():
            assert (
                item["pixels"] == item["maximum"] == 0
                and item["python"] == item["rust"]
            )
        for label, _, _ in data["steps"]:
            count += verify_screen(data, label)
            a, b, c = (data[k]["states"][label] for k in ("python", "rust", "control"))
            assert sorted(data["changes"][label]) == sorted(differences(a, b))
            for side in (a, c):
                fields = set(differences(side, b))
                assert fields <= {".message"}
                count += int(bool(fields))
    print(
        f"{folder.name} · Encuadre y A/B. Coinciden {photos} fotografías, 41 paneles, 4 TIFF y 4 informes."
    )
    return count


def inspect_viewer(folder, run, series):
    data = read(folder / (series + ".json"))
    prev = read(RUST / "aumento/results/linux/pantalla.json")
    prior = next(iter(read(RUST / "aumento/results/linux/packages.json").values()))[
        "run"
    ]
    for record, expected in [(prev, prior), (data, run)]:
        assert (
            record["desktop"] == expected["desktop"]
            and record["scale"] == 1
            and record["dpi"] == 96
        )
        assert record["size"] == [1440, 900] and record["input"] == digest(
            RUST.parent / "testdata/charts/synthetic_colorchecker.tiff"
        )
        assert record["profile"] == read(folder / "general.json")["profile"]
        assert list(record["screens"]) == [
            "carta",
            "tecla",
            "rueda",
            "arrastre",
            "espacio",
            "real",
            "menos",
            "rejilla",
            "rejilla_ab",
            "rueda_ab",
            "resultado",
        ]
        assert len({f["png"] for f in record["python"].values()}) == 11
        for key, row in record["screens"].items():
            for side in ("python", "rust"):
                assert row[side] == record[side][key]["png"]
    assert sum(row["pixels"] > 0 for row in prev["screens"].values()) == 10
    assert not data["screens"]["carta"]["pixels"]
    diff = 0
    for row in data["screens"].values():
        if row["pixels"]:
            # Bounds describe the FULL window diff. The reader rechecks each RGB
            # pair in the HTML, including the timer. No masking or normalization.
            x, y, r, b = row["bounds"]
            assert 1378 <= x < r <= 1393 and 885 <= y < b <= 895
            diff += 1
        else:
            assert row["bounds"] is None and row["python"] == row["rust"]
    print(
        f"Ubuntu X11 · {series}, {diff} ventanas distintas de 11. Se conserva la barra inferior completa."
    )
    return diff


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packages", action="store_true")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    for folder in (
        HERE,
        RUST / "encuadre",
        RUST / "cobertura",
        RUST / "detalle",
        RUST / "gradacion",
        RUST / "blanco",
        RUST / "entradas",
        RUST / "aumento",
        RUST / "reinicio",
        RUST / "monitor",
        RUST / "explorador",
        RUST / "instalacion",
        RUST / "sesiones",
        RUST / "lectura",
        RUST / "configuracion",
        RUST / "distribucion",
        RUST / "imagenes",
        RUST / "muestras",
        RUST / "opciones",
        RUST / "perfiles",
        RUST / "interaccion",
        RUST / "mediciones",
        RUST / "plataformas",
    ):
        history.prior.receipts(folder, history.manifest(folder / "SHA256SUMS"))
    origin()
    hashes = history.manifest(HERE / "paquetes.sha256")
    assert set(hashes) == {history.WIN, history.SETUP, history.LINUX, history.DEB, HTML}
    if args.packages:
        history.prior.receipts(RELEASE, hashes)
    # The controls introduced with the zoom tests also apply to this release.
    count = 0
    for system in ("windows", "linux"):
        folder = HERE / "results" / system
        win = system == "windows"
        run = distribution(folder, hashes, args.packages, win)
        views = read(folder / "visual.json")
        assert set(views) == set(viewer.SIZES)
        for data in views.values():
            assert len(data["windows"]) == 12 and not data["differences"]
            assert not any(s["different_pixels"] for s in data["windows"].values())
        count += inspect_selection(folder, run, win)
        count += inspect_viewports(folder, run)
        if win:
            first, second = (
                read(folder / name) for name in ("normal.json", "reves.json")
            )
            probe = first["probe"]
            assert probe != run["desktop"] and len(bytes.fromhex(probe)) == 32
            count += earlier.check_trial(
                first, False, run["cli"], probe, missing_time=True
            )
            count += earlier.check_trial(
                second, True, run["cli"], probe, missing_time=True
            )
            for batch in (first, second):
                assert not any(row["pixels"] for row in batch["aligned"].values())
        else:
            count += earlier.inspect_folders(folder, run)
        if not win:
            count += inspect_viewer(folder, run, "pantalla")
        count += inspect_inventory(folder, run, win)
    rows = list(records())
    general = [
        r
        for r in rows
        if any(
            key in r[0] for key in (" · Escritorio", "X11 · Ctrl+R", "X11 · Aplicación")
        )
    ]
    assert len(general) == 118 and all(row[-1] == 0 for row in general)
    old = [r for r in rows if " · Versión anterior · " in r[0]]
    direct = [
        r
        for r in rows
        if " · Versión anterior · " not in r[0] and " con tiempo común · " not in r[0]
    ]
    control = [r for r in rows if " con tiempo común · " in r[0]]
    assert len(rows) == 1257
    for series, size, equal in [
        (old, 180, 74),
        (direct, 819, 623),
        (control, 258, 256),
    ]:
        assert len(series) == size and sum(not row[-1] for row in series) == equal
    if args.packages:
        viewer.check(RELEASE / HTML, rows)
    matched = sum(row[-1] == 0 for row in rows)
    assert matched == 953
    print(
        f"{matched} de {len(rows)} parejas con el mismo RGB. Incluye la compilación anterior y las repeticiones de control."
    )
    print(
        "Rust Anything mantiene entradas sin cobertura acreditada en ambas plataformas."
    )
    if args.strict:
        print(
            "Equivalencia estricta pendiente por la imagen tras rehacer, mensajes intermedios, fechas, firmas, tiempos, diagnóstico C2PA y discrepancias previas."
        )
    missing = {"windows", "linux", "macos"} - set(history.PACKAGES)
    if missing:
        print("Sin comprobación nativa en " + ", ".join(sorted(missing)))
    return int(args.strict and bool(count or missing))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar Python sin -O")
    sys.exit(main())
