"""Verify reduced RAW previews, full-resolution actions, exported files and offline Windows and Linux deliveries."""

import argparse
import hashlib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
sys.path[:0] = [str(RUST), str(RUST.parent)]
from altura.revision import verify
from barra.revision import geometry
from configuracion.comprobar import signing
from distribucion import comprobar as history
from escala import pantallas
from escala.revision import check_steps
from instalacion import comprobar as installation
from reducida.comparar import HTML, RELEASE, read, records, viewer
from navegacion.revision import exports
from reducida.revision import navigation


def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def origin():
    previous = RUST / "incrustada/sources.json"
    assert (
        digest(previous)
        == "5e66df3d8d0ebe7cdbec85c44b6394cc60988606f5e6a4f0340d5661bb25126b"
    )
    before, after = read(previous), read(HERE / "sources.json")
    assert set(after) == set(before) | {
        "rust/incrustada/SHA256SUMS",
    }
    assert {k for k in before if before[k] != after[k]} == {
        "rust/" + k
        for k in [
            "app/src/develop.rs",
            "app/src/libraw.rs",
            "app/src/params.cpp",
            "app/src/raw.rs",
            "desktop/src/edit_tools.inc",
            "desktop/src/editor.rs",
            "desktop/src/editor/mtf.rs",
            "desktop/src/editor/preview_png.rs",
            "desktop/src/editor/samples.rs",
            "desktop/src/editor/tone_histogram.rs",
            "desktop/src/main.rs",
            "desktop/src/mtf_tools.inc",
            "desktop/src/profile_controls.inc",
            "desktop/src/tests.rs",
            "desktop/src/widgets.cpp",
            "README.md",
            "HANDOFF.md",
        ]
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
    previous = RUST / "incrustada/results" / system
    before = read(previous / "checks.json")
    assert success["ok"] == sorted(
        before["tests2"]["ok"]
        + [
            "editor::tests::overview_cannot_supply_measurements_or_png_pixels",
            "editor::tests::released_overview_never_warms_a_full_size_cache_entry",
            "editor::tests::replacing_a_raw_between_overview_and_detail_keeps_the_live_document",
        ]
    )
    assert len(success["ok"]) == (122 if win else 123)
    cli = checks["unit_cli"]
    assert not cli["failed"] and len(set(cli["ok"])) == 41
    assert cli["ok"] == before["unit_cli"]["ok"]
    assert set(before["camera_tests"]["ok"]).issubset(cli["ok"])
    older = history.manifest(previous / "payload.sha256")
    assert payload.keys() == older.keys()
    assert {file for file in payload if payload[file] != older[file]} == (
        {"probraw-ui" + ext, "probraw" + ext}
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
    return run


def inspect_direct(folder, win, run):
    old = RUST / "incrustada/results" / folder.name
    previous = read(old / "actual.json")
    now = read(folder / "actual.json")
    report = read(folder / "diferencias.json")
    baseline = read(old / "diferencias.json")
    assert len(previous) == len(now) == 91 and previous.keys() == now.keys()
    assert report["previous_cli"] == baseline["cli"] and report["cli"] == run["cli"]
    assert (
        report["inputs"] == baseline["inputs"]
        and report["charts"] == baseline["charts"]
    )
    assert report["differences"].keys() == baseline["differences"].keys()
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
        f"{folder.name} · 87/91 comparaciones de consola exactas. Se conservan las cuatro discrepancias."
    )
    return len(report["differences"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packages", action="store_true")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    for folder in (
        HERE,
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
    hashes = history.manifest(HERE / "paquetes.sha256")
    assert set(hashes) == {
        history.WIN,
        history.SETUP,
        history.LINUX,
        history.DEB,
        HTML,
        pantallas.HTML,
    }
    if args.packages:
        history.prior.receipts(RELEASE, hashes)
    for system in ("windows", "linux"):
        folder = HERE / "results" / system
        win = system == "windows"
        run = distribution(folder, hashes, args.packages, win)
        geometry(folder, win)
        navigation(folder, run)
        exports(folder, run)
        verify(folder, run, win)
        scale = read(folder / "visor.json")
        assert scale["desktop"] == run["desktop"] and scale["cli"] == run["cli"]
        assert check_steps(scale) == (8683773 if win else 8791073)
        print(
            f"{system} · El visor supera 33 mediciones de tamaño real con TIFF y DNG."
        )
        assert inspect_direct(folder, win, run) == 4
    rows = list(records())
    assert len(rows) == 362
    assert sum(not row[-1] for row in rows if " · Imagen · " in row[0]) == 118
    assert sum(not row[-1] for row in rows if "Escritorio" in row[0]) == 22
    assert sum(not row[-1] for row in rows if "Cartas" in row[0]) == 26
    if args.packages:
        viewer.check(RELEASE / HTML, rows)
        pantallas.HERE = HERE
        pantallas.render(RELEASE / pantallas.HTML)
    print(
        "Coinciden 22 de 96 ventanas a igual tamaño y 26 de 26 superposiciones de cartas. Se midieron también las 120 vistas y 120 ventanas de selección."
    )
    if args.strict:
        print(
            "Pendientes de revisión las diferencias funcionales y visuales y las pruebas sin completar en Windows y Linux."
        )
        return 1
    return 0


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar Python sin -O.")
    raise SystemExit(main())
