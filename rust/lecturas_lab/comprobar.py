"""Check Lab readings, sample selection, native distribution and strict direct comparisons."""

import argparse
import hashlib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
sys.path[:0] = [str(RUST), str(RUST.parent)]
from altura.revision import verify
from color_nef.revision import navigation
from configuracion.comprobar import signing
from distribucion import comprobar as history
from escala import pantallas
from escala.revision import check_steps
from lecturas_lab.resumen import render
from lecturas_lab.revision import readings
from motor_raw.comprobar import geometry as previous_geometry
from motor_raw.revision import tracks
from muestras_panel import comparar
from muestras_panel.comparar import read, records, viewer
from muestras_panel.zoom import check_gallery, verify_zoom
from navegacion.revision import exports
from panel_icc import galeria
from panel_icc.comprobar import verify_deb
from rendimiento.revision import checks as performance_checks

HTML = "ProbRAW-comparacion.html"
RELEASE = RUST / "target/lecturas-99iobxqb"
PREVIOUS = RUST / "motor_raw"
comparar.HERE = HERE
galeria.HERE = HERE


def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def origin():
    previous = PREVIOUS / "sources.json"
    assert (
        digest(previous)
        == "ef6e775593c2ac17075f28cae7b9b2d845d72ab8f1744744a8a1578099b885f9"
    )
    before, after = read(previous), read(HERE / "sources.json")
    assert set(after) == set(before) | {"rust/motor_raw/SHA256SUMS"}
    assert {k for k in before if before[k] != after[k]} == {
        "rust/desktop/src/editor/samples.rs",
        "rust/desktop/src/samples.inc",
        "rust/README.md",
        "rust/HANDOFF.md",
    }
    history.prior.receipts(RUST.parent, after)


def contracts(folder, run, prior, checks, win):
    tests = checks["contract"]
    assert len(set(tests["ok"])) == len(tests["ok"]) == 11
    assert "missing_raw_in_mtf_is_an_io_error_and_creates_no_output" in tests["ok"]
    assert not tests["failed"] and not tests["blas"]
    assert checks["nef"] == {
        "ok": ["real_nef_matches_reference_output_and_audit"],
        "failed": [],
        "blas": 0,
    }
    evidence = read(folder / "mtf.json")
    assert (
        evidence["package"]["cli"] == run["cli"]
        and evidence["previous"]["cli"] == prior["cli"]
    )
    compared = ["beta", "previous", "package"]
    if win:
        trial = evidence["cargo"]
        assert trial["cli"] == evidence["same_exe_new_libraries"]["cli"]
        assert all(
            c["exit"] == 125 and not c["stdout"] and not c["npz"]
            for c in trial["calls"]
        )
        compared.append("same_exe_new_libraries")
    else:
        compared.append("cargo")
    newline = "\r\n" if win else "\n"
    for version in compared:
        assert evidence[version]["calls"] == [
            {
                "input": name,
                "exit": 2,
                "stdout": "",
                "stderr": "ERROR: Fallo de decodificacion RAW con LibRaw/rawpy: b'Input/output error'"
                + newline,
                "npz": False,
            }
            for name in ("falta.NEF", "carpeta ausente/óptica.nef")
        ]
    print(
        folder.name,
        "· 11 contratos de consola y un NEF de resolución completa. Los dos RAW ausentes devuelven el código 2 sin crear archivos.",
    )


def lab_differences(lab):
    direct = lab["measurements"]
    assert set(direct) == {"five", "edited", "refreshed"}
    expected = []
    for phase in ("five", "edited", "refreshed"):
        pair = direct[phase]
        assert pair["summary"] == pair["native_summary"]
        if pair["message"] != pair["native_message"]:
            assert phase in ("edited", "refreshed")
            expected.append([phase, "message", pair["message"], pair["native_message"]])
        for i, (a, b) in enumerate(
            zip(pair["table"], pair["native_table"], strict=True)
        ):
            for j, (p, q) in enumerate(zip(a, b, strict=True)):
                if p != q:
                    assert phase == "edited" and j in (12, 13, 14)
                    expected.append([phase, "table", i, j, p, q])
    assert (
        direct["edited"]["native_table"]
        == direct["refreshed"]["native_table"]
        == direct["refreshed"]["table"]
    )
    assert direct["edited"]["native_message"] == direct["refreshed"]["native_message"]
    assert len(expected) == 17 and expected == lab["differences"]


