"""Prepare the same panel, action and width tests in an offscreen build."""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
sys.path.insert(0, str(RUST))
from sensor import compilar


def controller(previous):
    bar = (HERE / "rueda.inc").read_text(encoding="utf8") + (
        HERE / "barra.inc"
    ).read_text(encoding="utf8")
    mtf = (RUST / "panel_mtf/dialog.inc").read_text(encoding="utf8")
    controls = (RUST / "mandos/dialog.inc").read_text(encoding="utf8")
    # Use a genuinely scrolling height for all seven controls. The separate
    # wheel probe checks both fixed and scrolling headers, including at 768.
    assert controls.count("resize(1440,768);") == 1
    controls = controls.replace("resize(1440,768);", "resize(1440,700);")
    return bar + '\nif(QDir(sample).exists(".qa-mtf"))' + mtf + "\n" + controls


def build(destination, reference=None):
    compilar.controller = controller
    if reference is None:
        compilar.build(destination)
        return
    import hashlib
    import tempfile
    import zipfile

    if (
        hashlib.sha256(reference.read_bytes()).hexdigest()
        != "ec49e380acd9231b8b7ba5e22cb735d8af5ad33efbfb846427a0ff79200d7153"
    ):
        raise ValueError("Se requieren las fuentes distribucion-ui-x83p18ky")
    import shutil
    import subprocess

    with (
        tempfile.TemporaryDirectory(dir=RUST, prefix=".control-") as tmp,
        zipfile.ZipFile(reference) as archive,
    ):
        work = Path(tmp)
        for key in archive.namelist():
            if key.startswith("rust/desktop/src/") or key in (
                f"rust/desktop/{name}"
                for name in ("Cargo.toml", "Cargo.lock", "build.rs")
            ):
                f = work / Path(key).relative_to("rust/desktop")
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_bytes(archive.read(key))
        path = work / "src/widgets.cpp"
        code = path.read_text(encoding="utf8")
        marker = '        snapshot("0");'
        assert code.count(marker) == 1
        path.write_text(
            code.replace(marker, controller(True) + marker), encoding="utf8"
        )
        target = RUST / "target/functional-desktop"
        subprocess.run(
            [
                "cargo",
                "build",
                "--offline",
                "--release",
                "--locked",
                "--features",
                "standalone",
                "--manifest-path",
                work / "Cargo.toml",
                "--target-dir",
                target,
            ],
            cwd=RUST.parent,
            check=True,
        )
        destination.mkdir(parents=True)
        exe = "probraw-desktop.exe" if sys.platform == "win32" else "probraw-desktop"
        shutil.copy2(target / "release" / exe, destination / exe)


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3):
        raise SystemExit("SALIDA [ZIP_ANTERIOR]")
    build(*(Path(x).resolve() for x in sys.argv[1:]))
