"""Verify the JPEG reader and cache revision. --strict counts all unresolved differences."""

import argparse
import hashlib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
sys.path.insert(0, str(RUST))
from configuracion.comprobar import signing
from distribucion import comprobar as history
from lectura import comparador as viewer

read = history.read
manifest = history.manifest
RELEASE = RUST / "target" / viewer.RELEASE


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def settings(folder, run):
    current = read(folder / "ajustes.json")
    assert current["cli"] == run["cli"]
    assert not current["differences"]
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


def verify_reader(folder, run, win):
    def cases(name):
        return read(folder / (name + ".json"))

    def compare(result, n, differences):
        data = result["tests"]
        assert len(data) == n
        assert (
            sum(t["rust"] != t["python"] for t in data.values())
            == result["different"]
            == differences
        )
        return data

    def baseline(name, current, expected):
        earlier = compare(cases(name), len(current), expected)
        assert current.keys() == earlier.keys()
        for key, row in current.items():
            for field in ("input", "python"):
                assert earlier[key][field] == row[field], (name, key, field)
        return earlier

    small, large = cases("serie"), cases("ampliada")
    assert small["probe"] == large["probe"] and len(small["probe"]) == 64
    parts = []
    inputs = set()
    for data, n, distinct, photos in [(small, 514, 433, 58), (large, 2935, 1896, 8)]:
        rows = compare(data, n, 0)
        assert data["pillow"] == ("12.2.0" if win else "13.0.0")
        assert sum("shape" in row["rust"] for row in rows.values()) == photos
        assert len({row["input"] for row in rows.values()}) == distinct
        for row in rows.values():
            assert not row["warnings"]
            field = row["rust"]
            if "error" in field:
                assert field["error"]
            else:
                assert len(field["sha256"]) == 64 and field["shape"][-1] == 3
            inputs.add(row["input"])
        parts.append(rows)
    assert len(inputs) == 2232
    baseline("antes", parts[0], 396 if win else 408)
    baseline("prueba1", parts[0], 3)
    baseline("simd", parts[0], 0)
    baseline("amp1", parts[1], 1)
    baseline("amp2", parts[1], 0)
    cli = cases("cli")
    assert cli["cli"] == run["cli"]
    tests = compare(cli, 25, 0)
    baseline("antes-cli", tests, 13 if win else 14)
    assert sum(v["rust"]["code"] == 0 for v in tests.values()) == 9
    for name, row in tests.items():
        assert row["input"] == parts[0][name + " ñ.JPG"]["input"]
        result = row["rust"]
        if result["code"] == 0:
            assert (
                set(result["files"]) == {"linear.tiff", "result.tiff"}
                and result["stdout"]
            )
        else:
            assert result["code"] == 2 and result["stderr"] and not result["files"]
    old, new = cases("cache-antes"), cases("cache")
    assert old["probe"] != new["probe"] and new["cli"] == run["cli"]
    assert old["originals"] == new["originals"] and len(new["originals"]) == 3
    for test in (old, new):
        assert test["before"] == test["cancelled"] == test["final"] == 3
        assert (
            test["cold"] == [False] * 3 and test["warm"] == test["reuse"] == [True] * 3
        )
        assert test["other_preserved"]
    assert old["after"] == 3 and old["regenerated"] == [True] * 3
    assert new["after"] == 0 and new["regenerated"] == [False] * 3
    assert new["status"] == "Caché limpiada: 1 carpetas, 6 archivos."
    print(
        "JPEG 3449/3449 (2232 contenidos distintos), 25/25 procesos, 18 TIFF y limpieza de las tres vistas."
    )


