"""Verify the new desktop packages and session recovery across processes."""

import argparse
import hashlib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
sys.path[:0] = [str(RUST), str(RUST.parent)]
from carpetas.comprobar import check_trial
from configuracion.comprobar import signing
from distribucion import comprobar as history
from instalacion import comprobar as installation
from reinicio.comparar import HTML, RELEASE, read, records, viewer


def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def origin():
    previous = RUST / "monitor/sources.json"
    assert (
        digest(previous)
        == "f170e23e9285279186b7a22b4bfa9fb8d47a11258c4938c67eb0888bf28df432"
    )
    before = read(previous)
    after = read(HERE / "sources.json")
    assert set(after) - set(before) == {
        "rust/desktop/src/startup.inc",
        "rust/monitor/SHA256SUMS",
    }
    assert not set(before) - set(after)
    assert {k for k in before if before[k] != after[k]} == {
        "rust/HANDOFF.md",
        "rust/README.md",
        "rust/desktop/README.md",
        "rust/desktop/build.rs",
        "rust/desktop/src/browser.rs",
        "rust/desktop/src/main.rs",
        "rust/desktop/src/preferences.h",
        "rust/desktop/src/preferences.inc",
        "rust/desktop/src/project.inc",
        "rust/desktop/src/session.rs",
        "rust/desktop/src/session/profiles.rs",
        "rust/desktop/src/session/project.rs",
        "rust/desktop/src/thumbnail.rs",
        "rust/desktop/src/thumbnail/cache.rs",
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
    previous = RUST / "explorador/results" / system
    before = read(previous / "checks.json")["tests2"]["ok"]
    additions = {
        "browser::tests::temporary_entries_are_rejected_without_excluding_similarly_named_folders",
        "browser::tests::startup_resolves_an_existing_project_and_accepts_legacy_manifests",
        "thumbnail::tests::small_rgb_tiles_match_the_first_linear_resize",
        "browser::tests::recent_paths_use_the_same_ascii_json_as_the_qt_settings",
    }
    assert success["ok"] == sorted(set(before) | additions)
    assert len(success["ok"]) == (83 if win else 84)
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
    old = read(folder / "anterior.json")
    baseline = next(
        iter(read(RUST / "explorador/results" / folder.name / "packages.json").values())
    )["run"]
    assert current["probe"] not in (run["desktop"], old["probe"])
    for key in ["desktop", "cli"]:
        assert current[key] == run[key]
        assert old[key] == baseline[key]
    previous = old["cases"]
    assert len(previous) == 8
    for step in ("reiniciar", "cruzada", "antigua"):
        assert [previous[step][s]["state"]["queue"] for s in ("python", "rust")] == [
            2,
            0,
        ]
    assert ".state.tiff_maxworkers" in previous["guardar"]["session_differences"]
    assert (
        sum(s["pixels"] == 0 for c in previous.values() for s in c["screens"].values())
        == 9
    )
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
    assert list(previous) == list(cases)[:8]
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


def inspect_history(folder, win):
    early = read(folder / "ini.json")
    for revision, expected in [
        (
            "antes",
            {"guardar", "reiniciar", "cruzada", "antigua"}
            | ({"perdida", "temporal"} if win else set()),
        ),
        ("orden", {"perdida", "temporal"} if win else set()),
    ]:
        tests = early[revision]["cases"]
        assert len(tests) == 10
        assert {k for k, c in tests.items() if c["python"] != c["rust"]} == expected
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
    if win:
        timing = read(folder / "tiempos_previos.json")
        for name, side, table in (
            ("normal", "python", "direct"),
            ("reves", "control", "control"),
        ):
            for stage in ("grupo", "revelada", "cola"):
                assert timing[name]["elapsed"][stage][side] == "Ultimo ajuste: -- ms"
                assert timing[name][table][stage]["bounds"] == [1221, 881, 1398, 898]
                assert timing[name][table][stage]["pixels"] == 627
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
        count += inspect_history(folder, win)
    rows = list(records())
    general = [r for r in rows if " · Carpetas" not in r[0]]
    assert (
        len(rows) == 290
        and len(general) == 178
        and all(row[-1] == 0 for row in general)
    )
    if args.packages:
        viewer.check(RELEASE / HTML, rows)
    matched = sum(row[-1] == 0 for row in rows)
    print(
        f"{matched} de {len(rows)} parejas con el mismo RGB. 60 de arranque, 72 de escritorio, 46 de X11 y 112 de navegación con sus controles."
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
