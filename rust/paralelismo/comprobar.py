"""Verify signed batches and the complete distribution. Preserve every open difference."""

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
from paralelismo.visor import HTML, RELEASE, read, records, viewer
from recorridos.comprobar import inspect_extended
from seleccion.comprobar import inspect_inventory


def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def origin():
    previous = RUST / "recorridos/sources.json"
    assert (
        digest(previous)
        == "1870c063fa7b6309f0ad492c274c8be5a82f801b65672c05a6d6f38c3f52c3ee"
    )
    before, after = read(previous), read(HERE / "sources.json")
    assert set(after) == set(before) | {
        "rust/recorridos/SHA256SUMS",
        "rust/app/src/batch/workers.rs",
        "rust/app/src/parallel.rs",
        "rust/shared/worker_memory.rs",
    }
    assert {k for k in before if before[k] != after[k]} == {
        "rust/" + k
        for k in [
            "HANDOFF.md",
            "README.md",
            "desktop/README.md",
            "app/Cargo.lock",
            "app/Cargo.toml",
            "app/src/batch.rs",
            "app/src/cli.rs",
            "app/src/main.rs",
            "app/src/performance.rs",
            "app/src/usage.rs",
            "app/src/workflow/workers.rs",
            "desktop/src/tiff_threads.rs",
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
    previous = RUST / "recorridos/results" / system
    before = read(previous / "checks.json")
    for suite in ("app", "chart", "proof"):
        assert not checks[suite]["failed"] and not checks[suite]["blas"]
    assert success["ok"] == before["tests2"]["ok"]
    assert checks["chart"]["ok"] == before["chart"]["ok"]
    assert checks["proof"]["ok"] == before["proof"]["ok"]
    assert checks["app"]["ok"] == sorted(
        before["app"]["ok"]
        + [
            "batch::workers::tests::explicit_limit_beats_environment_and_auto_ignores_environment",
            "batch::workers::tests::memory_budget_keeps_at_least_one_job",
            "batch::workers::tests::raw_cost_floor_cache_and_size_thresholds",
        ]
    )
    assert len(success["ok"]) == (105 if win else 106)
    assert len(checks["proof"]["ok"]) == 6 and len(checks["app"]["ok"]) == 51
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


def inspect_direct(folder, win, run):
    old = RUST / "recorridos/results" / folder.name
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


def inspect_batch(folder, win, run):
    tests = folder / "lotes"
    initial = read(tests / "antes.json")
    older = read(RUST / "recorridos/results" / folder.name / "packages.json")
    assert initial["cli"] == next(iter(older.values()))["run"]["cli"]
    previous = initial["cases"]
    assert (
        len(previous) == 24
        and sum(v["control"] == v["rust"] for v in previous.values()) == 11
    )
    assert previous["negative"]["rust"]["exit"] == 125
    for name, stems in (("broken", "a"), ("broken-first", "")):
        assert previous[name]["verified"] == list(stems)
    assert sum(len(v["verified"]) for v in previous.values()) == 58
    cap = 16 if win else 10
    expected = {
        "default": cap,
        "auto": 10,
        "serial": 32,
        "two": 16,
        "negative": 10,
        "env-two": 16,
        "env-auto": 10,
        "env-bad": 10,
        "override": 10,
        "native-cap": 32,
        "limited": 32,
        "reserve": 32,
        "override-ram": 10,
        "tiff": 4,
        "env-tiff": 7,
        "tiff-zero": 10,
        "uncompressed": None,
        "policy": 16,
        "raw": 10,
        "broken": 10,
        "broken-first": 10,
        "broken-serial": 32,
        "broken-env": 32,
        "broken-low": 32,
    }
    assert previous.keys() == expected.keys()
    differences = 0
    keys = {initial["public_key"]}
    for kind in ["actual", "completa"] if win else ["actual"]:
        result = read(tests / (kind + ".json"))
        assert result["cli"] == run["cli"] and result["public_key"] not in keys
        keys.add(result["public_key"])
        rows = result["cases"]
        assert rows.keys() == previous.keys()
        failed = warnings = signed = images = 0
        for name, row in rows.items():
            current = row["rust"]
            assert current == row["control"]
            ref = row["python"]
            assert (
                row["args"] == previous[name]["args"]
                and row["env"] == previous[name]["env"]
            )
            assert (
                current["exit"]
                == ref["exit"]
                == (2 if name.startswith("broken") else 0)
            )
            assert ref["files"].keys() == current["files"].keys()
            stems = "abc"
            if name.startswith("broken"):
                stems = {"broken-first": "bc", "broken": "ac"}.get(name, "a")
            assert row["verified"] == list(stems)
            signed += len(stems)
            assert (
                current["tiff_workers"]
                == ref["tiff_workers"]
                == {k: expected[name] for k in stems}
            )
            files = set()
            for stem in stems:
                files.update(
                    [
                        f"output/{stem}.tiff",
                        f"output/_linear_audit/{stem}.scene_linear.tiff",
                        f"output/{stem}.tiff.probraw.proof.json",
                    ]
                )
                if name.startswith(("raw", "broken")):
                    files.add(f"original/{stem}.dng.probraw.json")
            if not current["exit"]:
                files.add("output/batch_manifest.json")
            assert files == current["files"].keys()
            diff = row["differences"]
            assert bool(diff) == (ref != current)
            failed += bool(diff)
            for file in files | {"stdout", "stderr"}:
                stream = file in {"stdout", "stderr"}
                a, b = (
                    side[file] if stream else side["files"][file]
                    for side in (ref, current)
                )
                assert (a != b) == (file in diff)
                if file.endswith(".tiff"):
                    images += 1
                    assert a == b
                if file not in diff:
                    continue
                if file == "stderr":
                    warnings += 1
                    assert win and kind == "actual" and diff[file] == ["Matplotlib"]
                elif file == "stdout" or file == "output/batch_manifest.json":
                    assert set(diff[file]) == {".entries[].proof_sha256"}
                elif file.endswith(".proof.json"):
                    assert set(diff[file]) == {
                        ".generated_at_utc",
                        ".signature.signed_payload_sha256",
                        ".signature.value",
                    }
                else:
                    assert file.endswith(".dng.probraw.json") and set(diff[file]) == {
                        ".created_at",
                        ".updated_at",
                        ".outputs[].rendered_at",
                    }
        assert warnings == (17 if win and kind == "actual" else 0)
        assert signed == 64 and images == 128
        differences += failed
        print(
            f"{folder.name} · {kind} · {len(rows) - failed}/24 lotes exactos con reloj real y 24/24 en el control. {images} TIFF idénticos y {signed} firmas verificadas."
        )
    empty = read(tests / "perfil.json")
    assert empty["cli"] == run["cli"] and len(empty["runs"]) == 4
    for i, repeat in enumerate(empty["runs"]):
        ref, rust = repeat["python"], repeat["rust"]
        assert rust["exit"] == 0 and set(rust["tiff_workers"]) == set("abc")
        assert ref["exit"] == (2 if win and i == 1 else 0)
        assert all(
            rust["files"].get(f) == value
            for f, value in ref["files"].items()
            if f.endswith((".tiff", ".icm"))
        )
        differences += ref != rust
    return differences


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packages", action="store_true")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    for folder in (
        HERE,
        RUST / "recorridos",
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
        count += inspect_direct(folder, win, run)
        count += inspect_batch(folder, win, run)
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