def panel_delta(panels, size, key, p, q, win):
    a, b = [panels[k][size][key] for k in ("previous", "current")]
    for measure, ref in ((a, p), (b, q)):
        assert (
            measure["total"]
            == ref["total"]
            == sum(measure[k] for k in ("outside", "left_tabs", "right_workflow_tabs"))
        )
        assert measure["outside"] + measure["left_tabs"] == ref["outside"]
    assert a["outside"] == b["outside"] and a["signature"] == b["signature"]
    assert (
        a["left_tabs"] - b["left_tabs"]
        == ({"table": 111, "cards": 109} if win else {"table": 29, "cards": 24})[key]
    )
    assert a["right_workflow_tabs"] - b["right_workflow_tabs"] == (
        2 if not win and size in ("1800x1020", "1440x900") else 0
    )


def distribution(folder, hashes, packages, win):
    system = folder.name
    inventories = read(folder / "packages.json")
    assert inventories.keys() == history.PACKAGES[system].keys()
    run = next(iter(inventories.values()))["run"]
    assert run["manifest"] == digest(folder / "payload.sha256")
    payload = history.manifest(folder / "payload.sha256")
    assert len(payload) == run["files"] == (682 if win else 208)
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
        f"Standalone checks passed with {5 if win else 8} pinned libraries and 23 command switches",
    ]
    assert checks["camera"] == [
        f"{name} (5520, 8288, 3) all 4 files matched byte for byte"
        for name in ("nef", "nef-wb")
    ]
    success = checks["tests2"]
    assert not success["failed"] and not success["blas"]
    previous = PREVIOUS / "results" / system
    before = read(previous / "checks.json")
    added = [
        "editor::samples::tests::delete_uses_the_original_rows_and_keeps_the_order_and_groups",
        "editor::samples::tests::malformed_sample_selections_never_fall_back_to_a_single_row",
    ]
    assert success["ok"] == sorted(before["tests2"]["ok"] + added) and len(
        set(success["ok"])
    ) == (125 if win else 126)
    cli = checks["unit_cli"]
    assert cli == before["unit_cli"] and not cli["failed"] and not cli["blas"]
    assert len(set(cli["ok"])) == (48 if win else 47)
    for filename in ["camera.json", "lineal.json"] + (
        ["cache.json", "integridad.json"] if win else []
    ):
        previous_result = read(previous / filename)
        assert {**previous_result, "cli": run["cli"]} == read(folder / filename)
    prior = next(iter(read(previous / "packages.json").values()))["run"]
    contracts(folder, run, prior, checks, win)
    readings(folder / "lab", run)
    reference = next(
        iter(read(RUST / "panel_icc/results" / system / "packages.json").values())
    )["run"]
    tracks(folder, run, reference)
    older = history.manifest(previous / "payload.sha256")
    assert set(payload) == set(older)
    assert {name for name in older if payload[name] != older[name]} == {
        "probraw-ui" + ext,
    } | ({"probraw" + ext} if win else set())
    sample = read(folder / "panel.json")
    assert sample["desktop"] == run["desktop"] and sample["cli"] == run["cli"]
    verified = read(previous / "panel.json")
    assert sample["screens"] == verified["screens"] and len(sample["screens"]) == 8
    delta = read(folder / "panel_delta.json")
    assert (
        delta.keys() == sample["captures"].keys() == verified["captures"].keys()
        and len(delta) == 16
    )
    for name, row in delta.items():
        assert (
            row["current"] == sample["captures"][name]
            and row["previous"] == verified["captures"][name]
        )
        assert row["left"] == 0
        assert (
            bool(row["changed"])
            == bool(row["rows"])
            == (row["previous"] != row["current"])
        )
    for record in (folder / "tiempos").rglob("python-*.json"):
        assert digest(record) == digest(previous / record.relative_to(folder))
    if win:
        assert payload["native/raw_color/raw_r.dll"] == (
            "a3fd9dbe6a86d4e069e897026242b8e1abb5636d7ba651612a9631c92022053d"
        )
        assert payload["native/raw_color/vcomp140.dll"] == (
            "55aba23cdcd6484fbb06f4155b8ca75adfce7a881f10afd0c49457165e677164"
        )
    if not win:
        installs = []
        for name in ("deb1", "deb2"):
            verify_deb(folder / name, RELEASE / history.DEB if packages else None)
            installs.append(read(folder / name / "result.json"))
        assert installs[0].pop("keyboard") != installs[1].pop("keyboard")
        assert installs[0] == installs[1]
    return run


