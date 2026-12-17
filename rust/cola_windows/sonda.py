"""Compilar una sonda privada y reproducible para Qt y Windows."""

import os
import shutil
import sys
import tempfile
import zipfile
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
sys.path.insert(0, str(RUST))


def controller(_old):
    head, sep, _ = (RUST / "monitor/dialog.inc").read_text("utf8").partition(
        '    if(root.exists(".qa-cancel"))'
    )
    assert sep
    return head + (HERE / "ensayo.inc").read_text("utf8")


def instrument(base):
    # Fail at the publish boundary, after staging a real TIFF and its Proof.
    # ERROR_DISK_FULL is injected only in the probe, never on a volume.
    file = base / "src/delivery.rs"
    text = file.read_text("utf8")
    mark = '            f.persist_noclobber(&path).map_err(|e| e.to_string())?;'
    assert text.count(mark) == 1
    text = text.replace(mark, '''            if path == out && folder.join(".qa-sin-espacio").is_file() {
                return Err(std::io::Error::from_raw_os_error(112).to_string());
            }
''' + mark)
    file.write_text(text, encoding="utf8")
    file = base / "src/session.rs"
    text = file.read_text("utf8")
    mark = '        output\n            .write_all(&bytes)'
    assert text.count(mark) == 1
    text = text.replace(mark, '''        if self.root.join(".qa-sesion-llena").is_file()
            && data["queue"].as_array().is_some_and(|q| q.iter().any(|r| r["status"]=="done")) {
            return Err(std::io::Error::from_raw_os_error(112).to_string());
        }
''' + mark)
    file.write_text(text, encoding="utf8")


def build(out, previous=None):
    import subprocess
    assert sys.platform == "win32" and not out.exists()
    with tempfile.TemporaryDirectory(dir=RUST, prefix=".interrumpir-") as tmp:
        base = Path(tmp)
        if previous:
            assert sha256(previous.read_bytes()).hexdigest() == "ee2dd0512880d5ceedead01a1398b61ccb0524b0aa21f2ecce162bd749a5e49e"
            with zipfile.ZipFile(previous) as z:
                for file in z.namelist():
                    if file.startswith("rust/desktop/src/") or file in (
                        "rust/desktop/Cargo.toml", "rust/desktop/build.rs", "rust/desktop/Cargo.lock",
                    ):
                        f = base / Path(file).relative_to("rust/desktop")
                        f.parent.mkdir(exist_ok=True, parents=True)
                        f.write_bytes(z.read(file))
        else:
            for name in ("Cargo.toml", "Cargo.lock", "build.rs"):
                shutil.copyfile(RUST / "desktop" / name, base / name)
            shutil.copytree(RUST / "desktop/src", base / "src")
        instrument(base)
        file = base / "src/widgets.cpp"
        text = file.read_text("utf8")
        marker = '        snapshot("0");'
        assert text.count(marker) == 1
        file.write_text(text.replace(marker, controller(bool(previous)) + marker), encoding="utf8")
        target = RUST / "target/functional-desktop"
        subprocess.run(["cargo", "build", "--release", "--offline", "--locked", "--features",
                        "standalone", "--manifest-path", base / "Cargo.toml", "--target-dir", target],
                       cwd=RUST.parent, check=True)
        out.mkdir(parents=True)
        shutil.copyfile(target / "release/probraw-desktop.exe", out / "probraw-desktop.exe")
        cli = Path(os.environ["PROBRAW_NATIVE_CLI"]).resolve(strict=True)
        for name in ("c2pa", "native"):
            shutil.copytree(cli.parent / name, out / name)


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) not in (2, 3):
        raise SystemExit("SALIDA [FUENTES_ANTERIORES]")
    build(*(Path(a).resolve() for a in sys.argv[1:]))
