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


def controller(old):
    src = (RUST / "panel_mtf/dialog.inc").read_text(encoding="utf8")
    if not old:
        src = src.replace(
            "mtfTimer.isActive() ||", "pitchTimer.isActive() || mtfTimer.isActive() ||"
        )
    src = src.replace(
        '{"pitch",rect(detail.pitch)}',
        """
            {"value", detail.pitch->value()}, {"origin",detail.pitchOrigin},
            {"scale",detail.source->text()}, {"fullLabel",detail.source->height()>=detail.source->heightForWidth(detail.source->width())},
            {"pitch",rect(detail.pitch)}""",
    )
    src = src.replace(
        'if(cmd.contains("edit"))',
        """
        if(cmd.contains("mmX"))detail.mmX->setValue(cmd["mmX"].toDouble());
        if(cmd.contains("mmY"))detail.mmY->setValue(cmd["mmY"].toDouble());
        if(cmd.contains("edit"))""",
    )
    if not old:
        src = src.replace(
            'if(cmd.contains("pitch"))',
            """
        if(cmd.contains("interrupt")){
            QElapsedTimer t;
            t.start();
            while(!pitchReader && t.elapsed()<30000){
                QCoreApplication::processEvents();
                QThread::msleep(2);
            }
            require(bool(pitchReader),"No hay una estimación en curso");
            if(cmd["interrupt"].isBool()){
                edgeRoi=QRect(190,110,99,99);
                measuredPath=current;
                measureEdge(true);
                require(waitingForPitch,"Se midió antes de recibir los metadatos");
                if(!cmd["interrupt"].toBool())edgeAction(6);
            }else if(cmd["interrupt"].isString())choose(cmd["interrupt"].toString());
            else detail.pitch->setValue(cmd["interrupt"].toDouble());
        }
        if(cmd.contains("pitch"))""",
        )
    return src


def build(destination, previous=None):
    target = RUST / "target/functional-desktop"
    with tempfile.TemporaryDirectory(dir=RUST, prefix=".sensor-") as tmp:
        work = Path(tmp)
        if previous:
            if (
                hashlib.sha256(previous.read_bytes()).hexdigest()
                != "92f4ecfdde99790c61e84f6745f06c6c5a564d6ae5f7f6ecb450adc74acba200"
            ):
                raise ValueError(
                    "La referencia debe ser la versión reperfilado-ig31wujv"
                )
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
            src.replace(needle, controller(bool(previous)) + needle),
            encoding="utf8",
        )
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
    exe = "probraw-desktop" + (".exe" if sys.platform == "win32" else "")
    shutil.copy2(target / "release" / exe, destination / exe)


if __name__ == "__main__":
    build(*(Path(p).resolve() for p in sys.argv[1:]))
