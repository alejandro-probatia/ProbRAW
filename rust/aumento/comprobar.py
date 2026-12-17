"""Check the desktop packages, viewer interaction, browsing and session recovery."""

import argparse
import hashlib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
sys.path[:0] = [str(RUST), str(RUST.parent)]
from aumento.comparar import HTML, RELEASE, read, records, viewer
from carpetas.comprobar import check_trial
from configuracion.comprobar import signing
from distribucion import comprobar as history
from instalacion import comprobar as installation


def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def origin():
    previous = RUST / "reinicio/sources.json"
    assert (
        digest(previous)
        == "a7980e9547c11a9015daef0d113f3b59189d421ce0177ee23346f92b2fd7eb66"
    )
    before = read(previous)
    after = read(HERE / "sources.json")
    assert set(after) - set(before) == {
        "rust/desktop/src/viewport.inc",
        "rust/desktop/src/viewport.rs",
        "rust/reinicio/SHA256SUMS",
    }
    assert not set(before) - set(after)
    assert {k for k in before if before[k] != after[k]} == {
        "rust/HANDOFF.md",
        "rust/README.md",
        "rust/desktop/README.md",
        "rust/desktop/build.rs",
        "rust/desktop/src/editor.rs",
        "rust/desktop/src/editor/tone_histogram.rs",
        "rust/desktop/src/main.rs",
        "rust/desktop/src/tests.rs",
        "rust/desktop/src/widgets.cpp",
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
    previous = RUST / "reinicio/results" / system
    before = read(previous / "checks.json")["tests2"]["ok"]
    additions = {
        "viewport::tests::scale_limits_are_relative_to_the_cropped_image",
        "viewport::tests::dragging_stops_at_the_exact_edge_without_moving_the_fitted_axis",
        "viewport::tests::grid_uses_the_display_scale_and_requires_unrotated_pixels",
        "viewport::tests::comparison_shares_relative_zoom_across_unequal_panes",
        "editor::tests::interactive_view_keeps_the_full_source_and_discards_stale_resizes",
    }
    assert success["ok"] == sorted(set(before) | additions)
    assert len(success["ok"]) == (88 if win else 89)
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


def inspect_boot(folder, run, win):
    current = read(folder / "inicio.json")
    assert current["probe"] != run["desktop"]
    for key in ["desktop", "cli"]:
        assert current[key] == run[key]
    cases = current["cases"]
    assert list(cases) == [
        "guardar",
        "reiniciar",
        "cruzada",
        "carpeta",
        "perdida",
        "temporal",
        "invalida",
        "antigua",
        "enfoque",
        "paneles",
    ]
    saved = cases["guardar"]
    count = 0
    for name, row in cases.items():
        p, r = row["python"], row["rust"]
        for key in ("state", "settings", "before", "after"):
            assert p[key] == r[key] and not row[key + "_differences"], (
                folder.name,
                name,
                key,
            )
        assert set(row["screens"]) == {"sesion", "ajustar", "cola"}
        for k, shot in row["screens"].items():
            assert shot["dimensions"][0] == shot["dimensions"][1]
            assert shot["pixels"] == 0 and shot["bounds"] is None, (
                folder.name,
                name,
                k,
            )
            assert shot["rgb"][0] == shot["rgb"][1]
        assert p["ini"] == r["ini"] and len(bytes.fromhex(p["ini"])) == 32
        state = p["state"]
        settings = p["settings"]
        assert state["startTab"] == 0 and state["startStatus"] == "Listo"
        assert settings["layout/version"] == "5"
        for key in [
            "window/geometry",
            "window/state",
            "layout/raw_splitter",
            "layout/viewer_splitter",
            "layout/compare_splitter",
        ]:
            assert len(bytes.fromhex(settings[key])) == 32
        assert state["witness"] is False
        moved = name in ("guardar", "reiniciar", "cruzada")
        assert state["thumb"] == (164 if moved else 132 if name == "perdida" else 220)
        assert state["overlay"] != moved
        assert state["workers"] == (3 if name == "antigua" else 0)
        if name in ("reiniciar", "cruzada"):
            for side, other in (("python", "rust"), ("rust", "python")):
                writer = side if name == "reiniciar" else other
                assert row[side]["initial"] == saved[writer]["session"]
                assert row[side]["before"] == saved[writer]["after"]
            assert state["startThumb"] == 164
            assert not state["startWitness"] and not state["startOverlay"]
            for key in (
                "horizontal",
                "vertical",
                "grid",
                "recent",
                "queue",
                "session",
                "root",
                "input",
                "output",
                "notes",
                "info",
                "name",
            ):
                assert state[key] == saved["python"]["state"][key]
        else:
            assert p["initial"] == r["initial"] and not p["before"]
        if moved or name == "antigua":
            assert state["session"] == state["root"] == settings["session/last_root"]
            assert state["session"].endswith("Proyecto ñ")
            assert state["queue"] == 2 and state["files"] == [
                "01_Azul.png",
                "02_Verde.png",
            ]
            assert (state["name"], state["info"], state["notes"]) == (
                "Óptica y color",
                "D50",
                "Serie A",
            )
            assert state["folder"] == state["input"] and state["input"].endswith(
                "01_ORG"
            )
            assert state["output"].endswith("02_DRV") and len(state["recent"]) == 1
            if name != "guardar":
                assert state["startSession"] == state["session"]
            assert p["workers"] == r["workers"] == state["workers"]
            assert len(p["after"]) == 2 and all(
                tile[0] == [96, 72] for tile in p["after"].values()
            )
            if p["session"] != r["session"]:
                assert row["session_differences"] == [".metadata.updated_at"]
                count += 1
            else:
                assert not row["session_differences"]
            assert row["control"] == {
                "session": r["session"],
                "state": True,
                "settings": True,
                "tiles": True,
                "ini": r["ini"],
            }
        else:
            assert not state["session"] and state["queue"] == 0 and not state["files"]
            assert "session/last_root" not in settings
            assert state["folder"].endswith(
                "Cuenta" if name in ("temporal", "perdida") else "Personal"
            )
            assert (
                not row["session_differences"]
                and p["session"] == r["session"] == p["initial"]
                and not p["after"]
            )
    assert cases["enfoque"]["python"]["state"]["horizontal"][::2] == [0, 0]
    assert all(cases["paneles"]["python"]["state"]["horizontal"])
    print(
        f"{folder.name} · 10 recorridos de arranque, 30 vistas idénticas. {count} diferencias directas en fechas. Cuatro sesiones exactas con la hora común."
    )
    return count


def inspect_zoom(folder, run, win):
    current = read(folder / "zoom.json")
    old = read(folder / "anterior.json")
    prior = next(
        iter(read(RUST / "reinicio/results" / folder.name / "packages.json").values())
    )["run"]
    for key in ("cli", "desktop"):
        assert old[key] == prior[key] and current[key] == run[key]
    assert len({current["probe"], old["probe"], run["desktop"], prior["desktop"]}) == 4
    assert (
        old["input"]
        == current["input"]
        == (
            "afefd94a01d206b77c6b6abf90641f2fc318139b4739a11dc0c94a10702797e3"
            if win
            else "3d1f86e248f33f89ad6884b212131a148c929980c2437f31b9d69b06422e6830"
        )
    )
    assert (
        old["steps"]
        == current["steps"]
        == "0072121c1e67899c1a940e49a6414f83fa9a56c89cb8d53785ece1ac7f3af1a3"
    )
    assert len(old["differences"]) == 40 and not current["differences"]
    assert sum(not v["pixels"] for v in old["screens"].values()) == 7
    assert old["rust"]["movimiento"]["selected"] == 1
    states = current["rust"]
    assert states == current["python"] == old["python"] and len(states) == 40
    assert not any(state["selected"] for state in states.values())
    assert states["texto"]["text"] == "A B"
    assert (
        states["escala_real"]["label"] == "100%"
        and states["escala_real"]["solo"]["scale"] == 1_000_000
    )
    assert states["inicio"] == states["final"]
    assert states["arrastre"]["solo"]["rect"] != states["ampliacion"]["solo"]["rect"]
    assert states["par_arrastrar"]["antes"] != states["par_rueda"]["antes"]
    assert states["par_arrastrar"]["despues"] == states["par_rueda"]["despues"]
    assert states["herramienta"]["tool"]
    assert [
        states[k]["solo"]["cursor"]
        for k in ("espacio", "mano", "movimiento", "herramienta")
    ] == [17, 18, 17, 2]
    assert (
        states["anterior_rejilla"]["solo"]["scale"]
        < 8_000_000
        <= states["rejilla"]["solo"]["scale"]
        < 16_000_000
        <= states["rejilla_alta"]["solo"]["scale"]
    )
    assert len(current["screens"]) == len(old["screens"]) == 44
    for name, state in states.items():
        for side in ("antes", "despues") if "antes" in state else ("solo",):
            key = name + "-" + side
            row = current["screens"][key]
            assert row["dimensions"] == [state[side]["size"]] * 2
            assert not row["pixels"] and row["bounds"] is None
            assert row["rgb"][0] == row["rgb"][1]
            assert row["python"] == row["rust"] == old["screens"][key]["python"]
    print(
        f"{folder.name} · 40 estados de interacción coinciden. El visor pasa de 7 a 44 parejas RGB idénticas de 44."
    )
    if win:
        return 0
    data = read(folder / "pantalla.json")
    prev = read(folder / "pantalla_anterior.json")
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


def inventory_count(folder, win):
    inventory = read(folder / "obligaciones.json")
    assert (
        inventory["exit"] == 1 and not inventory["waived"] and not inventory["attested"]
    )
    assert inventory["uncovered"] == {
        "command": 14 if win else 15,
        "env": 26,
        "error-path": 233,
        "export": 847,
        "flag": 168,
    }
    assert inventory["total"] == sum(inventory["uncovered"].values())
    return inventory["total"]


def inspect_folders(folder, run):
    different = 0
    probe = None
    for name in ("normal", "reves"):
        data = read(folder / (name + ".json"))
        if probe is None:
            probe = data["probe"]
            assert len(bytes.fromhex(probe)) == 32 and probe != run["desktop"]
        different += check_trial(data, name == "reves", run["cli"], probe)
        assert not any(row["pixels"] for row in data["aligned"].values())
        assert {k for k, v in data["screens"].items() if v["pixels"]} <= {
            "grupo",
            "revelada",
            "cola",
        }
    print(
        f"{folder.name} · 28 estados de selección, cuatro TIFF y dos informes del panel idénticos. {different} diferencias directas de duración o documentos."
    )
    return different


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packages", action="store_true")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    for folder in (
        HERE,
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
        count += inspect_boot(folder, run, win)
        count += inspect_folders(folder, run)
        count += inspect_zoom(folder, run, win)
        count += inventory_count(folder, win)
    rows = list(records())
    general = [
        r for r in rows if " · Carpetas" not in r[0] and "Visor y duración" not in r[0]
    ]
    assert (
        len(rows) == 389
        and len(general) == 266
        and all(row[-1] == 0 for row in general)
    )
    if args.packages:
        viewer.check(RELEASE / HTML, rows)
    matched = sum(row[-1] == 0 for row in rows)
    print(
        f"{matched} de {len(rows)} parejas con el mismo RGB. 88 del visor, 60 de arranque, 72 de escritorio, 57 de X11 y 112 de navegación con sus controles."
    )
    print(
        "Rust Anything mantiene entradas sin cobertura acreditada en ambas plataformas."
    )
    missing = {"windows", "linux", "macos"} - set(history.PACKAGES)
    if missing:
        print("Sin comprobación nativa en " + ", ".join(sorted(missing)))
    return int(args.strict and bool(count or missing))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar Python sin -O")
    sys.exit(main())
