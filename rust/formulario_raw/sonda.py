"""Instrumented offscreen desktop. An optional second argument selects the original source archive."""

import hashlib
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
sys.path.insert(0, str(RUST))
from sensor import compilar


def controller(_old):
    code = (RUST / "mandos/dialog.inc").read_text(encoding="utf8")
    needle = '    states["wheel"]=wheels;'
    assert code.count(needle) == 1
    addition = (HERE / "panel.inc").read_text(encoding="utf8")
    return code.replace("resize(1440,768);", "resize(1440,700);").replace(
        needle, needle + "\n" + addition
    )


def build(out, previous=None):
    compilar.RUST = RUST
    compilar.controller = controller
    if previous is None:
        compilar.build(out)
        return
    assert (
        hashlib.sha256(previous.read_bytes()).hexdigest()
        == "861425c579a6f0be9957a5551e155915311d70408ef862df2d46c8f62203c237"
    )
    with (
        tempfile.TemporaryDirectory(dir=RUST, prefix=".original-") as tmp,
        zipfile.ZipFile(previous) as z,
    ):
        base = Path(tmp)
        for file in z.namelist():
            if file.startswith("rust/desktop/src/") or file in (
                "rust/desktop/Cargo.toml",
                "rust/desktop/build.rs",
                "rust/desktop/Cargo.lock",
            ):
                f = base / Path(file).relative_to("rust/desktop")
                f.parent.mkdir(exist_ok=True, parents=True)
                f.write_bytes(z.read(file))
        # The desktop and CLI share profile lookup. Use the archived resolver
        # when replaying the old desktop after a distribution fix.
        (base / "src/profile.rs").write_bytes(z.read("rust/shared/profile.rs"))
        entry = base / "src/main.rs"
        text = entry.read_text(encoding="utf8")
        marker = '#[path = "../../shared/profile.rs"]'
        assert text.count(marker) == 1
        entry.write_text(text.replace(marker, ""), encoding="utf8")
        code = base / "src/widgets.cpp"
        marker = '        snapshot("0");'
        s = code.read_text(encoding="utf8")
        assert s.count(marker) == 1
        code.write_text(s.replace(marker, controller(True) + marker), encoding="utf8")
        import subprocess

        target = RUST / "target/functional-desktop"
        subprocess.run(
            [
                "cargo",
                "build",
                "--release",
                "--offline",
                "--locked",
                "--features",
                "standalone",
                "--manifest-path",
                base / "Cargo.toml",
                "--target-dir",
                target,
            ],
            check=True,
            cwd=RUST.parent,
        )
        out.mkdir(parents=True)
        exe = "probraw-desktop" + (".exe" if sys.platform == "win32" else "")
        shutil.copy2(target / "release" / exe, out / exe)


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) not in (2, 3):
        raise SystemExit("SALIDA [FUENTES_PREVIAS]")
    build(*(Path(a).resolve() for a in sys.argv[1:]))
