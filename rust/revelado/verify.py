"""Verify this specific observation. Acceptance is a separate, strict operation."""

from pathlib import Path
import argparse, base64, hashlib, json, sys, tarfile, zipfile
import credential_checks as credentials
import batch_checks

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
ROOT = RUST.parent
PACKAGES = {
    "windows": "probraw-0.4.4-rust-windows-x64-glknuyku.zip",
    "linux": "probraw-0.4.4-rust-wsl2-linux-x64-xuoapug6.tar.gz",
}
VIEWER = "probraw-comparacion-glknuyku.html"


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def lines(manifest):
    rows = [line.split("  ", 1) for line in manifest.splitlines()]
    result = {name: expected for expected, name in rows}
    assert len(result) == len(rows) > 0
    return result


def receipts(base, files):
    for name, value in files.items():
        p = base / name
        assert (
            p.resolve().is_relative_to(base.resolve())
            and not p.is_symlink()
            and digest(p) == value
        ), name


def archive(path, expected):
    def check(names, stream):
        assert len(names) == len(expected) + 1 and set(names) == set(expected) | {
            "SHA256SUMS"
        }
        with stream("SHA256SUMS") as m:
            assert lines(m.read().decode("utf-8")) == expected
        for key, d in expected.items():
            with stream(key) as f:
                assert hashlib.file_digest(f, "sha256").hexdigest() == d, key

    if path.suffix == ".zip":
        with zipfile.ZipFile(path) as z:
            check(z.namelist(), z.open)
    else:
        with tarfile.open(path, "r:gz") as t:
            assert all(p.isfile() or p.isdir() for p in t.getmembers())
            check([p.name for p in t.getmembers() if p.isfile()], t.extractfile)


def verify_viewer(path):
    line = next(
        line
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.startswith("const records=")
    )
    sessions = json.loads(line.removeprefix("const records=").removesuffix(";"))
    for name, pairs in zip((*PACKAGES, "sharedqt"), sessions, strict=True):
        expected = read(HERE / "results" / name / "visual.json")
        assert set(pairs) == {
            f"{size}-{kind}"
            for size, rec in expected.items()
            for kind in rec["windows"]
        }
        for key, pair in pairs.items():
            size, kind = key.split("-", 1)
            ref = expected[size]["windows"][kind]
            for field in ("size", "pixels", "different_pixels"):
                assert pair[field] == ref[field]
            for side in ("python", "rust"):
                prefix, data = pair[side].split(",", 1)
                assert prefix == "data:image/png;base64"
                blob = base64.b64decode(data, validate=True)
                assert hashlib.sha256(blob).hexdigest() == ref[side + "_sha256"]
    print("Visor comprobado con las 216 imágenes originales.")


