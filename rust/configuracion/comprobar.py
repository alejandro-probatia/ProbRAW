"""Verify the settings revision. --strict counts all unresolved differences."""

import argparse
import hashlib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
sys.path.insert(0, str(RUST))
from configuracion import comparador as viewer
from distribucion import comprobar as history

read = history.read
manifest = history.manifest
RELEASE = RUST / "target" / viewer.RELEASE


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def settings(folder, run):
    before = read(folder / "antes.json")
    assert not before["checks"]["rust"]["identity"]["encrypted"]
    assert all(v["pixels"] > 0 for v in before["screens"].values())
    current = read(folder / "ajustes.json")
    assert current["cli"] == run["cli"]
    assert current["probe"] != before["probe"] and not current["differences"]
    assert current["checks"]["python"] == current["checks"]["rust"]
    state = current["checks"]["rust"]
    assert state["pages"] == ["General", "Firma / C2PA", "Vista previa / monitor"]
    assert state["language"] == [1, False, "es"]
    assert state["masked"] and not state["initial_password"]
    assert (
        state["initial_signer"] == "Firma previa"
        and state["initial_algorithm"] == "ps384"
    )
    assert state["initial"] == state["system_off"] == state["system"] == [True, False]
    assert state["manual"] == state["reopen"]["restored"] == [False, True]
    assert (
        state["cancel_cache"]
        and state["clear_cache"] == "Caché limpiada: 3 carpetas, 3 archivos."
    )
    assert state["reopened"] and state["secret_retained"] and state["stable_pair"]
    assert state["fingerprint_match"] and state["identity_paths"]
    assert all(
        state["identity"][k]
        for k in ("encrypted", "wrong_password_rejected", "pair", "public_settings")
    )
    assert [r[0] for r in state["messages"]] == [
        "Limpiar caché",
        "Limpiar caché",
        "Identidad Proof generada",
        "Identidad Proof existente",
    ]
    reopen = state["reopen"]
    assert not reopen["initial_password"] and reopen["identity_paths"]
    assert (
        reopen["initial_signer"] == "Prueba Álvarez"
        and reopen["initial_algorithm"] == "es384"
    )
    assert reopen["restored_path"] == "Perfil de prueba.icc"
    assert (
        reopen["restored_tsa"] == "http://127.0.0.1:1/prueba"
        and reopen["restored_agent"] == "Laboratorio ñ"
    )
    for label in viewer.SCREENS:
        image = current["screens"][label]
        assert (
            state[label + "_controls"]
            and image["pixels"] == 0
            and image["size"] == [[760, 620]] * 2
        )


def signing(folder, run):
    d = read(folder / "firmas.json")
    assert (d["cli_sha256"], d["desktop_sha256"]) == (run["cli"], run["desktop"])
    assert d["source_sha256"] == digest(RUST / "desktop/src/widgets.cpp")
    assert d["actions_sha256"] == digest(RUST / "signing/dialog.inc")
    assert set(d["tests"]) == {"local", "external"}
    for kind, test in d["tests"].items():
        observed = test["observed"]
        assert (
            test["originals_unchanged"]
            and test["stamps"] == 3
            and test["delegations"] == 0
        )
        assert (
            test["sidecar_outputs"] == 2
            and observed["row"] == "done"
            and observed["prefs_saved"]
        )
        assert (
            observed["masked"]
            and observed["inspected"]
            and not observed["window_shown"]
        )
        if kind == "external":
            assert test["secret_absent"] and observed["encrypted_proof"]
        assert set(test["outputs"]) == {"single.tiff", "raw.tiff", "batch/02.tiff"}
        for row in test["outputs"].values():
            assert row["c2pa"]["exit"] == row["proof"]["exit"] == 0


