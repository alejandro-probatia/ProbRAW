"""Compile the real-pixel probe in a disposable copy of the selected sources."""

import argparse
import hashlib
import subprocess
import sys
import tempfile
from pathlib import Path
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
sys.path.insert(0, str(RUST / "configuracion"))
import sonda

OLD = "ab708f9a5d4405ed37b05e45c6b74c44a3ed1875423b4addae26556d1f75b651"


def previous(archive):
    # Use the same dependency tree, build profile and probe for both desktops.
    if hashlib.sha256(archive.read_bytes()).hexdigest() != OLD:
        raise ValueError("El archivo no corresponde a la entrega anterior")
    with (
        tempfile.TemporaryDirectory(dir=RUST, prefix=".escala-") as folder,
        ZipFile(archive) as zipfile,
    ):
        crate = Path(folder)
        prefix = "rust/desktop/"
        for file in zipfile.namelist():
            if file.startswith(prefix):
                name = file[len(prefix) :]
                if name in ("Cargo.toml", "Cargo.lock", "build.rs") or name.startswith(
                    "src/"
                ):
                    path = crate / name
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(zipfile.read(file))
        path = crate / "src/widgets.cpp"
        code = path.read_text(encoding="utf-8")
        marker = '        snapshot("0");'
        if code.count(marker) != 1:
            raise RuntimeError("No se encuentra la entrada del visor")
        path.write_text(
            code.replace(
                marker, (HERE / "dialog.inc").read_text(encoding="utf8") + marker
            ),
            encoding="utf8",
            newline="\n",
        )
        subprocess.run(
            [
                "cargo",
                "build",
                "--offline",
                "--release",
                "--locked",
                "--manifest-path",
                str(crate / "Cargo.toml"),
                "--target-dir",
                str(sonda.OUT),
            ],
            cwd=RUST.parent,
            check=True,
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--anterior", type=Path)
    parser.add_argument(
        "--nef", action="store_true", help="Usar una carpeta separada para la cámara"
    )
    args = parser.parse_args()
    if args.nef:
        sonda.OUT = RUST / "target/escala-nef"
    if args.anterior:
        previous(args.anterior)
    else:
        sonda.HERE = HERE
        sonda.build()
