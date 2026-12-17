"""Use the same probe with the previous, hash-checked sources or the candidate."""

import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
OUT = RUST / "target/functional-detalle"


def build():
    with tempfile.TemporaryDirectory(dir=RUST, prefix=".panel-") as name:
        crate = Path(name)
        if sys.argv[1:]:
            if len(sys.argv) != 2 or not __debug__:
                raise SystemExit("Indique solo el ZIP de fuentes anterior, sin -O")
            before = json.loads((RUST / "tira/sources.json").read_bytes())
            with zipfile.ZipFile(sys.argv[1]) as z:
                for name, expected in before.items():
                    if name.startswith("rust/desktop/"):
                        relative = Path(name).relative_to("rust/desktop")
                        if relative.parts[0] not in (
                            "src",
                            "Cargo.toml",
                            "Cargo.lock",
                            "build.rs",
                        ):
                            continue
                        path = crate / relative
                        assert path.resolve().is_relative_to(crate)
                        content = z.read(name)
                        assert hashlib.sha256(content).hexdigest() == expected
                        path.parent.mkdir(parents=True, exist_ok=True)
                        path.write_bytes(content)
                # This reduction is shared with the CLI. Never use the
                # current reducer to reconstruct the previous desktop.
                shared = "rust/shared/lanczos.rs"
                data = z.read(shared)
                assert hashlib.sha256(data).hexdigest() == before[shared]
                path = crate / "src/thumbnail.rs"
                old = path.read_bytes()
                marker = b"../../shared/lanczos.rs"
                assert old.count(marker) == 1
                (crate / "src/lanczos.rs").write_bytes(data)
                path.write_bytes(old.replace(marker, b"lanczos.rs"))
        else:
            for f in ("Cargo.toml", "Cargo.lock", "build.rs"):
                shutil.copyfile(RUST / "desktop" / f, crate / f)
            shutil.copytree(RUST / "desktop/src", crate / "src")
        path = crate / "src/widgets.cpp"
        code = path.read_text(encoding="utf-8")
        marker = '        snapshot("0");'
        if code.count(marker) != 1:
            raise RuntimeError("Entrada de prueba desconocida")
        probe = (HERE / "dialog.inc").read_text(encoding="utf-8")
        path.write_text(code.replace(marker, probe + marker), encoding="utf-8")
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