def visual(platform):
    pairs = read(HERE / "results" / platform / "visual.json")
    assert set(pairs) == {"1800x1020", "1440x900", "1366x768"}
    different = lab_cells = 0
    for size, report in pairs.items():
        assert report["requested"] == size
        assert (
            not report["differences"]
            and report["python"] == report["native"]
            and len(report["native"]) == 25
        )
        assert set(report["rgb"]) == {"srgb", "screen"}
        for row in report["rgb"].values():
            assert (
                row["samples"] == 720 * 480 * 3
                and row["different"] == 0
                and row["native_sha256"] == row["python_sha256"]
            )
        assert set(report["windows"]) == set("0123567") | {
            "ab",
            "curve",
            "empty",
            "table",
            "cards",
        }
        for row in report["windows"].values():
            w, h = row["size"]
            assert row["pixels"] == w * h and 0 <= row["different_pixels"] <= w * h
            different += bool(row["different_pixels"])
        lab = report["lab"]
        assert lab["decode"] and lab["actions"] and lab["after_reference_refresh"]
        assert lab["picker_status"]["python"] == lab["picker_status"]["native"] != ""
        phases = lab["load_progress"]
        assert phases["python"] == phases["native"]
        assert [x[-1] for x in phases["python"]] == [
            0,
            22,
            67,
            95,
            100,
            0,
            22,
            67,
            95,
            0,
        ]
        assert lab["catalogue"] == dict(swatches=24, saved=True, reopened=True)
        profile = lab["profile"]
        assert (
            profile["mode"] == "manual" and profile["description"] == "Prueba de museo"
        )
        assert profile["training_accepted"] and not profile["independent_validation"]
        assert profile["mean_delta_e2000"] <= 5.0 and profile["max_delta_e2000"] <= 10.0
        assert profile["options"] == ["-ql", "-al", "-D", "Prueba de museo", "-u", "-R"]
        assert set(profile["manual"]) == {".overlay.png", ".json", ".developed.tiff"}
        for k, hashes in profile["manual"].items():
            assert hashes["oracle"] == hashes["chart"], (platform, size, k)
        changed = []
        measurements = lab["measurements"]
        assert set(measurements) == {"five", "edited", "refreshed"}
        for name, state in measurements.items():
            assert (
                state["message"]
                == state["native_message"]
                == measurements["five"]["message"]
            )
            assert (
                len(state["summary"]) == 2
                and state["summary"] == state["native_summary"]
            )
            assert len(state["table"]) == 5
            for i, (ref, rust) in enumerate(
                zip(state["table"], state["native_table"], strict=True)
            ):
                assert len(ref) == len(rust) == 15
                for j, (a, b) in enumerate(zip(ref, rust, strict=True)):
                    if a != b:
                        changed.append([name, "table", i, j, a, b])
        assert changed == lab["differences"] == []
        for source in ("table", "native_table"):
            before, after = (
                measurements[key][source] for key in ("edited", "refreshed")
            )
            assert all(
                left[:12] == right[:12]
                and all(x != y for x, y in zip(left[12:], right[12:], strict=True))
                for left, right in zip(before, after, strict=True)
            )
        lab_cells += len(changed)
    print(
        platform,
        "36 parejas de capturas.",
        different,
        "capturas distintas,",
        lab_cells,
        "celdas Lab distintas.",
    )
    if platform in ("windows", "sharedqt"):
        assert not different and not lab_cells
    return different + lab_cells


def checked_credentials(folder, cli, desktop):
    before = read(folder / "before.json")
    assert set(before) == {"c2pa", "proof"}
    assert before["proof"]["cli_sha256"] == before["c2pa"]["cli_sha256"] != cli
    corrected = {
        "proof": credentials.PROOF_ERRORS
        | {n for n in credentials.PROOF_OK if n.startswith("empty_")},
        "c2pa": {"cert_dir", "key_dir", "empty_certificate", "empty_key"},
    }
    differences = 0
    for family, filename in (("proof", "proof.json"), ("c2pa", "variants.json")):
        signed = family == "c2pa"
        old = before[family]["changes"]
        assert set(old) == corrected[family]
        record = read(folder / filename)
        assert record["cli_sha256"] == cli and record["desktop_sha256"] == desktop
        rows = record["tests"]
        expected = (
            credentials.C2PA_OK | credentials.C2PA_ERRORS
            if signed
            else credentials.PROOF_OK | credentials.PROOF_ERRORS
        )
        assert set(rows) == expected
        for key, row in rows.items():
            credentials.check(key, row, signed)
            if key in old:
                assert old[key]["python"]["stderr"] != old[key]["rust"]["stderr"]
                assert old[key]["rust"]["exit"] == (
                    2 if signed and key.endswith("_dir") else 125
                )
                assert old[key]["python"]["exit"] == row["python"]["exit"]
        changed = sum(bool(row["differences"]) for row in rows.values())
        print(
            folder.name,
            family,
            len(rows) - changed,
            "de",
            len(rows),
            "idénticos byte a byte.",
        )
        differences += changed
    password = read(folder / "password.json")
    assert password["cli_sha256"] == cli and password["desktop_sha256"] == desktop
    assert len(password["runs"]) == 5
    mismatches = []
    for i, run in enumerate(password["runs"]):
        assert run["rust"]["result"]["exit"] == run["python"]["result"]["exit"] == 2
        if run["case"] is None:
            assert batch_checks.differences(
                run["python"]["result"], run["rust"]["result"]
            ) == {"stderr"}
            captured = read(folder.parent / "linux/proof-first.json")["tests"][
                "password_bad"
            ]["python"]["error"]
            # The independent Windows trace contains hashes only. Check both
            # hashes against the complete ASN.1 diagnostic observed on Linux.
            message = (
                "ERROR: Firma C2PA fallida para TIFF final a.tiff: "
                + captured.removeprefix("ERROR: ")
            ).encode()
            assert hashlib.sha256(message).hexdigest() == run["python"]["last"]
            assert (
                hashlib.sha256(message + b"\r\n").hexdigest()
                == run["python"]["result"]["stderr"]
            )
            mismatches.append(i)
            continue
        assert run["rust"] == run["python"] and run["case"]["delegations"] == 0
        assert run["case"]["rust"] == run["case"]["python"] == run["rust"]["result"]
    assert mismatches == ([1] if folder.name == "windows" else [])
    differences += len(mismatches)
    print(
        folder.name,
        "Serie completa. 29/29 errores, 11/11 controles Proof a igual hora, 7/7 algoritmos C2PA.",
        f"Contraseñas rechazadas 5/5, mensajes idénticos {5 - len(mismatches)}/5.",
    )
    return differences


