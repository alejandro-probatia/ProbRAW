"""Verify the tone and grading trials, independent builds and recorded comparisons."""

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
from gradacion.comparar import HTML, RELEASE, read, records, viewer
from instalacion import comprobar as installation


def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def origin():
    previous = RUST / "blanco/sources.json"
    assert (
        digest(previous)
        == "3aa7f8fa59ff4a074e152fbbd993679b558cda98793c2ba4f448b8329ec5e7b1"
    )
    before = read(previous)
    after = read(HERE / "sources.json")
    assert set(after) == set(before) | {"rust/blanco/SHA256SUMS"}
    assert {k for k in before if before[k] != after[k]} == {
        "rust/HANDOFF.md",
        "rust/README.md",
        "rust/desktop/README.md",
        *(
            "rust/desktop/src/" + f
            for f in [
                "adjustments.rs",
                "direct.inc",
                "editor.rs",
                "editor/samples.rs",
                "editor/white.rs",
                "main.rs",
                "panels.h",
                "tests.rs",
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
    previous = RUST / "blanco/results" / system
    before = read(previous / "checks.json")["tests2"]["ok"]
    for suite in ("app", "chart"):
        assert not checks[suite]["failed"] and not checks[suite]["blas"]
        assert checks[suite]["ok"] == read(previous / "checks.json")[suite]["ok"]
    additions = {
        "adjustments::tests::grade_preserves_values_at_quantization_boundaries",
        "editor::tests::reset_grade_is_atomic_and_independent_from_tone_and_white",
    }
    assert success["ok"] == sorted(set(before) | additions)
    assert len(success["ok"]) == (94 if win else 95)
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


def inspect_precision(folder, win):
    baseline = read(folder / "precision_anterior.json")
    grades = read(folder / "precision.json")
    assert grades["source"] == digest(RUST / "desktop/src/adjustments.rs")
    assert grades["source"] != baseline["source"]
    assert grades["input"] == baseline["input"]
    assert grades["numpy"] == baseline["numpy"]
    assert grades["values"] == baseline["values"] == 393216
    assert (
        len(grades["cases"]) == 20
        and grades["cases"].keys() == baseline["cases"].keys()
    )
    assert baseline["cases"]["gradacion"]["16"]["changed"] == 342
    assert baseline["cases"]["todo"]["16"]["changed"] == (468 if win else 467)
    for name, row in grades["cases"].items():
        assert set(row) == {"f32", "8", "16"}
        for bits, test in row.items():
            assert (
                test["python"]
                == test["rust"]
                == baseline["cases"][name][bits]["python"]
            )
            assert test["changed"] == test["max"] == 0
    print(
        f"{folder.name} · 20 ajustes, 393.216 componentes por ensayo. Idénticos en coma flotante y a 8 y 16 bits."
    )


def inspect_balance(folder, run):
    doc = read(folder / "blanco.json")
    assert doc["desktop"] == run["desktop"] and doc["cli"] == run["cli"]
    a, b = doc["python"], doc["rust"]
    assert a["tiff"] == b["tiff"] and a["verification"] == b["verification"] == 0
    assert a["source"] == b["source"] and a["states"] == b["states"]
    assert len(doc["changes"]) == 21 and not any(doc["changes"].values())
    assert len(doc["panels"]) == 21 and not any(
        v["pixels"] for v in doc["panels"].values()
    )
    assert all(
        not v["pixels"] or v["bounds"][1] >= 870 for v in doc["screens"].values()
    )
    replay = doc["replay"]
    assert replay["outputs"] == b["outputs"]
    assert replay["report"] == b["states"]["exportar"]["report"]["sha256"]
    assert set(replay["screens"]) == set(replay["elapsed"]) == set(doc["changes"])
    for label, row in replay["screens"].items():
        assert row["rust"] == doc["screens"][label]["rust"]
        assert replay["elapsed"][label][1] == replay["elapsed"][label][2]
        assert not row["pixels"] and row["python"] == row["rust"]
    print(
        f"{folder.name} · 21 estados y paneles de balance de blancos idénticos. Control de tiempo común idéntico."
    )
    return int(a != b) + sum(bool(r["pixels"]) for r in doc["screens"].values())


def inspect_grades(folder, run, win):
    inspect_precision(folder, win)
    differences = inspect_balance(folder, run)
    old = read(folder / "anterior.json")
    prev = next(
        iter(read(RUST / "blanco/results" / folder.name / "packages.json").values())
    )["run"]
    assert old["desktop"] == prev["desktop"] and old["cli"] == prev["cli"]
    assert len(old["changes"]) == 23 and not old["rust"]["states"]["abrir"]["button"]
    assert [v["count"] for v in old["tiffs"].values()] == [
        55 if win else 57,
        171,
        1036799,
        171,
    ]
    d = read(folder / "final.json")
    assert d["desktop"] == run["desktop"] and d["cli"] == run["cli"]
    assert d["probe"] not in (run["desktop"], old["probe"])
    assert d["controller"] == digest(HERE / "dialog.inc")
    assert d["reference"] == digest(HERE / "referencia.py")
    py, rs, ctrl = d["python"], d["rust"], d["control"]
    assert (
        py["source"]
        == rs["source"]
        == ctrl["source"]
        == old["python"]["source"]
        == old["rust"]["source"]
    )
    assert len(py["source"]) == 7 and "01_Muestra.tiff" in py["source"]
    assert ctrl["states"] == py["states"] and ctrl["outputs"] == rs["outputs"]
    labels = [s[0] for s in d["steps"]]
    assert (
        len(labels) == len(set(labels)) == 24 and ["reposo", "wait", 9200] in d["steps"]
    )
    assert [s for s in d["steps"] if s[0] != "reposo"] == old["steps"]
    for field in ("screens", "panels", "aligned", "changes", "edits", "elapsed"):
        assert set(d[field]) == set(labels)
    for side in [py, rs]:
        states = side["states"]
        assert set(states) == set(labels)
        assert all(v["button"] and len(v["ranges"]) == 19 for v in states.values())
        assert states["abrir"]["expanded"]
        assert states["tecla"]["ranges"]["grade_midtones_hue"][0] == 144
        assert states["deshacer"]["ranges"] == states["tecla"]["ranges"]
        assert (
            states["rehacer"]["ranges"]
            == states["borrar"]["ranges"]
            == states["inicio"]["ranges"]
        )
        assert (
            states["rehacer"]["message"] == "Rehecho"
            and states["deshacer"]["message"] == "Deshecho"
        )
        assert states["gradacion"]["ranges"] == states["color"]["ranges"]
        assert (
            states["intensidad"]["ranges"]
            == states["reaplicar"]["ranges"]
            == states["volver"]["ranges"]
        )
        assert (
            states["guardarbase"]["ranges"]["vibrance"][0] == 35
            and states["guardarbase"]["ranges"]["saturation"][0] == -17
        )
        for key, v in states["limpiartono"]["ranges"].items():
            if key.startswith("grade_"):
                assert v == states["intensidad"]["ranges"][key]
                assert (
                    states["limpiarcolor"]["ranges"][key]
                    == states["inicio"]["ranges"][key]
                )
            elif key not in {"saturation", "vibrance"}:
                assert v[0] == (
                    1000 if key == "white_point" else 100 if key == "midtone" else 0
                )
        for label in ["guardarcolor", "guardarmezcla", "guardarbase", "final"]:
            assert states[label]["report"]["bytes"] > 0
    # Keep the reference defect visible. No threshold or mask is applied.
    pending = {"gradacion", "reposo"}
    assert {k: v for k, v in d["changes"].items() if v} == {
        l: [".frame"] for l in pending
    }
    assert {k for k, v in d["aligned"].items() if v["pixels"]} == pending
    for label in labels:
        a, b = py["states"][label], rs["states"][label]
        assert {k: v for k, v in a.items() if k != "frame"} == {
            k: v for k, v in b.items() if k != "frame"
        }
        assert a["size"] == b["size"] and a["zoom"] == b["zoom"]
        assert d["aligned"][label]["rust"] == d["screens"][label]["rust"]
        if label in pending:
            assert a["frame"] == py["states"]["rehacer"]["frame"] != b["frame"]
            assert (
                b["frame"]
                == py["states"]["guardarcolor"]["frame"]
                == rs["states"]["guardarcolor"]["frame"]
            )
            assert d["screens"][label]["pixels"] and d["aligned"][label]["pixels"]
        else:
            assert a["frame"] == b["frame"]
            v = d["screens"][label]
            assert not v["pixels"] or v["bounds"][1] >= 870
        assert not d["panels"][label]["pixels"]
        assert d["panels"][label]["python"] == d["panels"][label]["rust"]
        edit = d["edits"][label]
        assert set(edit["fields"]) <= {
            ".updated_at",
            *(f".outputs[{i}].rendered_at" for i in range(4)),
        }
        differences += int(edit["python"] != edit["rust"]) + int(
            d["screens"][label]["pixels"] > 0
        )
    names = [f"01_Muestra_v00{i}.tiff" for i in range(2, 6)]
    assert list(d["tiffs"]) == list(py["outputs"]) == list(rs["outputs"]) == names
    for name in names:
        a, b = py["outputs"][name], rs["outputs"][name]
        assert d["tiffs"][name] == {"count": 0, "max": 0, "equal": True}
        for key in ["sha", "pixels", "bits", "shape", "verify"]:
            assert a[key] == b[key] == old["python"]["outputs"][name][key]
        assert a["shape"] == [480, 720, 3] and a["bits"] == 16 and a["verify"] == 0
        assert set(d["proof_fields"][name]) <= {
            ".generated_at_utc",
            ".signature.signed_payload_sha256",
            ".signature.value",
        }
        differences += int(a["proof"] != b["proof"])
    assert rs["outputs"][names[1]]["sha"] == rs["outputs"][names[3]]["sha"]
    assert len({v["sha"] for v in rs["outputs"].values()}) == 3
    print(
        f"{folder.name} · 24 paneles y 19 controles idénticos. Cuatro TIFF y sus informes iguales. Las firmas se verifican y coinciden al fijar la fecha."
    )
    print(
        "Pendiente de revisión la actualización del visor tras rehacer, medida al aplicar el ajuste y tras la pausa."
    )
    return differences + len(pending)


def inspect_viewer(folder, run):
    data = read(folder / "pantalla.json")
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
        f"Ubuntu X11 · 11 ventanas del visor del paquete, {diff} diferencias en las cifras del tiempo de ajuste."
    )
    return diff


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packages", action="store_true")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    for folder in (
        HERE,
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
        count += inspect_grades(folder, run, win)
        count += earlier.inspect_folders(folder, run)
        if not win:
            count += inspect_viewer(folder, run)
        count += earlier.inventory_count(folder, win)
    rows = list(records())
    general = [
        r
        for r in rows
        if " · Carpetas" not in r[0]
        and "Visor y duración" not in r[0]
        and "color" not in r[0].lower()
    ]
    assert (
        len(rows) == 511
        and len(general) == 118
        and all(row[-1] == 0 for row in general)
    )
    if args.packages:
        viewer.check(RELEASE / HTML, rows)
    matched = sum(row[-1] == 0 for row in rows)
    assert matched == 405
    print(
        f"{matched} de {len(rows)} parejas con el mismo RGB. 270 de color, 72 de escritorio, 57 de X11 y 112 de navegación con sus controles."
    )
    print(
        "Rust Anything mantiene entradas sin cobertura acreditada en ambas plataformas."
    )
    if args.strict:
        print(
            "Equivalencia estricta pendiente por la imagen tras rehacer, fechas, firmas, tiempos, diagnóstico C2PA y discrepancias previas."
        )
    missing = {"windows", "linux", "macos"} - set(history.PACKAGES)
    if missing:
        print("Sin comprobación nativa en " + ", ".join(sorted(missing)))
    return int(args.strict and bool(count or missing))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar Python sin -O")
    sys.exit(main())
