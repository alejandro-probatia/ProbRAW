"""Verify runtime policies, native packages and regression evidence."""

import argparse
import hashlib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
sys.path[:0] = [str(RUST), str(RUST.parent)]
from altura.revision import verify
from barra.revision import geometry
from color_nef.revision import navigation
from configuracion.comprobar import signing
from distribucion import comprobar as history
from escala import pantallas
from escala.revision import check_steps
from instalacion import comprobar as installation
from muestras_panel import comparar
from muestras_panel.comparar import read, records, viewer
from muestras_panel.zoom import check_gallery, verify_zoom
from navegacion.revision import exports
from rendimiento.revision import checks as performance_checks

HTML = "ProbRAW-comparacion.html"
RELEASE = RUST / "target/rendimiento-z6dg4o6g"
PREVIOUS = RUST / "muestras_panel"
comparar.HERE = HERE


def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def origin():
    previous = PREVIOUS / "sources.json"
    assert (
        digest(previous)
        == "2575ad227b93620bfbf8755c6524d22483d0c30470a773cfb991c689f0c8a8c7"
    )
    before, after = read(previous), read(HERE / "sources.json")
    assert set(after) == set(before) | {"rust/muestras_panel/SHA256SUMS"}
    assert {k for k in before if before[k] != after[k]} == {
        "rust/app/src/main.rs",
        "rust/app/src/performance.rs",
        "rust/app/src/usage.rs",
        "rust/app/src/vision.cpp",
        "rust/app/src/vision.rs",
        "rust/desktop/src/delivery.rs",
        "rust/desktop/src/editor.rs",
        "rust/README.md",
        "rust/HANDOFF.md",
    }
    history.prior.receipts(RUST.parent, after)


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
    assert before["tests2"] == success and len(success["ok"]) == (123 if win else 124)
    cli = checks["unit_cli"]
    assert not cli["failed"] and not cli["blas"]
    changes = {
        f"performance::tests::{name}"
        for name in (
            "requested_mode_only_changes_the_recommendation",
            "installed_policy_does_not_leak_into_retuning",
            "overrides_respect_user_input_affinity_and_configured_ceiling",
            "bad_configuration_is_ignored_as_a_whole",
        )
    }
    assert len(set(cli["ok"])) == (46 if win else 45)
    assert sorted(cli["ok"]) == sorted([*before["unit_cli"]["ok"], *changes])
    older = history.manifest(previous / "payload.sha256")
    assert set(payload) == set(older)
    assert {name for name in older if payload[name] != older[name]} == {
        "probraw" + ext,
        "probraw-ui" + ext,
    }
    sample = read(folder / "panel.json")
    assert sample["desktop"] == run["desktop"] and sample["cli"] == run["cli"]
    verified = read(previous / "panel.json")
    assert sample["screens"] == verified["screens"] and len(sample["screens"]) == 8
    delta = read(folder / "panel_delta.json")
    assert (
        delta.keys() == sample["captures"].keys() == verified["captures"].keys()
        and len(delta) == 16
    )
    assert sum(row["changed"] == 0 for row in delta.values()) == (2 if win else 0)
    bands = [(168, 176), (683, 694)] if win else [(158, 170), (651, 663), (855, 867)]
    for name, row in delta.items():
        assert (
            row["current"] == sample["captures"][name]
            and row["previous"] == verified["captures"][name]
        )
        assert row["left"] == 0 and all(
            any(lo <= y <= hi for lo, hi in bands) for y in row["rows"]
        )
        assert (row["changed"] == 0) == (row["current"] == row["previous"])
    for name in ["camera.json", "lineal.json"] + (
        ["integridad.json", "cache.json"] if win else []
    ):
        left, right = read(previous / name), read(folder / name)
        assert right["cli"] == run["cli"] != left["cli"]
        assert {k for k in left if left[k] != right[k]} == {"cli"} and set(left) == set(
            right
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
    old = PREVIOUS / "results" / folder.name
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
    assert report["differences"].keys() == baseline["differences"].keys() | {"ext-tune"}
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
    differences = 0
    for system in ("windows", "linux"):
        folder = HERE / "results" / system
        win = system == "windows"
        run = distribution(folder, hashes, args.packages, win)
        geometry(folder, win)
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
    assert sum(not row[-1] for row in rows if "Escritorio" in row[0]) == 22
    assert sum(not row[-1] for row in rows if "Cartas" in row[0]) == 26
    if args.packages:
        viewer.check(RELEASE / HTML, rows)
        check_gallery(RELEASE / HTML, HERE / "results")
        pantallas.HERE = HERE
        pantallas.render(RELEASE / pantallas.HTML)
    print(
        "Coinciden 22 de 96 ventanas a igual tamaño y 26 de 26 superposiciones de cartas. Se midieron también las 120 vistas y 120 ventanas de selección."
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
