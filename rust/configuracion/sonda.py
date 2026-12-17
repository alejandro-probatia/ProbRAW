"""Insert the dialog controller into a disposable copy of the desktop."""

import shutil
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
OUT = RUST / "target/functional-desktop"


def build():
    with tempfile.TemporaryDirectory(dir=RUST, prefix=".settings-") as name:
        crate = Path(name)
        for f in ("Cargo.toml", "Cargo.lock", "build.rs"):
            shutil.copyfile(RUST / "desktop" / f, crate / f)
        shutil.copytree(RUST / "desktop/src", crate / "src")
        path = crate / "src/widgets.cpp"
        code = path.read_text(encoding="utf-8")
        marker = '        snapshot("0");'
        if code.count(marker) != 1:
            raise RuntimeError("Entrada de prueba desconocida")
        path.write_text(
            code.replace(
                marker, (HERE / "dialog.inc").read_text(encoding="utf-8") + marker
            ),
            encoding="utf-8",
        )
        subprocess.run(
            [
                "cargo",
                "build",
                "--offline",
                "--release",
                "--locked",
                "--manifest-path",
                crate / "Cargo.toml",
                "--target-dir",
                OUT,
            ],
            cwd=RUST.parent,
            check=True,
        )


if __name__ == "__main__":
    build()
