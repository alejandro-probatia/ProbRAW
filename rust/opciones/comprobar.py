"""Revisa las pruebas de la consola y las diferencias que siguen abiertas."""

import argparse
import hashlib
import sys
import zipfile
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
sys.path.insert(0, str(RUST))
from perfiles import comprobar as history

prior = history.prior
read = history.read
PACKAGES = {
    "windows": "probraw-0.4.4-rust-windows-x64-epcf5_qq.zip",
    "linux": "probraw-0.4.4-rust-wsl2-linux-x64-nhs144kp.tar.gz",
}


def desktop(system, record, previous, packages):
    files = record["files"]
    ext = ".exe" if system == "windows" else ""
    cli = "probraw-local" + ext
    gui = "probraw-desktop" + ext
    assert set(previous) == set(files)
    changed = {k for k in files if files[k] != previous[k]}
    if packages:
        prior.archive(RUST / "target" / PACKAGES[system], files)
    if system == "linux":
        assert changed == {cli}
        return
    assert changed == {cli, gui}
    pe = record["pe"]
    assert pe["old"] == previous[gui] and pe["new"] == files[gui]
    assert pe["different_offsets"] == [136, 137, 216, 217]
    assert set(pe["fields"]) == {"136", "216"}
    if packages:
        with zipfile.ZipFile(RUST / "target" / PACKAGES[system]) as bundle:
            data = bundle.read(gui)
        assert (
            len(data) == pe["bytes"] and hashlib.sha256(data).hexdigest() == files[gui]
        )
        assert data[:2] == b"MZ" and data[128:132] == b"PE\0\0"
        assert int.from_bytes(data[60:64], "little") == 128
        # The four previous header bytes reconstruct the complete earlier hash.
        # This is an in-memory comparison of build metadata only.
        original = bytearray(data)
        for offset, (old, new) in pe["fields"].items():
            pos = int(offset)
            assert len(old) == len(new) == 8 and data[pos : pos + 4].hex() == new
            original[pos : pos + 4] = bytes.fromhex(old)
        assert hashlib.sha256(original).hexdigest() == previous[gui]
        assert [i for i in range(220) if original[i] != data[i]] == pe[
            "different_offsets"
        ]


def verify(system, packages):
    folder = HERE / "results" / system
    record = read(folder / "release.json")
    old = read(RUST / "perfiles/results" / system / "release.json")
    prev = old["files"]
    desktop(system, record, prev, packages)
    ext = ".exe" if system == "windows" else ""
    cli = record["files"]["probraw-local" + ext]
    previous = prev["probraw-local" + ext]
    gui = record["files"]["probraw-desktop" + ext]
    for group, n in (("arguments", 1492), ("processes", 32)):
        data = read(folder / (group + ".json"))
        assert data["cli_sha256"] == cli
        rows = data["tests"]
        assert len(rows) == n
        if group == "processes":
            assert (
                "esquinas de carta.json" in rows["unicode_corners"]["rust"]["outputs"]
            )
            assert "prueba = 2.tiff" in rows["abbr_spaces"]["rust"]["outputs"]
            assert (
                rows["lens"]["rust"]["exit"]
                == rows["key_missing_value"]["rust"]["exit"]
                == 2
            )
            rows = rows.values()
        else:
            assert len({(row["columns"], *row["args"]) for row in rows}) == n
        assert all(
            row["python"] == row["rust"] and row["rust"]["exit"] in (0, 2)
            for row in rows
        )
    first = record["prior_regression"]
    assert first["cli_sha256"] == previous
    assert {k for k, v in first["tests"].items() if v["exit"]} == {"builder", "proof"}
    last = read(folder / "battery.json")
    assert last["cli_sha256"] == cli and last["desktop_sha256"] == gui
    assert (
        set(first["tests"])
        == set(last["tests"])
        == {"proof", "builder", "args", "batch", "icc"}
    )
    for k, item in last["tests"].items():
        assert not item["exit"]
        assert (
            first["tests"][k]["script_sha256"]
            == item["script_sha256"]
            == history.sha(RUST / item["script"])
        )
    results = record["regression"]
    assert len(results["builder"]) == 11 and len(results["batch"]) == 9
    assert results["proof"][0].startswith("62 matching CLI cases")
    assert results["icc"][0].startswith("ICC: 19 exact native cases")
    assert "190 / 190" in results["args"][0]
    assert record["clippy"] and record["tests"] == old["tests"]
    assert record["cargo"]["passed"] == len(set(record["cargo"]["names"])) == 43
    assert not record["cargo"]["ignored"]
    assert set(old["cargo"]["names"]) < set(record["cargo"]["names"])
    assert record["obligations"] == old["obligations"]
    assert read(folder / "unpacked.json") == read(
        RUST / "perfiles/results" / system / "unpacked.json"
    )
    cross = read(folder / "prior-cross.json")
    assert cross["cli_sha256"] == previous and len(cross["tests"]) == 14
    assert all(v["python"] == v["rust"] for v in cross["tests"].values())
    auto = read(folder / "prior-auto.json")
    assert auto["cli_sha256"] == previous and len(auto["cases"]) == 16
    assert all(
        v["expected_outcome"]
        and v["originals_unchanged"]
        and not v["controlled_differences"]
        and not v["delegations"]
        for v in auto["cases"].values()
    )
    print(
        system,
        "1.492 argumentos, 32 pares de procesos, 43 pruebas de Cargo y 62 comparaciones Proof.",
    )
    # Reuse the complete acceptance checks on the NEW folder, including its
    # actual CLI fingerprint, all differences and independent binary evidence.
    with patch.object(history, "HERE", HERE):
        count = history.repeat(system, cli)
        history.pairs(system, cli)
    if system == "linux":
        history.visual.general(gui)
        count += history.visual.exercise(gui)
    return count


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packages", action="store_true")
    parser.add_argument("--strict", action="store_true")
    opts = parser.parse_args()
    for folder in (
        HERE,
        RUST / "perfiles",
        RUST / "interaccion",
        RUST / "mediciones",
        RUST / "plataformas",
    ):
        prior.receipts(
            folder, prior.lines((folder / "SHA256SUMS").read_text(encoding="utf-8"))
        )
    prior.receipts(RUST.parent, read(HERE / "sources.json"))
    hashes = prior.lines((HERE / "paquetes.sha256").read_text(encoding="utf-8"))
    assert set(hashes) == set(PACKAGES.values()) | {history.visual.VIEWER}
    if opts.packages:
        prior.receipts(RUST / "target", hashes)
        history.visual.gallery()
    pending = sum(verify(system, opts.packages) for system in PACKAGES)
    missing = {"macos", "windows", "linux"} - set(PACKAGES)
    print(
        "Integridad verificada. Siguen abiertas las diferencias de reloj y mensajes y la validación en macOS."
    )
    return int(opts.strict and bool(pending or missing))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O")
    sys.exit(main())
