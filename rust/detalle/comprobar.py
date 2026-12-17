"""Verify the detail controls, spatial filters, independent builds and recorded comparisons."""

import argparse
import hashlib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
sys.path[:0] = [str(RUST), str(RUST.parent)]
from aumento import comprobar as earlier
from configuracion.comprobar import signing
from detalle.comparar import HTML, RELEASE, read, records, viewer
from distribucion import comprobar as history
from gradacion.comprobar import inspect_balance
from instalacion import comprobar as installation


def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def origin():
    previous = RUST / "gradacion/sources.json"
    assert (
        digest(previous)
        == "85fc8d25467cf7d53ac613a5d4a5fcf944cd0bfe5593c0108d682c6a28702b84"
    )
    before = read(previous)
    after = read(HERE / "sources.json")
    assert set(after) == set(before) | {
        "rust/gradacion/SHA256SUMS",
        "rust/desktop/src/adjustments/detail.rs",
    }
    assert {k for k in before if before[k] != after[k]} == {
        "rust/HANDOFF.md",
        "rust/README.md",
        "rust/desktop/README.md",
        *(
            "rust/desktop/src/" + f
            for f in [
                "adjustments.rs",
                "preferences.inc",
                "editor.rs",
                "photo/queue.rs",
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
    previous = RUST / "gradacion/results" / system
    before = read(previous / "checks.json")["tests2"]["ok"]
    for suite in ("app", "chart"):
        assert not checks[suite]["failed"] and not checks[suite]["blas"]
        assert checks[suite]["ok"] == read(previous / "checks.json")[suite]["ok"]
    additions = {
        "adjustments::detail::tests::corrects_red_and_blue_with_separate_bilinear_weights",
        "adjustments::detail::tests::odd_width_follows_the_reference_at_both_borders",
        "editor::tests::detail_gesture_is_one_undo_step_and_reset_preserves_colour",
    }
    assert success["ok"] == sorted(set(before) | additions)
    assert len(success["ok"]) == (97 if win else 98)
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


LIMITS = {
    "sharpen": (0, 300),
    "radius": (1, 80),
    "noise_luma": (0, 100),
    "noise_color": (0, 100),
    "ca_red": (-100, 100),
    "ca_blue": (-100, 100),
}


def inspect_precision(folder):
    old = read(folder / "precision_anterior.json")
    new = read(folder / "precision.json")
    path = RUST / "desktop/src"
    assert old["source"] == {
        "adjustments.rs": read(RUST / "gradacion/sources.json")[
            "rust/desktop/src/adjustments.rs"
        ]
    }
    assert new["source"] == {
        p.name: digest(p)
        for p in (path / "adjustments.rs", path / "adjustments/detail.rs")
    }
    for key in ["numpy", "opencv", "settings", "cpu"]:
        assert new[key] == old[key]
    assert len(new["settings"]) == 20
    assert (
        set(new["sizes"])
        == set(old["sizes"])
        == {"256x64", "257x59", "720x33", "23x15", "13x9", "7x7", "1x15", "13x1"}
    )
    for kind, n in [("lateral", 705), ("todo", 779)]:
        assert (
            sum(r["cases"][kind]["16"]["changed"] for r in old["sizes"].values()) == n
        )
    for size, data in new["sizes"].items():
        reference = old["sizes"][size]
        width, height = map(int, size.split("x"))
        assert data["input"] == reference["input"]
        assert data["values"] == reference["values"] == width * height * 3
        assert data["cases"].keys() == new["settings"].keys()
        for case, results in data["cases"].items():
            assert set(results) == {"f32", "8", "16"}
            for bits, row in results.items():
                assert (
                    row["python"]
                    == row["rust"]
                    == reference["cases"][case][bits]["python"]
                )
                assert row["changed"] == row["max"] == 0
    assert set(new["ranges"]) == {"9", "17", "25", "53", "64", "69", "720"}
    total = 0
    for width, data in new["ranges"].items():
        assert (
            data["values"] == int(width) * 8 * 3
            and data["controls"].keys() == LIMITS.keys()
        )
        for name, (lo, hi) in LIMITS.items():
            row = data["controls"][name]
            assert row["count"] == hi - lo + 1 and row["min"] == lo
            assert row["python"] == row["rust"] and row["changed"] == row["max"] == 0
            total += row["count"]
    assert total == 6895
    print(
        f"{folder.name} · 160 ensayos en tres precisiones y 6.895 posiciones de los controles coinciden."
    )


def detail_state(states, large):
    for name, state in states.items():
        assert state["button"] and state["ranges"].keys() == LIMITS.keys()
        for key, (lo, hi) in LIMITS.items():
            value, minimum, maximum, enabled = state["ranges"][key]
            assert enabled and (minimum, maximum) == (lo, hi) and lo <= value <= hi
        on, available, tip, persisted = state["precision"]
        assert available and tip and on == persisted
        assert state["recipe"][2]
        for value, enabled, desc, options in state["recipe"][:2]:
            assert (
                value == "off"
                and not enabled
                and desc
                and options == ["off", "mild", "medium", "strong"]
            )
        assert state["current"] == (
            "02_Azul.TIF" if name == "cambiar" else "01_Muestra.dng"
        )
    assert states["precision"]["precision"][0] and not states["ajustar"]["precision"][0]
    assert states["precision"]["zoom"] == states["inferior"]["zoom"]
    assert states["precision"]["message"].startswith("Vista exacta 1:1")
    assert states["enfoque"]["ranges"]["sharpen"][0] == 135
    assert states["enfoque"]["ranges"]["radius"][0] == 16
    assert states["borrar"]["ranges"] == states["guardarbase"]["ranges"]
    assert all(
        v[0] == (10 if k == "radius" else 0)
        for k, v in states["borrar"]["ranges"].items()
    )
    assert (
        states["deshacer"]["message"] == "Deshecho"
        and states["rehacer"]["message"] == "Rehecho"
    )
    if large:
        reduced = {"primero", "segundo", "soltar", "tercero", "cuarto", "liberar"}
        for label, state in states.items():
            assert state["size"] == ([720, 480] if label in reduced else [1440, 960])
            assert state["dragging"] == (label in (reduced - {"soltar", "liberar"}))
        for a, b, n in [("deshacer", "reposo", 185), ("rehacer", "exacto", 149)]:
            assert states[a]["ranges"] == states[b]["ranges"]
            assert states[a]["frame"] == states[b]["frame"]
            assert states[a]["ranges"]["sharpen"][0] == n
        assert (
            not states["primero"]["precision"][0] and states["tercero"]["precision"][0]
        )
    else:
        assert states["radio"]["ranges"]["radius"][0] == 17
        assert states["arrastre"]["dragging"] and not states["soltar"]["dragging"]
        assert states["rehacer"]["ranges"] == states["borrar"]["ranges"]
        for label in ["deshacer", "volver", "recuperar", "final"]:
            assert states[label]["ranges"] == states["guardartodo"]["ranges"]
        assert {k: v[0] for k, v in states["final"]["ranges"].items()} == {
            "sharpen": 135,
            "radius": 16,
            "noise_luma": 36,
            "noise_color": 28,
            "ca_red": 43,
            "ca_blue": -56,
        }


def inspect_detail(folder, run, win, large):
    old = read(folder / "anterior.json")
    prev = next(
        iter(read(RUST / "gradacion/results" / folder.name / "packages.json").values())
    )["run"]
    assert old["desktop"] == prev["desktop"] and old["cli"] == prev["cli"]
    assert not old["rust"]["states"]["precision"]["precision"][3]
    assert [v["count"] for v in old["tiffs"].values()] == (
        [196, 618, 12038, 0, 12038] if win else [198, 711, 11922, 0, 11922]
    )
    doc = read(folder / ("amplia.json" if large else "final.json"))
    assert doc["desktop"] == run["desktop"] and doc["cli"] == run["cli"]
    assert doc["probe"] not in (run["desktop"], old["probe"])
    assert doc["controller"] == digest(HERE / "dialog.inc")
    assert doc["reference"] == digest(HERE / "referencia.py")
    py, rs, ctrl = (doc[k] for k in ("python", "rust", "control"))
    assert py["source"] == rs["source"] == ctrl["source"] and len(py["source"]) == 7
    assert "01_Muestra.tiff" in py["source"]
    if large:
        assert (
            py["source"]["01_Muestra.dng"] != old["python"]["source"]["01_Muestra.dng"]
        )
        assert [s for s in doc["steps"] if s[1] == "wait"] == [
            ["reposo", "wait", 2450],
            ["exacto", "wait", 2450],
        ]
    else:
        assert py["source"] == old["python"]["source"] == old["rust"]["source"]
        assert doc["steps"] == old["steps"]
    labels = [s[0] for s in doc["steps"]]
    assert len(labels) == len(set(labels)) == (18 if large else 25)
    for table in ("aligned", "changes", "panels", "screens", "edits", "elapsed"):
        assert set(doc[table]) == set(labels)
    assert not any(doc["changes"].values())
    assert ctrl["states"] == py["states"] == rs["states"]
    assert set(py["states"]) == set(labels)
    assert ctrl["outputs"] == rs["outputs"]
    detail_state(rs["states"], large)
    exports = [l for l, step, _ in doc["steps"] if step == "export"]
    assert len(exports) == (2 if large else 5)
    assert all(rs["states"][label]["report"]["bytes"] > 0 for label in exports)
    differences = 0
    direct = 0
    for label in labels:
        a, b, shared = doc["elapsed"][label]
        assert shared == b
        for key in ["panels", "aligned"]:
            v = doc[key][label]
            assert v["pixels"] == 0 and v["python"] == v["rust"]
        row = doc["screens"][label]
        assert doc["aligned"][label]["rust"] == row["rust"]
        assert not row["pixels"] or row["bounds"][1] >= 870
        assert bool(row["pixels"]) == (a != b)
        edit = doc["edits"][label]
        assert set(edit["fields"]) <= {
            ".updated_at",
            *(f".outputs[{i}].rendered_at" for i in range(len(exports))),
        }
        differences += int(edit["python"] != edit["rust"]) + int(row["pixels"] > 0)
        direct += int(row["pixels"] == 0)
    names = [f"01_Muestra_v00{i + 2}.tiff" for i in range(len(exports))]
    assert list(doc["tiffs"]) == list(py["outputs"]) == list(rs["outputs"]) == names
    for name in names:
        a, b = py["outputs"][name], rs["outputs"][name]
        assert doc["tiffs"][name] == {"count": 0, "max": 0, "equal": True}
        for key in ["sha", "pixels", "bits", "shape", "verify"]:
            assert a[key] == b[key]
            if not large:
                assert a[key] == old["python"]["outputs"][name][key]
        assert a["shape"] == ([960, 1440, 3] if large else [480, 720, 3])
        assert a["bits"] == 16 and a["verify"] == 0
        assert set(doc["proof_fields"][name]) <= {
            ".generated_at_utc",
            ".signature.signed_payload_sha256",
            ".signature.value",
        }
        differences += int(a["proof"] != b["proof"])
    hashes = [v["sha"] for v in rs["outputs"].values()]
    assert len(set(hashes)) == (2 if large else 4)
    if not large:
        assert hashes[2] == hashes[4]
    print(
        f"{folder.name} · {len(labels)} estados y paneles de nitidez, {len(names)} TIFF e informes idénticos. {direct} ventanas idénticas directamente y {len(labels)} con la misma duración."
    )
    return differences


def inspect_grades(folder, run):
    old = read(RUST / "gradacion/results" / folder.name / "final.json")
    differences = 0
    d = read(folder / "gradacion.json")
    assert d["desktop"] == run["desktop"] and d["cli"] == run["cli"]
    assert d["probe"] not in (run["desktop"], old["probe"])
    assert d["controller"] == digest(RUST / "gradacion/dialog.inc")
    assert d["reference"] == digest(RUST / "gradacion/referencia.py")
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
    assert d["steps"] == old["steps"]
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
    for label, row in data["screens"].items():
        if row["pixels"]:
            # Bounds describe the FULL window diff. The reader rechecks each RGB
            # pair in the HTML, including the timer. No masking or normalization.
            x, y, r, b = row["bounds"]
            if series == "pantalla" and label in {"rejilla_ab", "rueda_ab"}:
                assert row["bounds"] == [6, 883, 1393, 896]
            else:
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
        inspect_precision(folder)
        for large in [False, True]:
            count += inspect_detail(folder, run, win, large)
        count += inspect_balance(folder, run)
        count += inspect_grades(folder, run)
        count += earlier.inspect_folders(folder, run)
        if not win:
            for series in ("pantalla", "repeticion"):
                count += inspect_viewer(folder, run, series)
        count += earlier.inventory_count(folder, win)
    rows = list(records())
    general = [
        r
        for r in rows
        if " · Carpetas" not in r[0]
        and "Visor y duración" not in r[0]
        and "color" not in r[0].lower()
        and "nitidez" not in r[0].lower()
    ]
    assert (
        len(rows) == 780
        and len(general) == 118
        and all(row[-1] == 0 for row in general)
    )
    if args.packages:
        viewer.check(RELEASE / HTML, rows)
    matched = sum(row[-1] == 0 for row in rows)
    assert matched == 603
    print(
        f"{matched} de {len(rows)} parejas con el mismo RGB. 258 de nitidez, 270 de color, 72 de escritorio, 68 de X11 y 112 de navegación con sus controles."
    )
    print(
        "Rust Anything mantiene entradas sin cobertura acreditada en ambas plataformas."
    )
    if args.strict:
        print(
            "Equivalencia estricta pendiente por la imagen tras rehacer, mensaje A/B, fechas, firmas, tiempos, diagnóstico C2PA y discrepancias previas."
        )
    missing = {"windows", "linux", "macos"} - set(history.PACKAGES)
    if missing:
        print("Sin comprobación nativa en " + ", ".join(sorted(missing)))
    return int(args.strict and bool(count or missing))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar Python sin -O")
    sys.exit(main())
