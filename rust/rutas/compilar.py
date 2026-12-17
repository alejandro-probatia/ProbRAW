"""Compile only the offscreen controller. The shipped binaries never include this code."""

import hashlib
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUST = HERE.parent


def build(target, previous=None):
    with tempfile.TemporaryDirectory(dir=RUST, prefix=".rutas-") as tmp:
        work = Path(tmp)
        if previous:
            if (
                hashlib.sha256(previous.read_bytes()).hexdigest()
                != "c463f5fb18b1b7c795b2bf0257f24a73745c82bab14e24167208ebd65012876b"
            ):
                raise ValueError("La referencia debe ser la versión parches-amhw7hk9")
            with zipfile.ZipFile(previous) as z:
                for key in z.namelist():
                    if not key.startswith("rust/desktop/"):
                        continue
                    rel = Path(key).relative_to("rust/desktop")
                    if rel.parts[0] != "src" and str(rel) not in (
                        "Cargo.toml",
                        "Cargo.lock",
                        "build.rs",
                    ):
                        continue
                    file = work / rel
                    file.parent.mkdir(parents=True, exist_ok=True)
                    file.write_bytes(z.read(key))
        else:
            for name in ("Cargo.toml", "Cargo.lock", "build.rs"):
                shutil.copyfile(RUST / "desktop" / name, work / name)
            shutil.copytree(RUST / "desktop/src", work / "src")
        file = work / "src/widgets.cpp"
        src = file.read_text(encoding="utf8")
        needle = '        snapshot("0");'
        if src.count(needle) != 1:
            raise ValueError("No se ha encontrado la entrada de la prueba")
        file.write_text(
            src.replace(
                needle, (HERE / "dialog.inc").read_text(encoding="utf8") + needle
            ),
            encoding="utf8",
        )
        subprocess.run(
            [
                "cargo",
                "build",
                "--offline",
                "--release",
                "--locked",
                "--manifest-path",
                work / "Cargo.toml",
                "--target-dir",
                target,
            ],
            cwd=RUST.parent,
            check=True,
        )


if __name__ == "__main__":
    build(*(Path(p).resolve() for p in sys.argv[1:]))
