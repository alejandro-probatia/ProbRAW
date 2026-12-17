"""Verify this distribution, both comparative runs and the remaining discrepancies."""

import argparse
import hashlib
import re
import sys
import tomllib
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
sys.path[:0] = [str(RUST), str(RUST.parent)]
from configuracion.comprobar import signing
from distribucion import comprobar as history
from instalacion import comprobar as installation
from recorridos.visor import HTML, RELEASE, read, records, viewer
from seleccion.comprobar import inspect_inventory


def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def origin():
    previous = RUST / "seleccion/sources.json"
    assert (
        digest(previous)
        == "fed99b8501df39a359555cccc0f5ae6855cdd4fd9c9b9dae645033e5303fb4c2"
    )
    before, after = read(previous), read(HERE / "sources.json")
    assert set(after) == set(before) | {
        "rust/seleccion/SHA256SUMS",
        "rust/app/src/vision/orientation.rs",
    }
    assert {k for k in before if before[k] != after[k]} == {
        "rust/" + k
        for k in [
            "HANDOFF.md",
            "README.md",
            "desktop/README.md",
            "units.json",
            "app/src/raw.rs",
            "app/src/raw/camera.rs",
            "app/src/usage.rs",
            "app/src/batch.rs",
            "app/src/geometry.rs",
            "app/src/vision.cpp",
            "app/src/vision.rs",
            "proof-rs/src/port.rs",
            "chart-rs/src/port.rs",
            "chart-rs/src/port/detection.rs",
        ]
    }
    history.prior.receipts(RUST.parent, after)
    (proof,) = [
        x for x in read(RUST / "units.json")["units"] if x["crate"] == "proof-rs"
    ]
    assert proof["recorded"] == proof["exact"] == 775 and proof["checks"] == 20
    assert proof["held_out"]["fresh"] == 48 and not proof["held_out"]["failed"]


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
    previous = RUST / "seleccion/results" / system
    before = read(previous / "checks.json")
    for suite in ("app", "chart", "proof"):
        assert not checks[suite]["failed"] and not checks[suite]["blas"]
    assert success["ok"] == before["tests2"]["ok"]
    assert checks["chart"]["ok"] == before["chart"]["ok"]
    assert checks["app"]["ok"] == sorted(
        before["app"]["ok"]
        + [
            "vision::orientation::tests::increasing_brightness_is_penalised_on_the_last_row",
            "vision::orientation::tests::neutral_strip_and_ties_use_the_first_best_orientation",
        ]
    )
    assert len(success["ok"]) == (105 if win else 106)
    assert len(checks["proof"]["ok"]) == 6 and len(checks["app"]["ok"]) == 48
    assert (
        run["cli"]
        != next(iter(read(previous / "packages.json").values()))["run"]["cli"]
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


def inspect_direct(folder, win):
    prior = read(folder / "previo.json")
    now = read(folder / "actual.json")
    summary = read(folder / "diferencias.json")
    old_folder = RUST / "seleccion/results" / folder.name
    assert (
        summary["previous_cli"]
        == next(iter(read(old_folder / "packages.json").values()))["run"]["cli"]
    )
    assert (
        summary["cli"]
        == next(iter(read(folder / "packages.json").values()))["run"]["cli"]
    )
    assert len(summary["inputs"]) == 24 and all(
        re.fullmatch("[0-9a-f]{64}", value) for value in summary["inputs"].values()
    )
    assert len(prior) == len(now) == 91 and prior.keys() == now.keys()
    assert sum(v["python"] == v["rust"] for v in prior.values()) == 60
    fixed = {name for name, v in prior.items() if v["rust"]["status"] == 125}
    assert Counter(n.split("-")[1] for n in fixed) == {
        "proof": 1,
        "alter": 2,
        "base64": 3,
        "chart": 9,
        "dng": 9,
        "batch": 3,
    }
    assert all(prior[n]["python"] == now[n]["python"] == now[n]["rust"] for n in fixed)
    status = Counter(v["rust"]["status"] for v in now.values())
    assert status == ({0: 40, 2: 51} if win else {0: 38, 2: 53})
    differences = set()
    output = Counter()
    for name, pair in now.items():
        a, b = pair["python"], pair["rust"]
        assert a["status"] == b["status"] and a["stderr"] == b["stderr"]
        assert a["changed"] == b["changed"] == []
        for item in (a, b):
            assert all(
                re.fullmatch("[0-9a-f]{64}", v)
                for v in (item["stdout"], item["stderr"], *item["outputs"].values())
            )
        if a != b:
            differences.add(name)
            assert a["status"] == 0 and a["outputs"].keys() == b["outputs"].keys()
            continue
        output.update(Path(k).suffix for k in b["outputs"])
    assert output == {".json": 22, ".tiff": 19, ".png": 13, ".icm": 1}
    changes = summary["differences"]
    assert (
        differences
        == changes.keys()
        == {
            "ext-check-c2pa",
            "ext-tune-write",
            "ext-cgats",
            "ext-meta-signed" if win else "ext-tune",
        }
    )
    assert changes["ext-cgats"] == {"chart.ti3": ["CREATED"]}
    assert changes["ext-check-c2pa"] == {
        k: [".module_path", ".native_libraries" if win else ".native_libraries.0"]
        for k in ("stdout", "report.json")
    }
    ram = ".hardware.available_memory_bytes"
    assert changes["ext-tune-write"] == {
        k: ([".generated_at"] if win else [".generated_at", ram])
        for k in ("local/policy.json", "result.json")
    }
    if win:
        order = ".manifest_store.manifests.<manifest>.assertions.0.data.actions.1.parameters.order"
        assert summary["python_c2pa_repeat"] == [order]
        assert changes["ext-meta-signed"] == {
            k: [".c2pa" + order] for k in ("stdout", "meta.json")
        }
    else:
        assert summary["python_c2pa_repeat"] == []
        assert changes["ext-tune"] == {k: [ram] for k in ("stdout", "policy.json")}
    charts = summary["charts"]
    assert len(charts) == 13
    for name, chart in charts.items():
        assert chart["patches"] == (120 if name == "ext-chart-it8" else 24)
        assert set(now[name]["python"]["outputs"]) == {"det.json", "overlay.png"}
    assert {k for k, s in charts.items() if s["rotation"]} == {
        "ext-chart-rotation",
        "ext-chart-lattice",
        "ext-chart-correct-manual",
    }
    assert {k for k, s in charts.items() if s["mode"] == "automatic"} == {
        "ext-chart-lattice",
        "ext-chart-rotated",
    }
    additional = read(folder / "repeticion.json")
    fresh = additional["inputs"]
    assert summary["inputs"].keys() == fresh.keys()
    assert {k for k in fresh if fresh[k] != summary["inputs"][k]} == {
        "ec.pub",
        "other.pub",
        "test.pub",
        "renders/batch_manifest.json",
        "renders/chart.tiff",
        "renders/chart.tiff.probraw.proof.json",
        "sensor/chart.dng.probraw.json",
    }
    second = additional["cases"]
    assert now.keys() == second.keys()
    assert {
        n for n, pair in second.items() if pair["python"] != pair["rust"]
    } == differences
    for name, pair in second.items():
        assert (
            pair["python"]["status"]
            == pair["rust"]["status"]
            == now[name]["rust"]["status"]
        )
        assert not pair["python"]["changed"] and not pair["rust"]["changed"]
        for file, value in pair["rust"]["outputs"].items():
            if file.endswith((".tiff", ".png", ".icm")):
                assert (
                    value
                    == now[name]["rust"]["outputs"][file]
                    == pair["python"]["outputs"][file]
                )
    for name in (
        "ext-c2pa-ok",
        "ext-proof-ok",
        "ext-proof-embedded",
        "ext-icc-validate",
        "ext-sample",
    ):
        assert now[name]["rust"]["status"] == 0
    print(
        f"{folder.name} · 87/91 casos exactos, {len(fixed)} operaciones recuperadas, {output['.tiff']} TIFF. Diferencias en {', '.join(sorted(differences))}."
    )
    return len(differences)


def inspect_extended(folder, win):
    direct = read(folder / "actual.json")
    info = read(folder / "resultado.json")
    cases = read(folder / "casos.json")
    rows = tomllib.loads(
        (folder / "obligations-bindings.toml").read_text(encoding="utf-8")
    )["bind"]
    assert info["total"] == 1306 and info["check_exit"] == 1 and info["fallback"] == 0
    assert len(cases) == info["traces"] == info["passed"] == 84
    assert set(direct) - set(cases) == {
        "ext-" + k
        for k in (
            "meta-tiff",
            "meta-dng",
            "meta-signed",
            "check-c2pa",
            "cgats",
            "tune",
            "tune-write",
        )
    }
    assert info["bindings"] == len(rows) == (135 if win else 125)
    assert info["local_uncovered"] == read(folder / "obligaciones.json")["total"]
    assert info["after"] == (1170 if win else 1180)
    assert len(info["new_vs_local"]) == (76 if win else 69)
    assert set(info["new_vs_local"]) <= {v["obligation"] for v in rows}
    assert len(info["sources"]) == 21
    for path, sha in info["sources"].items():
        assert path.startswith("src/probraw/") and digest(RUST.parent / path) == sha
    assert sum("error" in v for v in cases.values()) == 28
    assert sum("git_contexts" in v for v in cases.values()) == (9 if win else 0)
    for name, v in cases.items():
        assert (
            direct[name]["python"] == direct[name]["rust"]
            and v["exit"] == direct[name]["rust"]["status"]
        )
        assert len(v["digest"]) == 64
    for row in rows:
        key = row["obligation"]
        assert row["reason"] and row["cases"]
        for label in row["cases"]:
            assert label.startswith("cli:")
            v = cases[label[4:]]
            if key.startswith("error:"):
                assert v["exit"] == 2
                path, fn, line, kind = v["error"]
                assert key.startswith(f"error:{path}#{fn}:") and line > 0 and kind
            else:
                assert v["exit"] == 0
                if key.startswith("export:"):
                    assert any(
                        f"export:{path}#{fn}" == key for path, fn, _ in v["calls"]
                    )
    print(
        f"{folder.name} · {len(cases)} casos adicionales exactos sin delegación. La prueba aislada acredita {len(info['new_vs_local'])} entradas adicionales al inventario local."
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packages", action="store_true")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    for folder in (
        HERE,
        RUST / "seleccion",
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
            assert len(data["python"]) == 25 and data["python"] == data["native"]
            assert all(
                not c["different"] and c["python_sha256"] == c["native_sha256"]
                for c in data["rgb"].values()
            )
        count += inspect_inventory(folder, run, win)
        count += inspect_direct(folder, win)
        inspect_extended(folder, win)
    rows = list(records())
    assert len(rows) == 98 and all(row[-1] == 0 for row in rows)
    if args.packages:
        viewer.check(RELEASE / HTML, rows)
    print("72 vistas de escritorio y 26 cartas coinciden píxel a píxel.")
    if args.strict:
        print(
            "Pendientes las diferencias de consola e interfaz, las rutas sin verificar y la prueba nativa de macOS."
        )
    missing = {"windows", "linux", "macos"} - set(history.PACKAGES)
    if missing:
        print("Sin comprobación nativa en " + ", ".join(sorted(missing)))
    return int(args.strict and bool(count or missing))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar Python sin -O")
    sys.exit(main())
