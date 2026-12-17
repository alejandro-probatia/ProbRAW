"""Comprueba la entrega y los resultados. --strict exige equivalencia completa."""

import argparse
import hashlib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
ROOT = RUST.parent
sys.path[:0] = [str(RUST / "interaccion"), str(RUST)]
from interaccion import comprobar as visual

PACKAGES = {
    "windows": "probraw-0.4.4-rust-windows-x64-eas6unz6.zip",
    "linux": "probraw-0.4.4-rust-wsl2-linux-x64-pzovre20.tar.gz",
}
CASES = {
    "batch",
    "batch-image",
    "history",
    "nexoraw",
    "iccraw",
    "versions",
    "raw_target",
    "held_out",
    "mixed",
    "custom_paths",
    "builder",
    "nocache",
    "python-seed",
    "rejection",
    "parallel",
    "new-profile",
    "edited-report",
    "stricter",
    "relaxed",
    "nef",
}
PAIRS = {
    "mixed",
    "held_out",
    "raw_target",
    "repeated",
    "custom_paths",
    "training_rejection",
}
read, prior = visual.read, visual.prior


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def differences(a, b):
    keys = {k for k in ("exit", "stdout", "stderr") if a[k] != b[k]}
    keys.update(
        p
        for p in set(a["outputs"]) | set(b["outputs"])
        if a["outputs"].get(p) != b["outputs"].get(p)
    )
    return keys


def release(system, packages):
    folder = HERE / "results" / system
    report = read(folder / "release.json")
    files = report["files"]
    previous = read(RUST / "interaccion/results" / system / "release.json")
    suffix = ".exe" if system == "windows" else ""
    cli = "probraw-local" + suffix
    assert set(files) == set(previous["files"])
    assert [k for k, v in files.items() if v != previous["files"][k]] == [cli]
    if packages:
        prior.archive(RUST / "target" / PACKAGES[system], files)
    assert (
        report["tests"] == previous["tests"]
        and len(report["tests"]) == 18
        and "40/40" in report["tests"][0]
    )
    assert report["clippy"] and report["cargo"]["ignored"] == 0
    assert len(set(report["cargo"]["names"])) == report["cargo"]["passed"] == 41
    assert "real_nef_matches_reference_output_and_audit" in report["cargo"]["names"]
    extra = read(folder / "unpacked.json")
    assert len(extra) == 18 and "23 command switches" in extra[0]
    assert sum("all 4 files matched byte for byte" in s for s in extra) == 10
    assert sum("exact saved session" in s for s in extra) == 6
    assert "Inspector: 5 reports matched" in extra[11]
    standing = report["obligations"]
    assert standing["waived"] == standing["attested"] == 0
    assert sum(standing["uncovered"].values()) == (
        1288 if system == "windows" else 1289
    )
    return files[cli], files["probraw-desktop" + suffix]