def windows_series(folder, cli, desktop, proof):
    history = read(folder / "historical-parallel.json")
    assert history["cli_sha256"] != cli
    previous = [*history["previous"], history]
    assert all(r["cli_sha256"] == history["cli_sha256"] for r in previous)
    assert [
        [v["python"] for v in r["attempts"]] + [r["python"]["exit"]] for r in previous
    ] == [[2, 2, 0, 0, 0], [0, 0, 0, 0, 0], [0, 2, 2, 0, 2]]
    evidence = read(folder / "parallel.json")
    repeat = read(folder / "repeat-suite.json")
    diagnosis = read(folder / "diagnosis.json")
    for record in (evidence, repeat, diagnosis):
        assert record["cli_sha256"] == cli and record["desktop_sha256"] == desktop
    assert [r["scenario"] for r in evidence["attempts"]] == [
        "proof",
        "repeat-suite",
        "parallel-1",
        "parallel-2",
        "parallel-3",
    ]
    assert [r["python"] for r in evidence["attempts"]] == [0, 2, 0, 0, 0]
    assert evidence["attempts"][0]["comparison"] == proof["cases"]["parallel"]
    for attempt in evidence["attempts"]:
        assert attempt["rust"] == 0
        if attempt["python"] == 2:
            assert attempt["failure"] == "Errno 13 - sRGB.icm"
            assert len(bytes.fromhex(attempt["error_line_sha256"])) == 32
        else:
            # Do not substitute extra attempts for missing comparisons.
            checked_cases(
                {"cases": {"parallel": attempt["comparison"]}}, only_parallel=True
            )
    assert evidence["reference_failure"] is None
    for side in ("python", "rust"):
        assert evidence[side] == evidence["complete"][side]
    checked_cases({"cases": {"parallel": evidence["complete"]}}, only_parallel=True)
    assert [r["preloaded"] for r in diagnosis["runs"]] == [False, True] * 6
    failures = 0
    for row in diagnosis["runs"]:
        assert row["rust"] == 0
        if row["python"] == 0:
            assert row["different"]
            continue
        failures += 1
        assert row["python"] == 2 and not row["preloaded"]
        exc = row["exception"]
        assert exc["winerror"] == 32 and exc["errno"] == 13
        assert exc["frames"][-2:] == [
            ["generic.py", 120, "ensure_generic_output_profile"],
            ["shutil.py", 460, "copy2"],
        ]
    assert failures == 4
    first = checked_cases(proof)
    second = checked_cases(repeat, {"parallel"})
    print(
        "Windows, serie inicial y repetición estricta",
        first,
        second,
        "(diferencias sobre 20, verificaciones completadas sobre 54).",
    )
    print(
        "Windows, lote paralelo con ICC nuevo y preparado. Fallos Python 4/6 y 0/6. Fallos Rust 0/12."
    )
    return first[0] + second[0] + failures