def geometry(folder, win, run):
    # Check the old baseline under its original conditions first. Keep all
    # current pixel counts and compare mismatches by location and RGB.
    prior = PREVIOUS / "results" / folder.name
    print(f"{folder.name} · Revisión de las mediciones anteriores del panel ICC")
    prior_release = next(iter(read(prior / "packages.json").values()))["run"]
    previous_geometry(prior, win, prior_release)
    assert read(prior / "anterior.json") == read(folder / "anterior.json")
    assert digest(HERE / "panel.html") == digest(PREVIOUS / "panel.html")
    expected = read(prior / "visual.json")
    current = read(folder / "visual.json")
    measured = read(folder / "zonas.json")
    assert current.keys() == expected.keys() == measured.keys()
    for size, layout in current.items():
        old = expected[size]
        for key in ("requested", "python", "native", "differences", "rgb"):
            assert layout[key] == old[key]
        if "compact" in old:
            small = layout["compact"]
            assert small["images"].keys() == old["compact"]["images"].keys()
            for key in ("native", "requested", "reference", "signals"):
                assert small[key] == old["compact"][key]
        lab = layout["lab"]
        assert lab["actions"] and lab["decode"] and lab["after_reference_refresh"]
        lab_differences(lab)
        assert lab["catalogue"] == old["lab"]["catalogue"]
        assert (
            len(layout["windows"]) == 12
            and layout["windows"].keys() == measured[size].keys()
        )
        for k, v in layout["windows"].items():
            assert v["size"] == list(map(int, size.split("x")))
            m = measured[size][k]
            assert v["different_pixels"] == m["count"] and not m["viewer"]
            assert (m["count"] == 0) == (k in ("0", "2"))
            if k in ("5", "7", "curve"):
                assert m["outside_bar"] == 0
                if not size.startswith("1280x"):
                    assert m["outside_zoom"] == 0
    print(
        folder.name,
        "· Versión actual con 8/48 ventanas idénticas y 9 donde solo cambia el zoom.",
    )

    panels = read(folder / "panels.json")
    changes = read(folder / "cambios.json")
    assert changes.keys() == current.keys()
    for size, pages in changes.items():
        assert pages.keys() == current[size]["windows"].keys()
        for key, row in pages.items():
            a, b = [screen[size]["windows"][key] for screen in (expected, current)]
            assert (
                row["previous"] == a["rust_sha256"]
                and row["current"] == b["rust_sha256"]
            )
            assert row["same_reference"] == (a["python_sha256"] == b["python_sha256"])
            assert 0 <= row["outside_right"] <= row["pixels"]
            assert (row["pixels"] == 0) == (row["previous"] == row["current"])
            p, q = row["beta_previous"], row["beta_current"]
            assert (
                p["total"] == a["different_pixels"]
                and q["total"] == b["different_pixels"]
            )
            if key in ("table", "cards"):
                panel_delta(panels, size, key, p, q, win)
                continue
            assert p["outside"] == q["outside"] and p["signature"] == q["signature"]
            if p != q:
                assert (
                    not win
                    and key in ("1", "3", "ab", "empty")
                    and not row["same_reference"]
                )
                assert abs(q["total"] - p["total"]) <= 10
    data = read(folder / "icc.json")
    original = read(prior / "icc.json")
    assert data["screens"] == original["screens"]
    assert data["cli"] == run["cli"] and data["desktop"] == run["desktop"]
    assert data["captures"].keys() == original["captures"].keys()
    assert read(prior / "referencia.json") == read(folder / "referencia.json")
    assert read(prior / "capturas.json").keys() == read(folder / "capturas.json").keys()
    print(
        folder.name,
        "· Se conserva la distribución ICC en once tamaños y el recorrido de 550 pasos.",
    )


def timing(folder, run):
    attempts = read(folder / "repeticiones.json")
    overlap = read(folder / "tiempos/aislada/rust-tarde.json")
    reference = read(folder / "tiempos/beta/python-tarde.json")
    assert len(attempts) == 4
    during = []
    for attempt in attempts:
        assert (
            attempt["originals"] == reference["originals"]
            and attempt["plan"] == reference["plan"]
        )
        assert attempt["desktop"] == run["desktop"] and attempt["cli"] == run["cli"]
        assert attempt["probe"] == overlap["probe"]
        row = attempt["states"]["tarde"]
        assert row["attempt"] >= 1050 and row["ready"] >= row["attempt"]
        assert row["guarded"] == row["loading"] and row["idle"] and row["enabled_end"]
        assert row["disabled"] == 0 and row["enabled"]
        assert (
            row["photo"] == row["marked"] == row["selected"] == row["strip"] == "B.tiff"
        )
        assert row["rgb"] == reference["states"]["tarde"]["rgb"]
        if "provisional" in row:
            assert row["first"] <= row["attempt"] and row["guarded_first"]
            if row["loading"]:
                during.append(attempt)
    assert during and during[0] == overlap
    assert any(not attempt["states"]["tarde"]["loading"] for attempt in attempts)
    print("Ubuntu · Cuatro selecciones tardías correctas.")


