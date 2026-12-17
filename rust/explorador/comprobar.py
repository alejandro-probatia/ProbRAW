"""Verify the new desktop packages and the recorded menu and navigation comparisons."""

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
sys.path[:0] = [str(RUST), str(RUST.parent)]
from carpetas.comprobar import check_trial
from configuracion.comprobar import signing
from distribucion import comprobar as history
from explorador.comparar import HTML, RELEASE, read, records, viewer
from instalacion import comprobar as installation


def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def origin():
    earlier = read(HERE / "origen.json")
    assert (
        earlier["archive"]
        == "3dadf2a6921d6b85202828b3088afff1c2b448a44bd1d78b09974fa7e86da44b"
    )
    now = read(RUST / "monitor/sources.json")
    baseline = {
        p: val for p, val in now.items() if not p.startswith("rust/explorador/")
    }
    changed = earlier["previous"]
    assert set(changed) == {
        "rust/desktop/src/widgets.cpp",
        "rust/carpetas/comprobar.py",
        "rust/HANDOFF.md",
        "rust/desktop/README.md",
        "rust/README.md",
    }
    assert all(baseline[name] != before for name, before in changed.items())
    baseline.update(changed)
    raw = (json.dumps(baseline, indent=2) + "\n").encode()
    assert hashlib.sha256(raw).hexdigest() == earlier["sources"]
    prior = RUST / "monitor"
    for path, sha in earlier["observations"].items():
        assert digest(prior / path) == sha
    assert {
        p.relative_to(prior).as_posix()
        for p in (prior / "results").rglob("*")
        if p.is_file()
    } == set(earlier["observations"])


def menus(data, win, run, probe):
    assert data["cli"] == run["cli"] and data["probe"] == probe
    states = data["rust"]
    assert states == data["python"]
    sep = "\\" if win else "/"

    def path(name):
        return sep.join(("$ROOT", "Ensayo", name))

    org = path("01_ORG")
    other = path("Directorio ñ")
    empty = path("vacia")
    dest = path("02_DRV")
    tests = {
        "elegida": (
            other,
            org,
            other,
            "Carpeta abierta en el explorador del sistema: " + other,
        ),
        "cancelar": (dest, org, None, ""),
        "fallida": (
            dest,
            org,
            org,
            "No se pudo abrir el explorador del sistema para: " + org,
        ),
        "retirada": (empty, empty, None, "Directorio no encontrado: " + empty),
        "ausente": (empty, empty, None, ""),
    }
    assert set(states) == set(tests) | {"larga", "originales"}
    for key, (selected, active, request, status) in tests.items():
        assert states[key] == {
            "text": "Abrir en el explorador del sistema",
            "enabled": key != "ausente",
            "active": active,
            "selected": selected,
            "calls": [] if request is None else [[True, request]],
            "status": status,
        }
    assert set(data["screens"]) == {"menu-" + k for k in tests} | {
        "larga",
        "originales",
    }
    for name, row in data["screens"].items():
        assert row["pixels"] == 0 and row["bounds"] is None
        if not name.startswith("menu-"):
            assert row["dimensions"] == [[1440, 900]] * 2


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
    failed = checks["uitest"]
    success = checks["tests2"]
    assert failed["blas"] == len(failed["failed"]) == 3
    assert all(n.startswith("editor::mtf::tests::") for n in failed["failed"])
    assert (
        sorted(failed["failed"] + failed["ok"]) == success["ok"]
        and not success["failed"]
        and not success["blas"]
    )
    previous = RUST / "monitor/results" / system
    assert success["ok"] == read(previous / "checks.json")["cargo"]["uitest"]
    assert len(success["ok"]) == (79 if win else 80)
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


def check(system, hashes, packages):
    folder = HERE / "results" / system
    win = system == "windows"
    run = distribution(folder, hashes, packages, win)
    views = read(folder / "visual.json")
    assert set(views) == set(viewer.SIZES)
    for data in views.values():
        assert len(data["windows"]) == 12 and not data["differences"]
        assert not any(s["different_pixels"] for s in data["windows"].values())
    menu = read(folder / "menu.json")
    probe = menu["probe"]
    assert len(bytes.fromhex(probe)) == 32 and probe != run["desktop"]
    menus(menu, win, run, probe)
    tests = [("carpetas", False), ("carpetas_inversa", True)]
    if win:
        menus(read(folder / "menu_largo.json"), win, run, probe)
        first = read(folder / "menu_antes.json")
        assert first["probe"] != probe
        assert {k for k, v in first["python"].items() if v != first["rust"][k]} == {
            "fallida"
        }
        assert {k for k, v in first["screens"].items() if v["pixels"]} == {
            "larga",
            "originales",
        }
        tests.extend(
            [
                ("carpetas_larga", False),
                ("carpetas_larga_inversa", True),
                ("carpetas_repetida", True),
            ]
        )
    count = 0
    for name, reverse in tests:
        data = read(folder / (name + ".json"))
        missing = win and name == "carpetas_inversa"
        count += check_trial(data, reverse, run["cli"], probe, missing_time=missing)
        assert not any(row["pixels"] for row in data["aligned"].values())
        assert {key for key, v in data["screens"].items() if v["pixels"]} == {
            "grupo",
            "revelada",
            "cola",
        }
        assert all(data["direct"].values())
    print(
        f"{system} · {len(tests)} recorridos, {len(tests) * 2} TIFF exactos. El menú, las rutas y los avisos coinciden. Se conservan {count} diferencias directas de duración o documentos."
    )
    return count


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packages", action="store_true")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    subprocess.run(
        [sys.executable, RUST / "monitor/comprobar.py"],
        cwd=RUST.parent,
        check=True,
        stdout=subprocess.PIPE,
    )
    history.prior.receipts(HERE, history.manifest(HERE / "SHA256SUMS"))
    origin()
    hashes = history.manifest(HERE / "paquetes.sha256")
    assert set(hashes) == {history.WIN, history.SETUP, history.LINUX, history.DEB, HTML}
    if args.packages:
        history.prior.receipts(RELEASE, hashes)
    unresolved = sum(
        check(system, hashes, args.packages) for system in ("windows", "linux")
    )
    rows = list(records())
    assert len(rows) == 344
    assert sum(bool(row[-1]) for row in rows) == 23
    assert not any(row[-1] for row in rows if " · Carpetas" not in row[0])
    if args.packages:
        viewer.check(RELEASE / HTML, rows)
    print(
        "321 de 344 comparaciones idénticas. 21 diferencias de duración y dos vistas anteriores de miniaturas en carga."
    )
    print("La equivalencia estricta y macOS siguen pendientes.")
    return int(args.strict and (unresolved != 0 or "macos" not in history.PACKAGES))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar Python sin -O")
    sys.exit(main())
