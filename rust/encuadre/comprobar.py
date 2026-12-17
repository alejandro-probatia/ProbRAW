"""Verify viewport rendering, export parity, packages and historical reference measurements."""

import argparse
import hashlib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
sys.path[:0] = [str(RUST), str(RUST.parent)]
from aumento import comprobar as earlier
from configuracion.comprobar import signing
from detalle.comprobar import inspect_detail, inspect_grades
from distribucion import comprobar as history
from encuadre.comparar import HTML, RELEASE, read, records, viewer
from gradacion.comprobar import inspect_balance
from instalacion import comprobar as installation


def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def origin():
    previous = RUST / "detalle/sources.json"
    assert (
        digest(previous)
        == "411957c449c5376e1f2982655ee3693cea3ffe5b45fe830ce5d46931497030c9"
    )
    before = read(previous)
    after = read(HERE / "sources.json")
    assert set(after) == set(before) | {
        "rust/detalle/SHA256SUMS",
        "rust/cobertura/SHA256SUMS",
    }
    assert {k for k in before if before[k] != after[k]} == {
        "rust/HANDOFF.md",
        "rust/README.md",
        "rust/desktop/README.md",
        *(
            "rust/desktop/src/" + f
            for f in [
                "editor.rs",
                "editor/tone_histogram.rs",
                "main.rs",
                "screen.rs",
                "tests.rs",
                "viewport.inc",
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
    previous = RUST / "detalle/results" / system
    before = read(previous / "checks.json")["tests2"]["ok"]
    for suite in ("app", "chart"):
        assert not checks[suite]["failed"] and not checks[suite]["blas"]
        assert checks[suite]["ok"] == read(previous / "checks.json")[suite]["ok"]
    additions = {
        "editor::tests::detail_is_applied_after_cropping_the_visible_raster",
        "editor::tests::viewport_changes_never_modify_the_sensor_or_survive_a_full_request",
        "screen::tests::original_raw_applies_the_recipe_before_the_display_transfer",
    }
    assert success["ok"] == sorted(set(before) | additions)
    assert len(success["ok"]) == (100 if win else 101)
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


def inspect_geometry(states, dual):
    assert states["real"]["zoom"] == "100%"
    assert states["real"]["size"] == [1440, 960]
    for label, state in states.items():
        assert not state["prompts"]
        if "solo" in state:
            assert "antes" not in state and "despues" not in state
            sides = ["solo"]
        else:
            assert dual
            sides = ["antes", "despues"]
        for side in sides:
            image = state[side]
            assert image["scale"] > 0 and min(image["size"]) > 0
            assert min(image["rect"][2:]) > 0
    if dual:
        assert states["lupa"]["zoom"] == states["arrastre"]["zoom"] == "115%"
        for label in ("arrastre", "soltar", "reposo", "reposofit"):
            assert states[label]["size"] == [1440, 960]
        for label in ("arrastrefit", "soltarfit"):
            assert states[label]["size"] == [720, 480]
        assert states["arrastre"]["ranges"]["sharpen"][0] == 160
        assert states["final"]["ranges"]["sharpen"][0] == 172
        assert states["izquierda"]["antes"]["rect"] != states["real"]["antes"]["rect"]
        assert (
            states["derecha"]["despues"]["rect"]
            != states["izquierda"]["despues"]["rect"]
        )
    else:
        for label, n in zip(
            ("primero", "segundo", "tercero", "cuarto"), (55, 185, 86, 149), strict=True
        ):
            state = states[label]
            assert state["dragging"] and state["size"] == [1440, 960]
            assert state["ranges"]["sharpen"][0] == n
        assert states["real"]["solo"]["rect"] != states["encuadre"]["solo"]["rect"]
        assert states["rueda"]["zoom"] == "115%"
        assert (
            not states["primero"]["precision"][0] and states["tercero"]["precision"][0]
        )
        # Red and blue are distinct undo operations.
        assert states["deshacer"]["ranges"] == {
            **states["cromatica"]["ranges"],
            "ca_blue": states["ruido"]["ranges"]["ca_blue"],
        }
        assert states["deshacer"]["ranges"]["ca_red"][0] == 43
        assert states["deshacer"]["ranges"]["ca_blue"][0] == 0
        assert (
            states["rehacer"]["ranges"]
            == states["cromatica"]["ranges"]
            == states["final"]["ranges"]
        )
        assert states["cambiar"]["current"] == "02_Azul.TIF"
        assert states["final"]["current"] == "01_Muestra.dng"


def inspect_exports(doc):
    py, rs, ctrl = (doc[k] for k in ("python", "rust", "control"))
    names = ["01_Muestra_v002.tiff", "01_Muestra_v003.tiff"]
    assert list(doc["tiffs"]) == list(py["outputs"]) == list(rs["outputs"]) == names
    assert rs["outputs"] == ctrl["outputs"]
    assert [s[0] for s in doc["steps"] if s[1] == "export"] == ["guardar", "final"]
    differences = 0
    for label, name in zip(("guardar", "final"), names, strict=True):
        report = rs["states"][label]["report"]
        assert (
            report == py["states"][label]["report"] == ctrl["states"][label]["report"]
        )
        assert report["bytes"] > 0 and len(bytes.fromhex(report["sha"])) == 32
        assert doc["tiffs"][name] == {"count": 0, "max": 0, "equal": True}
        a, b = py["outputs"][name], rs["outputs"][name]
        for key in ["sha", "pixels", "bits", "shape", "verify"]:
            assert a[key] == b[key]
        assert a["shape"] == [960, 1440, 3] and a["bits"] == 16 and a["verify"] == 0
        assert set(doc["proof_fields"][name]) == {
            ".generated_at_utc",
            ".signature.signed_payload_sha256",
            ".signature.value",
        }
        differences += int(a["proof"] != b["proof"])
    assert len({v["sha"] for v in rs["outputs"].values()}) == 1
    return differences


def inspect_views(folder, run, win):
    previous = next(
        iter(read(RUST / "detalle/results" / folder.name / "packages.json").values())
    )["run"]
    source = read(folder / "amplia.json")["python"]["source"]
    total = 0
    count = 0
    probes = set()
    for path in ("solo0", "dual0", "rapida", "pausa", "doble", "doblepausa"):
        old = path.endswith("0")
        dual = path.startswith("d")
        doc = read(folder / (path + ".json"))
        expected = previous if old else run
        assert doc["desktop"] == expected["desktop"] and doc["cli"] == expected["cli"]
        assert doc["probe"] != doc["desktop"]
        py, rs = doc["python"], doc["rust"]
        assert py["source"] == rs["source"] == source
        labels = [s[0] for s in doc["steps"]]
        assert (
            len(labels)
            == len(set(labels))
            == (18 if dual else 22 + int(path == "pausa"))
        )
        images = read(folder / (path + "-visor.json"))
        assert set(images) == {
            f"{k}-{side}"
            for k in labels
            for side in ("solo", "antes", "despues")
            if side in py["states"][k]
        }
        assert len(images) == (32 if dual else len(labels))
        for key, v in images.items():
            step, side = key.rsplit("-", 1)
            assert (
                v["dimensions"]
                == py["states"][step][side]["size"]
                == rs["states"][step][side]["size"]
            )
            assert (
                (v["pixels"] == 0)
                == (v["maximum"] == 0)
                == (v["bounds"] is None)
                == (v["python"] == v["rust"])
            )
        failures = {k for k, v in images.items() if v["pixels"]}
        if old:
            if dual:
                assert failures == {k for k in images if k.endswith("-antes")} | {
                    "arrastre-despues",
                    "soltar-despues",
                }
                assert max(v["maximum"] for v in images.values()) == 161
                assert (
                    max(v["maximum"] for k, v in images.items() if k.endswith("-antes"))
                    == 53
                )
            else:
                assert (
                    failures == {"cambiar-solo"}
                    and images["cambiar-solo"]["maximum"] == 109
                )
            continue
        assert not failures
        total += len(images)
        probes.add(doc["probe"])
        assert doc["controller"] == digest(HERE / "dialog.inc")
        assert doc["reference"] == digest(HERE / "referencia.py")
        ctrl = doc["control"]
        assert ctrl["source"] == source
        inspect_geometry(rs["states"], dual)
        count += inspect_exports(doc)
        for table in ("aligned", "changes", "panels", "screens", "edits", "elapsed"):
            assert set(doc[table]) == set(labels)
        for item in [py, rs, ctrl]:
            assert set(item["states"]) == set(labels)
        observed = {k: fields for k, fields in doc["changes"].items() if fields}
        if path == "doblepausa":
            assert observed == {"soltar": [".message"]}
        elif not win and path == "rapida":
            assert observed == {"real": [".frame"], "encuadre": [".frame"]}
        else:
            assert not observed
        count += len(observed)
        for label in labels:
            a, b, c = (d["states"][label] for d in [py, rs, ctrl])
            assert a.keys() == b.keys() == c.keys()
            assert sorted("." + k for k in a if a[k] != b[k]) == sorted(
                doc["changes"][label]
            )
            dif = {k for k in a if a[k] != c[k]}
            assert dif == (
                {"encuadre": {"frame"}, "ruido": {"message"}}.get(label, set())
                if not win and path == "rapida"
                else set()
            )
            edit = doc["edits"][label]
            assert set(edit["fields"]) <= {
                ".updated_at",
                ".outputs[0].rendered_at",
                ".outputs[1].rendered_at",
            }
            count += int(edit["rust"] != edit["python"])
            panel = doc["panels"][label]
            assert not panel["pixels"] and panel["python"] == panel["rust"]
            raw, shared = doc["screens"][label], doc["aligned"][label]
            assert raw["rust"] == shared["rust"]
            for row in [raw, shared]:
                assert row["dimensions"] == [1440, 900]
                assert not row["pixels"] or row["bounds"][1] >= 870
                count += int(bool(row["pixels"]))
            t1, t2, t3 = doc["elapsed"][label]
            assert (t1 != t2) == bool(raw["pixels"])
            assert (t2 != t3) == (win and label == "real")
            assert bool(shared["pixels"]) == (
                (t2 != t3) or b["message"] != c["message"]
            )
        direct = sum(not v["pixels"] for v in doc["screens"].values())
        same = sum(not v["pixels"] for v in doc["aligned"].values())
        print(
            f"{folder.name} · {path}, {len(images)} fotografías idénticas. Ventanas idénticas {direct}/{len(labels)} directas y {same}/{len(labels)} en control."
        )
    assert len(probes) == 1 and total == 109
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


def inspect_first_run(folder):
    # This additional Windows run kept the time placeholder during the replay.
    data, repeat = (read(folder / (n + ".json")) for n in ("carga", "normal"))
    for key in ("cli", "probe", "direct", "same_times", "reverse"):
        assert data[key] == repeat[key]
    p, r, c = (data[k] for k in ("python", "rust", "control"))
    assert p["states"] == r["states"] == c["states"]
    for key in ("results", "originals", "mtf"):
        assert p[key] == r[key] == c[key] == repeat["rust"][key]
    assert r["files"] == c["files"]
    assert len(p["states"]) == len(data["screens"]) == len(data["aligned"]) == 13
    for label, state in p["states"].items():
        other = repeat["python"]["states"][label]
        assert state.keys() == other.keys()
        assert {k for k in state if state[k] != other[k]} <= {"report_hash", "log_hash"}
        raw = data["screens"][label]
        replay = data["aligned"][label]
        assert raw == {k: replay[k] for k in raw}
        if label in {"grupo", "revelada", "cola"}:
            times = data["elapsed"][label]
            assert times["python"] == times["control"] == "Ultimo ajuste: -- ms"
            assert times["rust"].split()[-2].isdecimal()
            assert raw["pixels"] > 0 and raw["bounds"] == [1221, 881, 1398, 898]
        else:
            assert raw["pixels"] == 0 and raw["bounds"] is None
    return sum(bool(v["pixels"]) for v in data["screens"].values()) + sum(
        bool(fields) for fields in data["direct"].values()
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packages", action="store_true")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    for folder in (
        HERE,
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
        count += inspect_views(folder, run, win)
        for large in [False, True]:
            count += inspect_detail(folder, run, win, large)
        count += inspect_balance(folder, run)
        count += inspect_grades(folder, run)
        if win:
            first, second = (
                read(folder / name) for name in ("normal.json", "reves.json")
            )
            probe = first["probe"]
            assert probe != run["desktop"] and len(bytes.fromhex(probe)) == 32
            count += earlier.check_trial(first, False, run["cli"], probe)
            count += earlier.check_trial(
                second, True, run["cli"], probe, missing_time=True
            )
            for batch in (first, second):
                assert not any(row["pixels"] for row in batch["aligned"].values())
        else:
            count += earlier.inspect_folders(folder, run)
        if not win:
            count += inspect_viewer(folder, run, "pantalla")
        else:
            count += inspect_first_run(folder)
        count += inspect_inventory(folder, run, win)
    rows = list(records())
    general = [
        r
        for r in rows
        if " · Carpetas" not in r[0]
        and " · Encuadre" not in r[0]
        and "Visor y duración" not in r[0]
        and "color" not in r[0].lower()
        and "nitidez" not in r[0].lower()
    ]
    assert (
        len(rows) == 1607
        and len(general) == 118
        and all(row[-1] == 0 for row in general)
    )
    if args.packages:
        viewer.check(RELEASE / HTML, rows)
    matched = sum(row[-1] == 0 for row in rows)
    assert matched == 1250
    print(
        f"{matched} de {len(rows)} parejas con el mismo RGB. 812 de encuadre, 258 de nitidez, 270 de color, 72 de escritorio, 57 de X11 y 138 de navegación con sus controles."
    )
    print(
        "Rust Anything mantiene entradas sin cobertura acreditada en ambas plataformas."
    )
    if args.strict:
        print(
            "Equivalencia estricta pendiente por la imagen tras rehacer, mensajes, carga a escala real, fechas, firmas, tiempos, diagnóstico C2PA y discrepancias previas."
        )
    missing = {"windows", "linux", "macos"} - set(history.PACKAGES)
    if missing:
        print("Sin comprobación nativa en " + ", ".join(sorted(missing)))
    return int(args.strict and bool(count or missing))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar Python sin -O")
    sys.exit(main())
