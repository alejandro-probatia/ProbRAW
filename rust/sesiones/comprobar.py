"""Verify sessions, queues and TIFF compression. --strict counts all unresolved differences."""

import argparse
import hashlib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
sys.path.insert(0, str(RUST))
from configuracion.comprobar import signing
from distribucion import comprobar as history
from sesiones import comparador as viewer

read = history.read
manifest = history.manifest
RELEASE = RUST / "target" / viewer.RELEASE


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def project(folder, run, win):
    current = read(folder / "proyecto.json")
    before = read(folder / "inicial.json")
    assert current["cli"] == run["cli"] and current["probe"] != run["desktop"]
    assert (
        current["originals"] == before["originals"] and len(current["originals"]) == 8
    )
    for part in ["checks", "saved"]:
        assert (
            current[part]["python"] == before[part]["python"] == current[part]["rust"]
        )
        assert before[part]["rust"] != before[part]["python"]
    data = current["checks"]["rust"]
    assert (
        set(data)
        == set(current["screens"])
        == set(before["screens"])
        == set(viewer.SCREENS)
    )
    for label, record in data.items():
        first = label in ("abrir", "lista")
        assert len(record) == 20 and record["editable"] and not record["apply"]
        assert (record["threads"], record["compression"]) == (
            (5, "zstd") if first else (3, "zip")
        )
        assert record["name"] == "Estudio" and len(record["recent"]) == 1
        assert record["source"] == record["charts"] == record["folder"]
        assert record["source"].endswith("Toma ñ") and record["recipe"].endswith(
            "base.yml"
        )
        assert record["icc"].endswith("Perfil propio.icm")
        assert record["destination"].endswith("Sala uno" if first else "Exportar ñ")
        names = [row[0].replace("\\", "/").split("/")[-1] for row in record["items"]]
        assert names == ([] if label == "abrir" else ["01.TIF", "02.JpEg", "03.png"])
        screen = current["screens"][label]
        assert screen["dimensions"] == [[1440, 922 if win else 900]] * 2
        assert screen["pixels"] == 0 and screen["bounds"] is None
        original = before["screens"][label]
        assert (
            (
                original["dimensions"] == [[1440, 922], [1440, 900]]
                and original["pixels"] == -1
            )
            if win
            else original["pixels"] > 0
        )
    saved = current["saved"]["rust"]
    assert len(saved["state"]) == 8 and len(saved["queue"]) == 3
    assert saved["metadata"] == {
        "name": "Estudio",
        "illumination_notes": "D50",
        "capture_notes": "Óptica D50 · segunda toma",
    }
    assert [r["source"] for r in saved["queue"]] == [
        r[0] for r in data["cola"]["items"]
    ]
    report = read(folder / "tiff.json")
    assert report["probe"] == current["probe"] and report["cli"] == current["cli"]
    tests = report["results"]
    assert report["cpus"] > 0 and len(tests) == 30
    assert {(c["mode"], c["codec"], c["requested"]) for c in tests} == {
        (mode, codec, n)
        for mode in ("batch", "single")
        for codec in ("none", "lzw", "jpeg", "zip", "zstd")
        for n in (0, 1, 3)
    }
    hashes = {}
    for c in tests:
        compressed = c["codec"] != "none"
        expected = c["requested"] or None
        if c["mode"] == "batch":
            expected = (expected or report["cpus"]) if compressed else None
        assert c["workers"] == expected and c["proof"]
        assert c["strips"] > 1 if compressed else c["strips"] == 1
        assert (
            c["python"]
            == c["rust"]
            == hashes.setdefault((c["mode"], c["codec"]), c["rust"])
        )
    print(
        "5 estados de sesión, 100 valores, 30 TIFF y 30 verificaciones Proof correctos."
    )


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
    assert len(set(checks["cargo"]["apptest"])) == 44
    assert len(set(checks["cargo"]["uitest"])) == (47 if win else 48)
    assert len(set(checks["cargo"]["striptest"])) == 9
    assert {
        "configured_concurrency_and_strip_order",
        "partial_codec_failure_is_not_published",
        "lossless_outputs_identical_across_thread_counts",
    } <= set(checks["cargo"]["striptest"])
    assert checks["clippy"] == dict.fromkeys(
        ["applint", "desktoplint", "corelint"], True
    )
    obligations = checks["obligations"]
    assert obligations["attested"] == obligations["waived"] == 0
    count = sum(obligations["uncovered"].values())
    print(
        system,
        f"{len(payload)} archivos. Rust Anything mantiene {count} entradas pendientes.",
    )
    assert (
        "missing_raw_in_mtf_is_an_io_error_and_creates_no_output"
        in checks["cargo"]["apptest"]
    )
    project(folder, run, win)
    for first in (True, False):
        raw = read(folder / ("ausente_antes.json" if first else "ausente.json"))
        assert (raw["cli"] != run["cli"]) == first
        assert set(raw["results"]) == {"falta.NEF", "carpeta ausente/óptica.nef"}
        for r in raw["results"].values():
            assert r["exit"] == 2 and r["stdout"] == "" and r["outputs"] == []
            expected = r["python"]
            assert (
                expected
                == "ERROR: Fallo de decodificacion RAW con LibRaw/rawpy: b'Input/output error'"
                + ("\r\n" if win else "\n")
            )
            assert sum(r["rust"].values()) == 100
            if first and not win:
                assert set(r["rust"]) == {
                    expected,
                    expected.replace(
                        "Input/output error", "Image too big for processing"
                    ),
                }
            else:
                assert r["rust"] == {expected: 100}
    waits = read(folder / "reposo.json")
    assert set(waits) == set(viewer.SIZES)
    assert all(
        v["after"] == "Listo" and 0 <= v["wait_ms"] < 8100 for v in waits.values()
    )
    print(
        "Las dos rutas inexistentes conservan el error de referencia en los 200 procesos."
    )
    signing(folder, run)
    history.windows_and_qt(folder)
    for name, prev in [("before", "imagenes"), ("base", "distribucion")]:
        file = name + ".json"
        assert digest(folder / file) == digest(RUST / prev / "results" / system / file)
    count += history.diagnostics(folder, run) + history.credentials(folder, run)
    count += history.history.execution(folder, system, run["cli"], run["desktop"])
    if not win:
        assert read(folder / "general.json")["desktop"] == run["desktop"]
    return count


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packages", action="store_true")
    parser.add_argument("--strict", action="store_true")
    opts = parser.parse_args()
    for folder in [
        HERE,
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
    first = [r for r in rows if "Primera serie" in r[0]]
    assert len(first) == 72
    assert {(r[0], r[1], r[2], r[-1]) for r in first if r[-1]} == {
        ("Windows · Primera serie", "1800x1020", key, 13182)
        for key in ["empty", "cards", "table"]
    }
    rows = [r for r in rows if "Primera serie" not in r[0]]
    assert len(rows) == 125
    differences = sum(r[-1] > 0 for r in rows)
    print(f"{len(rows) - differences}/{len(rows)} parejas de ventanas idénticas.")
    print(
        "En la primera serie se conservan tres diferencias en la barra de progreso de Windows."
    )
    core = read(HERE / "results/core.json")
    assert core["diff"] == ["comparison: exact", "488/488 cases match"]
    assert core["fuzz"][-1].startswith("285/285 fresh cases match")
    assert core["gate"][-1] == "Gate passed."
    assert any(
        "34 fresh and 100 perturbed inputs match" in item for item in core["gate"]
    )
    units = read(RUST / "units.json")
    assert len(units["units"]) == 18 and units["exact"] == 11942
    print(
        "Integridad verificada. Siguen abiertas la equivalencia estricta y la ejecución en macOS."
    )
    return int(
        opts.strict
        and bool(
            pending
            or differences
            or any(r[-1] for r in first)
            or "macos" not in history.PACKAGES
        )
    )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O")
    sys.exit(main())