def inspect_direct(folder, win, run):
    old = PREVIOUS / "results" / folder.name
    previous = read(old / "actual.json")
    now = read(folder / "actual.json")
    report = read(folder / "diferencias.json")
    baseline = read(old / "diferencias.json")
    assert len(previous) == len(now) == 91 and previous.keys() == now.keys()
    assert (
        report["previous_cli"] == baseline["cli"]
        and report["cli"] == run["cli"]
        and (report["cli"] != baseline["cli"]) == win
    )
    assert (
        report["inputs"] == baseline["inputs"]
        and report["charts"] == baseline["charts"]
    )
    assert report["differences"].keys() == baseline["differences"].keys()
    diff = report["differences"]["ext-tune"]
    assert diff["stdout"] == diff["policy.json"]
    expected = {
        ".recommended_policy." + k
        for k in (
            "native_threads",
            "opencv_threads",
            "batch_native_threads",
            "batch_worker_cap",
        )
    }
    expected.update({".active_policy.mode", ".active_policy.interactive_worker_cap"})
    if not win:
        expected.add(".hardware.available_memory_bytes")
    assert set(diff["stdout"]) == expected
    assert {k for k, v in now.items() if v["python"] != v["rust"]} == report[
        "differences"
    ].keys()
    for name, pair in now.items():
        ref, rust = pair["python"], pair["rust"]
        assert rust["status"] == ref["status"] == previous[name]["rust"]["status"]
        assert (
            ref["stderr"] == rust["stderr"]
            and not ref["changed"]
            and not rust["changed"]
        )
        for file, value in rust["outputs"].items():
            if file.endswith((".tiff", ".png", ".icm")):
                assert (
                    value
                    == ref["outputs"][file]
                    == previous[name]["rust"]["outputs"][file]
                )
    print(
        folder.name,
        f"· {91 - len(report['differences'])}/91 comparaciones de consola exactas. Coinciden los 91 códigos y las salidas de error.",
    )
    return len(report["differences"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packages", action="store_true")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    for folder in (
        HERE,
        PREVIOUS,
        RUST / "panel_icc",
        RUST / "rendimiento",
        RUST / "muestras_panel",
        RUST / "color_nef",
        RUST / "reducida",
        RUST / "incrustada",
        RUST / "navegacion",
        RUST / "escala",
        RUST / "seleccion",
        RUST / "barra",
        RUST / "altura",
        RUST / "panel_mtf",
        RUST / "estado",
    ):
        history.prior.receipts(folder, history.manifest(folder / "SHA256SUMS"))
    origin()
    assert (HERE / "lecturas.html").read_bytes() == render().encode("utf-8")
    hashes = history.manifest(HERE / "paquetes.sha256")
    assert set(hashes) == {
        history.WIN,
        history.SETUP,
        history.LINUX,
        history.DEB,
        HTML,
        pantallas.HTML,
        galeria.GALLERY,
    }
    if args.packages:
        history.prior.receipts(RELEASE, hashes)
    differences = 0
    for system in ("windows", "linux"):
        folder = HERE / "results" / system
        win = system == "windows"
        run = distribution(folder, hashes, args.packages, win)
        geometry(folder, win, run)
        if not win:
            timing(folder, run)
        performance_checks(folder, run)
        verify_zoom(folder)
        navigation(folder, run)
        exports(folder, run)
        verify(folder, run, win)
        scale = read(folder / "visor.json")
        assert scale["desktop"] == run["desktop"] and scale["cli"] == run["cli"]
        assert check_steps(scale) == (8683773 if win else 8791073)
        print(
            f"{system} · El visor supera 33 mediciones de tamaño real con TIFF y DNG."
        )
        delta = inspect_direct(folder, win, run)
        assert delta == (5 if win else 4)
        differences += delta
    rows = list(records())
    assert len(rows) == 362
    assert sum(not row[-1] for row in rows if " · Imagen · " in row[0]) == 118
    assert sum(not row[-1] for row in rows if "Escritorio" in row[0]) == 16
    assert sum(not row[-1] for row in rows if "Cartas" in row[0]) == 26
    if args.packages:
        galeria.render(RELEASE / galeria.GALLERY)
        viewer.check(RELEASE / HTML, rows)
        check_gallery(RELEASE / HTML, HERE / "results")
        pantallas.HERE = HERE
        pantallas.render(RELEASE / pantallas.HTML)
    print(
        "Coinciden 16 de 96 ventanas a igual tamaño y 26 de 26 superposiciones de cartas. Se midieron también las 120 vistas y 120 ventanas de selección."
    )
    if args.strict and (differences or any(row[-1] for row in rows)):
        print(
            "Pendientes de revisión las diferencias funcionales y visuales y las pruebas sin completar en Windows y Linux."
        )
        return 1
    return 0


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar Python sin -O.")
    raise SystemExit(main())
