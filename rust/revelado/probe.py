"""Instrument only the disposable test build. The release has no test hook."""

import os
from pathlib import Path
import tempfile
import shutil
import subprocess

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
OUT = RUST / "target/functional-desktop"
PROBE = (
    OUT / "release" / ("probraw-desktop.exe" if os.name == "nt" else "probraw-desktop")
)


def build():
    with tempfile.TemporaryDirectory(dir=RUST, prefix=".muestras-") as tmp:
        crate = Path(tmp)
        for f in ("Cargo.toml", "Cargo.lock", "build.rs"):
            shutil.copyfile(RUST / "desktop" / f, crate / f)
        shutil.copytree(RUST / "desktop/src", crate / "src")
        adapter = crate / "src/widgets.cpp"
        code = adapter.read_text(encoding="utf-8")
        marker = '            snapshot("3");'
        assert code.count(marker) == 1
        code = code.replace(
            marker, marker + "\n" + (HERE / "controls.inc").read_text(encoding="utf-8")
        )
        adapter.write_text(code, encoding="utf-8")
        subprocess.run(
            [
                "cargo",
                "build",
                "--release",
                "--locked",
                "--manifest-path",
                crate / "Cargo.toml",
                "--target-dir",
                OUT,
            ],
            check=True,
            cwd=RUST.parent,
        )


if __name__ == "__main__":
    build()
