"""Verify the standalone CLI and its ability to decode without the Python wheel."""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

RUST = Path(__file__).resolve().parents[1]


def main(cli, require_nef=False):
    sys.path.insert(0, str(RUST))
    from functional.closure.sensor import make_dng

    units = json.loads((RUST / "app/rust-anything.json").read_bytes())
    switches = {c: u["switch"] for u in units["units"] for c in u["commands"]}
    base = cli.parent / "native"
    entries = json.loads((base / "inventory.json").read_bytes())
    for item in entries:
        with (base / item["path"]).open("rb") as stream:
            assert hashlib.file_digest(stream, "sha256").hexdigest() == item["sha256"]
    assert {e["kind"] for e in entries} >= {"raw", "blas"}
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        clean = {
            k: v
            for k, v in os.environ.items()
            if not k.startswith(("PYTHON", "PROBRAW_", "RUST_ANYTHING_", "ICC_"))
        }
        clean.update(
            PROBRAW_HOME=tmp,
            PROBRAW_SETTINGS_DIR=tmp,
            HOME=tmp,
            USERPROFILE=tmp,
            RUST_ANYTHING_FALLBACK_LOG=str(folder / "delegations"),
            ICC_DETERMINISTIC="1",
            COLUMNS="80",
        )

        def call(binary, *args, **updates):
            return subprocess.run(
                [binary, *args],
                env=dict(clean, **updates),
                cwd=folder,
                timeout=120,
                capture_output=True,
                check=False,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )

        # Deliberately leave a real interpreter available for forced rollbacks.
        # The executable must refuse the legacy route, even with no runtime guard.
        clean["PATH"] = str(Path(sys.executable).parent) + os.pathsep + clean["PATH"]
        assert call(cli, "--version").returncode == 0
        assert call(cli, "--version", RUST_ANYTHING_MODE="old").returncode == 125
        for command in units["commands"]:
            args = [command, "--help"]
            assert call(cli, *args).returncode == 0, command
            assert (
                call(cli, *args, **{switches[command]: "original"}).returncode == 125
            ), command
        exiftool = shutil.which("exiftool", path=clean["PATH"])
        assert exiftool
        clean["PATH"] = os.pathsep.join(
            d
            for d in clean["PATH"].split(os.pathsep)
            if d
            and not any(
                shutil.which(exe, path=d) for exe in ("python", "python3", "py")
            )
        )
        if os.name != "nt" and not shutil.which("exiftool", path=clean["PATH"]):
            tools = folder / "tools"
            tools.mkdir()
            (tools / "exiftool").symlink_to(exiftool)
            clean["PATH"] = str(tools) + os.pathsep + clean["PATH"]
        # The Python test driver creates the same CFA chart on both systems.
        # Only the native binary decodes it, without a Python runtime on PATH.
        assert not shutil.which("python", path=clean["PATH"])
        chart = folder / "chart.dng"
        make_dng(chart)
        nef = RUST.parent / "testdata/raw/batch/AMG_20190709_TRASIEGO_0004.NEF"
        recipe = folder / "recipe.json"
        recipe.write_text("{}", encoding="utf-8")
        out = folder / "scene.tiff"

        def develop(raw):
            args = ["develop", str(raw), "--recipe", str(recipe), "--out", str(out)]
            actual = call(cli, *args)
            assert actual.returncode == 0 and out.is_file(), (
                actual.returncode,
                actual.stdout[-300:],
                actual.stderr[-450:],
            )
            with out.open("rb") as stream:
                digest = hashlib.file_digest(stream, "sha256").hexdigest()
            out.unlink()
            return args, digest

        args, digest = develop(chart)
        # Reference TIFF from python -m probraw develop with the empty recipe.
        assert (
            digest == "f6dc2b5b87ce65ad4c1d69b2e27f94ba716d0321f70c2a3758ed85cf2d169746"
        ), digest
        print(f"DNG reference TIFF matched: {digest}")
        if require_nef or nef.exists() or nef.is_symlink():
            args, digest = develop(nef)
            # Same real photograph and output as rust/app/tests/contract.rs.
            assert (
                digest
                == "8fda6121e46938ee5b71f464db286d7260f9ab06f7c8254ddc8acffebcb2df5d"
            ), digest
            print(f"NEF reference TIFF matched: {digest}")
        else:
            print("Optional NEF not supplied, only the synthetic DNG was tested.")
        isolated = folder / "partial"
        isolated.mkdir()
        copy = Path(shutil.copy2(cli, isolated))
        assert call(copy, *args).returncode == 125 and not out.exists()
        assert not (folder / "delegations").read_bytes()
    print(
        f"Standalone checks passed with {len(entries)} pinned libraries and {len(switches)} command switches"
    )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cli", type=Path)
    parser.add_argument(
        "--nef", action="store_true", help="require the full-resolution NEF"
    )
    options = parser.parse_args()
    main(options.cli.resolve(strict=True), options.nef)
