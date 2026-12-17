"""Verify the colour controls and neutral sampling, packages and visible desktop state."""

import argparse
import hashlib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
sys.path[:0] = [str(RUST), str(RUST.parent)]
from aumento import comprobar as earlier
from blanco.comparar import HTML, RELEASE, read, records, viewer
from configuracion.comprobar import signing
from distribucion import comprobar as history
from instalacion import comprobar as installation


def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def origin():
    previous = RUST / "entradas/sources.json"
    assert (
        digest(previous)
        == "1d3a920161fe546a46d3486126e3109e14923ca5d30ed72940ca3e22e77dc94c"
    )
    before = read(previous)
    after = read(HERE / "sources.json")
    assert set(after) - set(before) == {
        "rust/entradas/SHA256SUMS",
        "rust/desktop/src/adjustments/neutral.rs",
        "rust/desktop/src/editor/white.rs",
    }
    assert not set(before) - set(after)
    assert {k for k in before if before[k] != after[k]} == {
        "rust/HANDOFF.md",
        "rust/README.md",
        "rust/desktop/src/adjustments.rs",
        "rust/desktop/src/session/development.rs",
        "rust/desktop/src/editor.rs",
        "rust/desktop/src/main.rs",
        "rust/desktop/src/panels.h",
        "rust/desktop/src/samples.inc",
        "rust/desktop/src/widgets.cpp",
        "rust/desktop/src/edit_tools.inc",
        "rust/desktop/src/editor/tone_histogram.rs",
        "rust/desktop/README.md",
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
    success = checks["tests2"]
    assert not success["failed"] and not success["blas"]
    previous = RUST / "entradas/results" / system
    before = read(previous / "checks.json")["tests2"]["ok"]
    for suite in ("app", "chart"):
        assert not checks[suite]["failed"] and not checks[suite]["blas"]
        assert checks[suite]["ok"] == read(previous / "checks.json")[suite]["ok"]
    additions = {
        "adjustments::neutral::tests::warm_illuminants_match_the_reference_float32_whites",
        "adjustments::neutral::tests::two_pass_estimate_matches_reference_for_real_and_clipped_limits",
        "adjustments::neutral::tests::median_is_computed_independently_per_channel",
        "adjustments::neutral::tests::patch_uses_source_coordinates_clips_at_edges_and_omits_nonfinite_or_saturated_pixels",
    }
    assert success["ok"] == sorted(set(before) | additions)
    assert len(success["ok"]) == (92 if win else 93)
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


def inspect_white(folder, run, win):
    system = folder.name
    old = read(folder / "anterior.json")
    previous = next(
        iter(read(RUST / "entradas/results" / system / "packages.json").values())
    )["run"]
    assert old["desktop"] == previous["desktop"] and old["cli"] == previous["cli"]
    output = "01_Muestra_v002.tiff"
    proof = output + ".probraw.proof.json"
    assert old["rust"]["outputs"][output] != old["python"]["outputs"][output]
    assert len(old["changes"]) == 21 and all(old["changes"].values())
    start = old["rust"]["states"]["inicio"]
    assert len(start["options"]) == start["step"] == 1 and not start["toggle"]
    assert old["rust"]["states"]["reset"]["exposure"] == 0
    direct = read(folder / "final.json")
    keys = read(folder / "teclas.json")
    assert keys["probe"] != direct["probe"]
    remaining = 0
    for name, evidence in [("panel", direct), ("teclado", keys)]:
        assert evidence["desktop"] == run["desktop"] and evidence["cli"] == run["cli"]
        assert evidence["probe"] != run["desktop"]
        left, right = evidence["python"], evidence["rust"]
        assert (
            left["source"]
            == right["source"]
            == old["python"]["source"]
            == old["rust"]["source"]
        )
        assert left["tiff"] == right["tiff"] and right["tiff"]["shape"] == [480, 720, 3]
        assert (
            right["tiff"]["bits"] == 16
            and len(bytes.fromhex(right["tiff"]["pixels"])) == 32
        )
        assert set(left["outputs"]) == set(right["outputs"]) == {output, proof}
        assert (
            left["outputs"][output]
            == right["outputs"][output]
            == old["python"]["outputs"][output]
        )
        assert left["verification"] == right["verification"] == 0
        assert left["outputs"][proof] != right["outputs"][proof]
        assert set(evidence["proof_fields"]) == {
            ".generated_at_utc",
            ".signature.signed_payload_sha256",
            ".signature.value",
        }
        remaining += 1
        states = left["states"]
        assert left["states"] == states and not any(evidence["changes"].values())
        assert list(states) == list(old["changes"]) == list(evidence["changes"])
        assert (
            len(states)
            == len(evidence["edits"])
            == len(evidence["screens"])
            == len(evidence["panels"])
            == 21
        )
        for label, state in states.items():
            assert (
                state["options"] == old["python"]["states"]["inicio"]["options"]
                and len(state["options"]) == 8
            )
            assert state["step"] == 50 and state["toggle"] and state["enabled"]
            assert (
                state["checked"]
                == state["tool"]
                == (label in ("activar", "oscuro", "saturado"))
            )
            assert state["current"] in ("01_Muestra.dng", "02_Azul.TIF")
            if label in ("saturado", "oscuro"):
                assert (
                    state["message"] == state["prompts"][0][1]
                    and "saturado" in state["message"]
                )
            else:
                assert not state["prompts"]
            saved = evidence["edits"][label]
            assert (saved["python"] == saved["rust"]) == (not bool(saved["fields"]))
            assert set(saved["fields"]) <= {".updated_at", ".outputs[0].rendered_at"}
            remaining += bool(saved["fields"])
            for view in ("screens", "panels"):
                frame = evidence[view][label]
                assert (frame["pixels"] == 0) == (frame["bounds"] is None)
                if frame["pixels"]:
                    remaining += 1
                else:
                    assert frame["python"] == frame["rust"]
            assert evidence["screens"][label]["dimensions"] == [1440, 900]
        assert [
            states[k]["kelvin"]
            for k in (
                "inicio",
                "tungsteno",
                "subir",
                "matiz",
                "flash",
                "frio",
                "manual",
                "reset",
            )
        ] == [5003, 2856, 2906, 2906, 5500, 7504, 7504, 5003]
        assert states["matiz"]["tint"] == 3.5 and states["flash"]["tint"] == 0
        assert states["manual"]["light"] == "Personalizado"
        for k, values in [
            ("editar", [-65, 17, 25, -15]),
            ("reset", [-65, 17, 0, 0]),
            ("carta", [-65, 17, 0, 0]),
        ]:
            assert [
                states[k][v] for v in ("exposure", "contrast", "vibrance", "saturation")
            ] == values
        for label, rgb, n, temp, tint in [
            ("gris", "101, 93, 82", 360, 4540, -1.6),
            ("esquina", "74, 82, 95", 100, 5720, 3.8),
            ("borde", "101, 93, 82", 361, 4540, -1.6),
            ("neutro", "146, 146, 147", 361, 5020, 1.2),
            ("calido", "63, 52, 42", 361, 4170, -22.4),
        ]:
            item = states[label]
            assert (item["kelvin"], item["tint"]) == (temp, tint)
            assert (
                item["label"]
                == f"Punto neutro: RGB {rgb} ({n} px) -> {temp} K / matiz {tint:+.1f}"
            )
            assert item["light"] == "Personalizado"
        report = states["exportar"]["report"]
        assert len(bytes.fromhex(report["sha256"])) == 32 and report["bytes"] > 0
        panels = sum(not item["pixels"] for item in evidence["panels"].values())
        print(
            f"{system} · {name} · 21 estados, TIFF de 16 bits e informe idénticos. {panels}/21 paneles exactos. Ambas firmas válidas."
        )
    assert not any(v["pixels"] for v in keys["panels"].values())
    assert all(
        not v["pixels"] or v["bounds"][1] >= 870 for v in keys["screens"].values()
    )
    assert {k for k, v in direct["panels"].items() if v["pixels"]} == {
        "subir",
        "matiz",
        "flash",
    }
    for label, image in direct["panels"].items():
        if image["pixels"]:
            x, y, r, b = image["bounds"]
            assert r - x == 1 and b - y == image["pixels"] == (16 if win else 14)
    replay = keys["replay"]
    assert replay["outputs"] == keys["rust"]["outputs"]
    assert replay["report"] == keys["rust"]["states"]["exportar"]["report"]["sha256"]
    assert set(replay["screens"]) == set(replay["elapsed"]) == set(keys["changes"])
    for label, row in replay["screens"].items():
        assert row["rust"] == keys["screens"][label]["rust"]
        assert replay["elapsed"][label][1] == replay["elapsed"][label][2]
        assert not row["pixels"] and row["python"] == row["rust"]
    print(
        f"{system} · Control con duración y fecha de firma comunes. 21 ventanas, el informe y la prueba firmada coinciden en bytes."
    )
    if win:
        # Keep the unsuccessful first replay. The reference had no timing
        # measurement on these three screens despite the independent runs.
        first = read(folder / "primer_intento.json")
        assert (
            first["cli"] == run["cli"]
            and first["probe"] == read(folder / "normal.json")["probe"]
        )
        changes = {k for k, v in first["aligned"].items() if v["pixels"]}
        assert changes == {"grupo", "revelada", "cola"}
        for k in changes:
            assert first["elapsed"][k]["control"] == "Ultimo ajuste: -- ms"
            x, y, r, b = first["aligned"][k]["bounds"]
            assert 1170 <= x < r <= 1440 and 862 <= y < b <= 900
        remaining += len(changes)
        print(
            "Windows · El primer control de navegación conserva tres diferencias en el tiempo indicado."
        )
    return remaining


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
        count += inspect_white(folder, run, win)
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
        len(rows) == 477
        and len(general) == 118
        and all(row[-1] == 0 for row in general)
    )
    if args.packages:
        viewer.check(RELEASE / HTML, rows)
    matched = sum(row[-1] == 0 for row in rows)
    print(
        f"{matched} de {len(rows)} parejas con el mismo RGB. 210 de color, 72 de escritorio, 57 de X11 y 138 de navegación con sus controles."
    )
    print(
        "Rust Anything mantiene entradas sin cobertura acreditada en ambas plataformas."
    )
    if args.strict:
        print(
            "Equivalencia estricta pendiente por selección de texto, fechas, firmas, tiempos, diagnóstico C2PA y discrepancias previas."
        )
    missing = {"windows", "linux", "macos"} - set(history.PACKAGES)
    if missing:
        print("Sin comprobación nativa en " + ", ".join(sorted(missing)))
    return int(args.strict and bool(count or missing))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar Python sin -O")
    sys.exit(main())