def checked_cases(suite, missing=frozenset(), *, only_parallel=False):
    rows = suite["cases"]
    signed = set(
        "local session configured encrypted legacy parallel dng nef icc".split()
    )
    unsigned = {"disabled", "unavailable", "empty_url"}
    errors = set(
        "required incomplete missing_cert missing_key bad_key unsupported tsa_error wrong_secret".split()
    )
    expected = {"parallel"} if only_parallel else signed | unsigned | errors
    assert set(rows).isdisjoint(missing) and set(rows) | missing == expected
    checked = 0
    different = len(missing)
    for name, item in rows.items():
        assert (
            item["delegations"] == 0
            and item["originals_unchanged"]
            and item["identity_unchanged"]
        )
        a, b = item["python"], item["rust"]
        assert a["exit"] == b["exit"] == (2 if name in errors else 0)
        assert a["outputs"].keys() == b["outputs"].keys()
        changes = {k for k in ("exit", "stdout", "stderr") if a[k] != b[k]}
        changes.update(k for k in a["outputs"] if a["outputs"][k] != b["outputs"][k])
        assert changes == set(item["direct_differences"])
        different += bool(changes)
        assert item["stamps"] == (2 if name == "parallel" else int(name in signed))
        if name in errors:
            assert not changes and not item["checks"]
            continue
        tests = item["checks"]
        assert len(tests["python"]) == (2 if name == "parallel" else 1)
        for ref, native in zip(tests["python"], tests["rust"], strict=True):
            assert ref["image"] == native["image"] and ref["image"]["bits"] == 16
            for verdict in [ref, native]:
                expected = {"proof": 0}
                if name in signed:
                    expected["c2pa"] = 0
                    assert (
                        verdict["status"] == "signed"
                        and verdict["algorithm"] == "Ps256"
                    )
                    assert all(
                        verdict[k]
                        for k in (
                            "link_matches",
                            "actions_match",
                            "proof_regenerated",
                            "untrusted_only",
                        )
                    )
                if name == "local":
                    expected.update(
                        wrong_input=2,
                        wrong_proof_input=2,
                        changed_tiff=2,
                        changed_proof_tiff=2,
                    )
                assert {k: v["exit"] for k, v in verdict["checks"].items()} == expected
                checked += len(expected)
    assert checked == (8 if only_parallel else 54 - 8 * int("parallel" in missing))
    return different, checked


