"""Verify MTF analysis, protected exports and release files while preserving all recorded differences."""

import argparse
import hashlib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
sys.path[:0] = [str(RUST), str(RUST.parent)]
from configuracion.comprobar import signing
from distribucion import comprobar as history
from instalacion import comprobar as installation
from panel_mtf.comparar import HTML, RELEASE, read, records, viewer
from panel_mtf.revision import verify


def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def origin():
    previous = RUST / "vista_png/sources.json"
    assert (
        digest(previous)
        == "d54efc1be48ab2c5616e65c82df599f71b6787537a22003e61ea9a4af4f31847"
    )
    before, after = read(previous), read(HERE / "sources.json")
    assert set(after) == set(before) | {
        "rust/vista_png/SHA256SUMS",
        "rust/desktop/src/editor/output_target.rs",
    }
    assert {k for k in before if before[k] != after[k]} == {
        "rust/" + k
        for k in [
            "desktop/src/panels.h",
            "desktop/src/viewport.rs",
            "desktop/src/editor.rs",
            "desktop/src/main.rs",
            "desktop/src/widgets.cpp",
            "desktop/src/tests.rs",
            "desktop/src/editor/mtf.rs",
            "desktop/src/editor/preview_png.rs",
            "desktop/src/editor/mtf_csv.rs",
            "desktop/src/mtf_tools.inc",
            "mtf/src/csv.rs",
            "desktop/tests/layout.py",
            "README.md",
            "HANDOFF.md",
            "desktop/README.md",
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
    previous = RUST / "vista_png/results" / system
    before = read(previous / "checks.json")
    for suite in ("app", "chart", "proof"):
        assert not checks[suite]["failed"] and not checks[suite]["blas"]
    assert success["ok"] == sorted(
        before["tests2"]["ok"]
        + [
            "editor::tests::mtf_csv_refuses_originals_and_stale_photographs",
            "viewport::tests::mtf_rows_fit_all_seven_labels_across_panel_widths",
        ]
    )
    assert checks["mtf"] == {"ok": ["csv::python_csv_bytes"], "failed": [], "blas": 0}
    assert checks["chart"]["ok"] == before["chart"]["ok"]
    assert checks["proof"]["ok"] == before["proof"]["ok"]
    assert checks["app"]["ok"] == before["app"]["ok"]
    assert len(success["ok"]) == (112 if win else 113)
    assert len(checks["proof"]["ok"]) == 6 and len(checks["app"]["ok"]) == 51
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
    old = RUST / "vista_png/results" / folder.name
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
    for folder in (HERE, RUST / "vista_png", RUST / "estado"):
        history.prior.receipts(folder, history.manifest(folder / "SHA256SUMS"))
    origin()
    hashes = history.manifest(HERE / "paquetes.sha256")
    assert set(hashes) == {history.WIN, history.SETUP, history.LINUX, history.DEB, HTML}
    if args.packages:
        history.prior.receipts(RELEASE, hashes)
    for system in ("windows", "linux"):
        folder = HERE / "results" / system
        win = system == "windows"
        run = distribution(folder, hashes, args.packages, win)
        views = read(folder / "visual.json")
        assert set(views) == set(viewer.SIZES)
        for data in views.values():
            assert len(data["windows"]) == 12
            assert {k for k, s in data["windows"].items() if s["different_pixels"]} == {
                "6"
            }
            assert len(data["python"]) == len(data["native"]) == 25
            assert data["python"].keys() == data["native"].keys()
            differences = {
                k: [a, data["native"][k]]
                for k, a in data["python"].items()
                if data["native"][k] != a
            }
            assert differences == data["differences"]
            assert set(differences) == {"slider_sharpen", "spin_mtf_pixel_pitch_um"}
            for (x, y, w, h), native in differences.values():
                assert native == [x, y + (40 if win else 80), w, h]
            assert all(
                not c["different"] and c["python_sha256"] == c["native_sha256"]
                for c in data["rgb"].values()
            )
        verify(folder, run, win)
        assert inspect_direct(folder, win, run) == 4
    rows = list(records())
    assert len(rows) == 212 and sum(not row[-1] for row in rows) == 92
    if args.packages:
        viewer.check(RELEASE / HTML, rows)
    print(
        "Coinciden 66/72 vistas generales, 26/26 cartas y 0/114 ventanas completas de Nitidez."
    )
    if args.strict:
        print(
            "Pendientes las diferencias funcionales y visuales, los casos sin verificar y macOS."
        )
        return 1
    return 0


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar Python sin -O.")
    raise SystemExit(main())