def check_release(system, hashes, packages):
    folder = HERE / "results" / system
    win = system == "windows"
    ext = ".exe" if win else ""
    payload = manifest(folder / "payload.sha256")
    results = read(folder / "packages.json")
    assert results.keys() == history.PACKAGES[system].keys()
    run = next(iter(results.values()))["run"]
    assert len(payload) == run["files"] == (678 if win else 208)
    assert (
        payload["probraw" + ext] == run["cli"]
        and payload["probraw-ui" + ext] == run["desktop"]
    )
    assert not any(
        n.lower().endswith((".py", ".pyc", ".pyd", ".pem", ".key", ".nef"))
        for n in payload
    )
    assert run["manifest"] == digest(folder / "payload.sha256")
    for kind, name in history.PACKAGES[system].items():
        assert results[kind] == {"sha256": hashes[name], "run": run}
        if packages:
            if kind == "deb":
                history.debian(
                    RELEASE / name,
                    {**payload, "SHA256SUMS": run["manifest"]},
                    folder / "control",
                )
            else:
                history.prior.archive(RELEASE / name, payload)
    if win:
        assert {r["OriginalFilename"] for r in read(folder / "resources.json")} == {
            "probraw-ui.exe",
            "probraw.exe",
        }
        if packages:
            exe = (RELEASE / history.SETUP).read_bytes()
            assert exe.startswith(b"MZ") and b"Inno Setup Setup Data (6.7.0)" in exe
    assert run["version"]["output"] == "probraw 0.4.4"
    assert run["gamut"]["counts"] == run["gamut"]["expected"]
    regression = read(folder / "regression.json")
    assert regression["cli"] == run["cli"] and regression["desktop"] == run["desktop"]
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
    assert (
        "Native matches: 40/40 (20 successful, 20 expected errors)" in checks["build"]
    )
    assert len(set(checks["cargo"]["apptest"])) == 43
    assert len(set(checks["cargo"]["uitest"])) == (44 if win else 45)
    assert checks["clippy"] == {"applint": True, "desktoplint": True}
    obligations = checks["obligations"]
    assert obligations["attested"] == obligations["waived"] == 0
    count = sum(obligations["uncovered"].values())
    print(
        system,
        f"{len(payload)} archivos. Rust Anything mantiene {count} entradas pendientes.",
    )
    settings(folder, run)
    signing(folder, run)
    history.windows_and_qt(folder)
    for name, prev in [("before", "imagenes"), ("base", "distribucion")]:
        file = name + ".json"
        assert digest(folder / file) == digest(RUST / prev / "results" / system / file)
    count += history.diagnostics(folder, run) + history.credentials(folder, run)
    count += history.history.execution(folder, system, run["cli"], run["desktop"])
    if not win:
        x = read(folder / "dialogo.json")
        assert (
            x["positions"]["python"] == x["positions"]["rust"]
            and len(x["positions"]["rust"]) == 5
        )
        assert x["gui"] == run["desktop"] and x["scale"] == 1 and x["dpi"] == 96
        assert read(folder / "general.json")["desktop"] == run["desktop"]
    return count


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packages", action="store_true")
    parser.add_argument("--strict", action="store_true")
    opts = parser.parse_args()
    for folder in [
        HERE,
        RUST / "distribucion",
        RUST / "imagenes",
        RUST / "muestras",
        RUST / "opciones",
        RUST / "perfiles",
        RUST / "interaccion",
        RUST / "mediciones",
        RUST / "plataformas",
    ]:
        history.prior.receipts(folder, manifest(folder / "SHA256SUMS"))
    history.prior.receipts(RUST.parent, read(HERE / "sources.json"))
    hashes = manifest(HERE / "paquetes.sha256")
    assert set(hashes) == {
        history.WIN,
        history.SETUP,
        history.LINUX,
        history.DEB,
        viewer.VIEWER,
    }
    if opts.packages:
        history.prior.receipts(RELEASE, hashes)
    pending = sum(
        check_release(name, hashes, opts.packages) for name in ("windows", "linux")
    )
    rows = list(viewer.records())
    current = [r for r in rows if "Antes" not in r[0] and "Primera" not in r[0]]
    first = [r for r in rows if "Primera" in r[0]]
    assert len(rows) == 176 and len(current) == 130 and not any(r[-1] for r in current)
    differences = sum(r[-1] > 0 for r in first)
    assert differences == 3
    assert all(
        r[1] == "1800x1020" and r[2] in {"empty", "cards", "table"}
        for r in first
        if r[-1]
    )
    print(
        "130/130 capturas de la serie final. Se conservan las tres diferencias de la primera pasada de Windows."
    )
    units = read(RUST / "units.json")
    assert len(units["units"]) == 18 and units["exact"] == 11942
    print(
        "Integridad verificada. Siguen abiertas la equivalencia estricta y la ejecución en macOS."
    )
    return int(
        opts.strict and bool(pending or differences or "macos" not in history.PACKAGES)
    )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O")
    sys.exit(main())