def operating_system(name, packages):
    folder = HERE / "results" / name
    data = read(folder / "exercise.json")
    cli, desktop = data["cli_sha256"], data["desktop_sha256"]
    ext = ".exe" if name == "windows" else ""
    assert (
        data["files"]["probraw-local" + ext] == cli
        and data["files"]["probraw-desktop" + ext] == desktop
    )
    assert all(
        not Path(k).name.lower().startswith(("libpython", "python"))
        for k in data["files"]
    )
    if packages:
        archive(RUST / "target" / PACKAGES[name], data["files"])
    runs = data["tests"]
    assert {k: len(v["messages"]) for k, v in runs.items() if not v["code"]} == dict(
        cli=2, editor=8, sessions=6, inspection=1, standalone=1
    )
    assert len(runs) == 5 and all(t["code"] == 0 for t in runs.values())
    assert "40/40" in runs["cli"]["messages"][0]
    assert all(
        "all 4 files matched byte for byte" in m for m in runs["editor"]["messages"]
    )
    assert "5 reports matched" in runs["inspection"]["messages"][0]
    assert all("exact saved session" in m for m in runs["sessions"]["messages"])
    assert "23 command switches" in runs["standalone"]["messages"][0]
    cam = read(folder / "camera.json")
    assert cam["binary"] == cli and len(cam["cases"]) == 19
    for key, case in cam["cases"].items():
        assert case["python"] == case["rust"] and not case["changed"], key
        assert case["rust"]["code"] == (2 if key == "invalid_method" else 0)
        assert ("result.tiff" in case["rust"]) == (key != "invalid_method")
        assert ("linear.tiff" in case["rust"]) == (key == "audit")
    repeat = read(folder / "balance.json")
    proof = read(folder / "cases.json")
    batch = read(folder / "batch.json")
    assert set(batch["cases"]) == {"on", "off"}
    for mode, row in batch["cases"].items():
        apply = mode == "on"
        assert (
            not row["delegations"] and row["originals_unchanged"] and row["stamps"] == 3
        )
        assert row["apply"] is apply and row["applied"] is apply
        assert row["tone"] == dict(
            red_points=5,
            blue_points=3,
            blue_after_remove=2,
            preview_drag=True,
            preview_range=True,
            single_undo=True,
            range=[0.04, 0.93],
            recipe_unchanged=True,
            reset=True,
        )
        assert row["original_shape"] == [480, 720, 3]
        assert row["shape"] == [480, 360 if apply else 720, 3]
        assert (row["rgb_sha256"] != row["baseline_sha256"]) == apply
        checks = row["verified"]
        assert (
            checks["entrypoint"] == "gui_batch_develop"
            and checks["report"] == "batch_manifest"
        )
        assert checks["proof"]["exit"] == checks["c2pa"]["exit"] == 0
    for field in ("source_sha256", "baseline_sha256"):
        assert batch["cases"]["on"][field] == batch["cases"]["off"][field]
    for record in [repeat, proof, batch]:
        assert record["cli_sha256"] == cli and record["desktop_sha256"] == desktop
    assert (
        repeat["input_sha256"]
        == "6fcf5d4079368f7a2ac1c4c9b7638b524bcfe83c8209a2a91d3afed5d12e8cc7"
    )
    assert len(repeat["runs"]) == 3
    for row in repeat["runs"]:
        assert (
            not row["errors"]
            and row["different_bytes"] == 0
            and row["lengths"][0] == row["lengths"][1]
        )
        for k in ("settings", "output"):
            assert row["files"][k]["python"] == row["files"][k]["rust"]
    different = checked_credentials(folder, cli, desktop)
    different += batch_checks.audit(folder, cli, desktop)
    if name == "linux":
        initial = read(folder / "proof-first.json")
        assert initial["cli_sha256"] == cli and initial["desktop_sha256"] == desktop
        assert len(initial["tests"]) == 18
        for key, row in initial["tests"].items():
            if key != "password_bad":
                credentials.check(key, row, False)
        failed = initial["tests"]["password_bad"]
        assert (
            failed["originals_unchanged"]
            and failed["identity_unchanged"]
            and not failed["delegations"]
        )
        assert failed["python"]["exit"] == failed["rust"]["exit"] == 2
        assert batch_checks.differences(failed["python"], failed["rust"]) == {"stderr"}
        assert "ASN.1 parsing error" in failed["python"]["error"]
        assert "Incorrect password" in failed["rust"]["error"]
        print(
            "Linux, primera prueba Proof interrumpida por diferencia de mensaje ASN.1. La serie repetida se verifica por separado."
        )
        different += 1
    print(name, "40/40 CLI, 19/19 cámara, 3/3 NEF, 2/2 lotes con editor.")
    if name == "windows":
        different += windows_series(folder, cli, desktop, proof)
    else:
        changes, checked = checked_cases(proof)
        print(
            name,
            f"{checked}/54 verificaciones de firma. {changes} escenarios con diferencias directas de 20.",
        )
        different += changes
    review = read(folder / "obligations.json")
    assert review["language"] == "python"
    assert review["waived"] == review["attested"] == 0
    uncovered = sum(review["uncovered"].values())
    print(name, uncovered, "entradas pendientes según Rust Anything.")
    return different + visual(name) + uncovered


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--strict", action="store_true")
    parser.add_argument("--packages", action="store_true")
    opts = parser.parse_args()
    receipts(HERE, lines((HERE / "SHA256SUMS").read_text(encoding="utf-8")))
    receipts(ROOT, read(HERE / "sources.json"))
    prior = read(HERE / "results/sharedqt/progress.json")
    assert (
        set(prior["initial"]) == set(prior["settled"]) and len(prior["initial"]) == 21
    )
    assert {k for k, v in prior["initial"].items() if v["changed"]} == {
        f"1800x1020-{i}" for i in ("3", "5", "6", "7")
    }
    assert all(not value["changed"] for value in prior["settled"].values())
    if opts.packages:
        artifacts = lines((HERE / "paquetes.sha256").read_text(encoding="utf-8"))
        assert set(artifacts) == set(PACKAGES.values()) | {VIEWER}
        receipts(RUST / "target", artifacts)
        verify_viewer(RUST / "target" / VIEWER)
    pending = sum(operating_system(os, opts.packages) for os in PACKAGES) + visual(
        "sharedqt"
    )
    print(
        "Integridad verificada. Equivalencia estricta pendiente de las diferencias registradas, cobertura completa, Linux de escritorio y macOS."
    )
    # This observation has no macOS data or on-screen acceptance run.
    # An empty results directory cannot supply either kind of evidence.
    platforms_checked = set(PACKAGES)
    missing = {"windows", "linux", "macos"} - platforms_checked
    return int(opts.strict and bool(pending or missing))


if __name__ == "__main__":
    if not __debug__:
        sys.exit("Ejecutar sin -O")
    sys.exit(main())