def signatures(folder, run):
    doc = read(folder / "repetir.json")
    assert doc["cli_sha256"] == run["cli"] and doc["desktop_sha256"] == run["desktop"]
    assert set(doc["tests"]) == {
        "ps256",
        "ps384",
        "ps512",
        "es256",
        "es384",
        "es512",
        "ed25519",
    }
    pairs = {"python1-python2", "rust1-rust2", "python1-rust1", "python2-rust2"}
    files = {
        "render/a.tiff",
        "render/a.tiff.probraw.proof.json",
        "render/batch_manifest.json",
    }
    count = 0
    for algorithm, trial in doc["tests"].items():
        assert trial["originals_unchanged"] and trial["delegations"] == 0
        runs = trial["records"]
        assert set(runs) == {"rust1", "rust2", "python1", "python2"}
        sample = runs["python1"]["verified"]["image"]
        assert sample["bits"] == 16 and sample["dimensions"] == [16, 24, 3]
        for rec in runs.values():
            assert rec["exit"] == 0 and rec["stamps"] == 1
            verification = rec["verified"]
            assert verification["image"] == sample
            assert (
                verification["status"] == "signed"
                and verification["algorithm"].lower() == algorithm
            )
            assert all(
                verification[field]
                for field in (
                    "timestamp",
                    "link_matches",
                    "actions_match",
                    "proof_regenerated",
                    "untrusted_only",
                )
            )
            assert set(verification["checks"]) == {"c2pa", "proof"}
            assert all(v["exit"] == 0 for v in verification["checks"].values())
        assert set(trial["differences"]) == pairs
        for key, diff in trial["differences"].items():
            a, b = (runs[k] for k in key.split("-"))
            assert a["stdout"] != b["stdout"] and a["stderr"] == b["stderr"]
            assert a["outputs"].keys() == b["outputs"].keys()
            assert {
                k for k in a["outputs"] if a["outputs"][k] != b["outputs"][k]
            } == files
            assert set(diff) == files | {"stdout"}
            assert set(diff["render/batch_manifest.json"]) == {
                ".entries[0].output_sha256",
                ".entries[0].proof_sha256",
            }
            fields = set(diff["render/a.tiff.probraw.proof.json"])
            assert fields - {".generated_at_utc"} == {
                ".c2pa.status.output_sha256_after_signing",
                ".signature.signed_payload_sha256",
                ".signature.value",
                ".subject.output_tiff.sha256",
            }
            count += 1
    print(
        f"C2PA. {count} pares con firma diferente, incluidas las repeticiones de cada programa. Mismos píxeles y perfil."
    )
    return count


def native_builds(folder, run, win):
    pair = read(folder / "entorno.json")
    assert pair["rejected"] == "WITH_SIMD"
    assert pair["jpeg_header"] != pair["rejected_header"]
    assert len(pair["turbojpeg"]) == 64
    assert pair["files"] == [49 if win else 90] * 2
    for name, key in [("probraw-local", "cli"), ("probraw-desktop", "desktop")]:
        first, second = pair["executables"][name]
        assert first == run[key] and (first != second) == win
    diff = pair["different"]
    assert (pair["manifest"][0] != pair["manifest"][1]) == win
    if win:
        assert set(diff) == {"probraw-local.exe", "probraw-desktop.exe"}
        for row in diff.values():
            assert row["other_bytes"] == 0 and set(row) == {
                "TimeDateStamp",
                "CheckSum",
                "other_bytes",
            }
            for field, positions in [
                ("TimeDateStamp", [136, 137]),
                ("CheckSum", [216, 217]),
            ]:
                assert [v[0] for v in row[field]] == positions and all(
                    a != b for _, a, b in row[field]
                )
    else:
        assert not diff
    print(f"Al repetir la compilación local difieren {len(diff)} archivos.")
    return len(diff)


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
    assert len(set(checks["cargo"]["uitest"])) == (45 if win else 46)
    for label in ["testjpeg12", "testchart-rs"]:
        assert len(set(checks["cargo"][label])) == 4
    assert checks["clippy"] == dict.fromkeys(
        ["applint", "desktoplint", "clippyjpeg12", "clippychart-rs"], True
    )
    obligations = checks["obligations"]
    assert obligations["attested"] == obligations["waived"] == 0
    count = sum(obligations["uncovered"].values())
    print(
        system,
        f"{len(payload)} archivos. Rust Anything mantiene {count} entradas pendientes.",
    )
    count += native_builds(folder, run, win) + signatures(folder, run)
    verify_reader(folder, run, win)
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
        RUST / "configuracion",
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
        viewer.check(RELEASE / viewer.VIEWER)
    pending = sum(
        check_release(name, hashes, opts.packages) for name in ("windows", "linux")
    )
    rows = list(viewer.records())
    assert len(rows) == 130
    differences = sum(r[-1] > 0 for r in rows)
    print(f"{len(rows) - differences}/{len(rows)} parejas de ventanas idénticas.")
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
