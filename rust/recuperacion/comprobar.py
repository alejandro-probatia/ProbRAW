"""Verify session recovery and the complete distribution. Preserve every open difference."""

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
from recuperacion.visor import HTML, RELEASE, read, records, viewer


def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def origin():
    previous = RUST / "paralelismo/sources.json"
    assert (
        digest(previous)
        == "2d4ea7d9856065421f013ab0c591ec53647fd3c9cf1f0379c613db05bac20101"
    )
    before, after = read(previous), read(HERE / "sources.json")
    assert set(after) == set(before) | {
        "rust/paralelismo/SHA256SUMS",
        "rust/estado/SHA256SUMS",
    }
    assert {k for k in before if before[k] != after[k]} == {
        "rust/" + k
        for k in [
            "desktop/src/editor.rs",
            "desktop/src/session.rs",
            "desktop/src/session/profiles.rs",
            "desktop/src/tests.rs",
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
    previous = RUST / "paralelismo/results" / system
    before = read(previous / "checks.json")
    for suite in ("app", "chart", "proof"):
        assert not checks[suite]["failed"] and not checks[suite]["blas"]
    assert success["ok"] == sorted(
        before["tests2"]["ok"]
        + [
            "editor::tests::save_session_restores_visible_adjustments_before_reselecting_a_photo",
            "editor::tests::failed_raw_sidecar_cannot_publish_new_controls_to_session",
        ]
    )
    assert checks["chart"]["ok"] == before["chart"]["ok"]
    assert checks["proof"]["ok"] == before["proof"]["ok"]
    assert checks["app"]["ok"] == before["app"]["ok"]
    assert len(success["ok"]) == (107 if win else 108)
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
    old = RUST / "paralelismo/results" / folder.name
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


def inspect_session(folder, run):
    before = read(folder / "antes.json")
    now = read(folder / "sesion.json")
    old = read(RUST / "paralelismo/results" / folder.name / "packages.json")
    prior = next(iter(old.values()))["run"]
    assert before["run"]["plan"] == now["run"]["plan"]
    for entry, binaries in ((before, prior), (now, run)):
        episode = entry["run"]
        assert all(episode[k] == binaries[k] for k in ("desktop", "cli"))
        assert len(entry["steps"]) == 14 and len(entry["edits"]) == 7
        ref, native = episode["python"], episode["rust"]
        assert ref["sources"] == native["sources"]
        assert len([p for p in ref["sources"] if p.endswith(".dng")]) == 3
        assert set(ref["states"]) == set(native["states"]) == set(entry["steps"])
        assert (
            ref["outputs"].keys()
            == native["outputs"].keys()
            == {"salidaA", "salidaB", "salidaC"}
        )
        for label, check in entry["steps"].items():
            p, r = ref["states"][label], native["states"][label]
            assert p["source"] == r["source"] and p["count"] == r["count"]
            assert (
                p["controls"].keys() == r["controls"].keys()
                and len(p["controls"]) == 26
            )
            assert (
                sorted(k for k in p["controls"] if p["controls"][k] != r["controls"][k])
                == check["controls"]
            )
            assert (
                check["session"]["python"] == p["session"]
                and check["session"]["rust"] == r["session"]
            )
            if label in ref["outputs"]:
                assert p["report"] == r["report"] and len(p["report"]) == 64
                left, right = ref["outputs"][label], native["outputs"][label]
                assert (
                    left["verify"] == right["verify"] == 0
                    and left["bits"] == right["bits"] == 16
                )
                assert all(left[k] == right[k] for k in ("sha", "shape", "pixels"))
    assert before["steps"]["reinicio"]["controls"] == sorted(
        ("sharpen", "noise_color", "ca_blue", "brightness_ev", "contrast", "saturation")
    )
    assert (
        ".state.adjustments.sharpen" in before["steps"]["guardarB"]["session"]["fields"]
    )
    for check in now["steps"].values():
        assert not check["controls"] and check["window"]["sizes"] == [[1440, 960]] * 2
        assert set(check["session"]["fields"]) <= {
            ".metadata.created_at",
            ".metadata.updated_at",
        }
    for check in now["edits"].values():
        assert set(check["fields"]) <= {
            ".metadata.created_at",
            ".metadata.updated_at",
            ".created_at",
            ".updated_at",
            ".outputs[0].rendered_at",
        }
    states = now["run"]["rust"]["states"]
    assert states["reinicio"]["controls"] == states["guardarB"]["controls"]
    assert states["volverB"]["controls"] == states["guardarB"]["controls"]
    assert states["volverA"]["controls"] == states["guardarA"]["controls"]
    assert [
        states[k]["controls"]["sharpen"] for k in ("volverA", "volverB", "nueva")
    ] == [143, 67, 0]
    assert now["steps"]["reinicio"]["window"]["different"] == 0
    assert sum(not v["window"]["different"] for v in now["steps"].values()) == 5
    print(
        f"{folder.name} · 26 controles en 14 pasos, 3 TIFF y 3 informes de exportación idénticos. 5 de 14 ventanas coinciden."
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packages", action="store_true")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    for folder in (HERE, RUST / "paralelismo", RUST / "estado"):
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
            assert len(data["windows"]) == 12 and not data["differences"]
            assert not any(s["different_pixels"] for s in data["windows"].values())
            assert len(data["python"]) == 25 and data["python"] == data["native"]
            assert all(
                not c["different"] and c["python_sha256"] == c["native_sha256"]
                for c in data["rgb"].values()
            )
        inspect_session(folder, run)
        assert inspect_direct(folder, win, run) == 4
    rows = list(records())
    assert len(rows) == 126 and sum(not row[-1] for row in rows) == 108
    if args.packages:
        viewer.check(RELEASE / HTML, rows)
    print("72 vistas estables, 26 cartas y 10 ventanas de la recuperación coinciden.")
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