def repeat(system, cli):
    path = HERE / "results" / system
    report = read(path / "repeat.json")
    rows = report["cases"]
    assert report["cli_sha256"] == cli and set(rows) == CASES
    diag = read(path / "diagnostic.json")
    assert diag["cli_sha256"] == cli and diag["series"] == sha(path / "repeat.json")
    assert set(diag["checked"]) == CASES and sum(diag["checked"].values()) == 2574
    agree = controlled = 0
    tiffs = []
    for name, row in rows.items():
        native = row["rust"]
        expected = 2 if name in {"stricter", "rejection"} else 0
        assert row["seed"] == (2 if name in {"relaxed", "rejection"} else 0)
        assert not row["delegations"]
        assert (
            native["exit"]
            == row["python"]["exit"]
            == row["control"]["exit"]
            == expected
        )
        assert set(row["direct"]) == differences(native, row["python"])
        assert set(row["controlled"]) == differences(native, row["control"])
        assert bool(row["controlled"]) == (name == "nocache")
        agree += not row["direct"]
        controlled += not row["controlled"]
        tiffs.extend((name, k) for k in native["outputs"] if k.endswith(".tiff"))
        if name in ("nef", "nexoraw", "iccraw", "batch", "history"):
            assert row["history"] == (50 if name == "history" else 2)
        if name in ("stricter", "relaxed"):
            assert row["status"] == ("rejected" if name == "stricter" else "validated")
            assert "work/qa_session_report.json" in native["modified"]
            assert (row["previous_proofs"], row["new_proofs"]) == (
                (1, 0) if name == "stricter" else (0, 1)
            )
        if name == "versions":
            assert "render/test 1_v004.tiff" in native["outputs"]
    assert rows["python-seed"]["seed_engine"] == "python"
    assert (
        sum(v["new_proofs"] for v in rows.values())
        == sum(v["previous_proofs"] for v in rows.values())
        == 17
    )
    assert controlled == 19
    assert len(tiffs) == 34
    assert [(n, k) for n, k in tiffs if k in rows[n]["direct"]] == [
        ("nocache", "renders/target_v002.tiff")
    ]
    warnings = {n for n, row in rows.items() if "stderr" in row["direct"]}
    assert (
        warnings
        == set(diag["warnings"])
        == ({"mixed", "parallel"} if system == "windows" else set())
    )
    for name in warnings:
        assert diag["warnings"][name]["sha256"] == rows[name]["python"]["stderr"]
        assert diag["warnings"][name]["colour_matplotlib"] > 0
    parts = diag["nocache"]
    for field in (
        "icc_sections",
        "tiff_sections",
        "pixels",
        "shape",
        "dtype",
        "embedded_at",
    ):
        assert all(v[field] == parts["rust"][field] for v in parts.values())
    for client in ("rust", "python", "control"):
        hashes = rows["nocache"][client]["outputs"]
        assert hashes["camera.icc"] == parts[client]["icc"]
        assert hashes["renders/target_v002.tiff"] == parts[client]["tiff"]
    assert len({v["target_time"] for v in parts.values()}) == 3
    assert len({v["tiff"] for v in parts.values()}) == 3
    print(
        system,
        f"{agree}/20 repeticiones idénticas con reloj real, {controlled}/20 con hora documental común, 33/34 TIFF y 20/20 códigos de salida.",
    )
    return len(rows) - agree


def pairs(system, cli):
    report = read(HERE / "results" / system / "pairs.json")
    rows = report["cases"]
    assert report["cli_sha256"] == cli and set(rows) == PAIRS
    for name, row in rows.items():
        a, b = row["rust"], row["python"]
        assert not row["cache"] and not row["delegations"]
        assert not row["differences"] and not differences(a, b)
        assert a["exit"] == b["exit"] == (2 if name == "training_rejection" else 0)
        for k in ("cti3_sha256", "arguments", "icc_sha256", "icc_date", "tag_count"):
            assert a[k] and a[k] == b[k]
        assert (
            a["icc_sha256"] == a["outputs"]["camera.icc"] == b["outputs"]["camera.icc"]
        )
        assert "cti3" in row["clocks"] and "status" in row["clocks"]
        if a["exit"] == 0:
            [tiff] = [
                k
                for k in a["outputs"]
                if k.startswith("renders/")
                and k.endswith(".tiff")
                and "_linear_audit" not in k
            ]
            assert (
                a["tiff_sha256"]
                == b["tiff_sha256"]
                == a["outputs"][tiff]
                == b["outputs"][tiff]
            )
            assert row["proofs"] == 2
        else:
            assert (
                not row["proofs"] and "tiff_sha256" not in a and "tiff_sha256" not in b
            )
    assert rows["repeated"]["prior_proofs"] == 2
    print(
        system,
        "6/6 perfiles independientes y 5/5 exportaciones sin caché con reloj compartido.",
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packages", action="store_true")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    for folder in (
        HERE,
        RUST / "interaccion",
        RUST / "mediciones",
        RUST / "plataformas",
    ):
        prior.receipts(
            folder, prior.lines((folder / "SHA256SUMS").read_text(encoding="utf-8"))
        )
    prior.receipts(ROOT, read(HERE / "sources.json"))
    artifacts = prior.lines((HERE / "paquetes.sha256").read_text(encoding="utf-8"))
    assert set(artifacts) == set(PACKAGES.values()) | {visual.VIEWER}
    if args.packages:
        prior.receipts(RUST / "target", artifacts)
        visual.gallery()
    missing = {"macos", "windows", "linux"} - set(PACKAGES)
    pending = 0
    for system in PACKAGES:
        cli, desktop = release(system, args.packages)
        pending += repeat(system, cli)
        pairs(system, cli)
        if system == "linux":
            visual.general(desktop)
            pending += visual.exercise(desktop)
    print(
        "Integridad verificada. Siguen abiertas las diferencias observadas y las pruebas en",
        ", ".join(sorted(missing)),
    )
    return int(args.strict and bool(pending or missing))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O")
    sys.exit(main())
