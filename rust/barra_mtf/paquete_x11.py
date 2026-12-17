"""Exercise the packaged Ubuntu program on a private X11 display."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from PIL import ImageGrab

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "rust"))
from distribucion_ui.menu_x11 import sha, xd


def run(binary, out, work):
    from panel_mtf.probar import fixture
    from PySide6.QtWidgets import QApplication

    app = QApplication([])
    clipboard = app.clipboard()
    folder = work / "case"
    original = fixture(folder, True)
    home = work / "home"
    home.mkdir()
    source = folder / "01_ORG/Borde.tiff"
    target = home / source.name
    shutil.copyfile(source, target)
    assert sha(target) == original[source]
    env = {
        k: os.environ[k]
        for k in (
            "XAUTHORITY",
            "DISPLAY",
            "LANG",
            "QT_QPA_PLATFORM",
            "HOME",
            "XDG_RUNTIME_DIR",
            "TMPDIR",
        )
    }
    env.update(
        QT_SCALE_FACTOR="1",
        PROBRAW_NATIVE_ONLY="1",
        ICC_DETERMINISTIC="1",
        ICC_ENABLE_ROTATION="0",
        PATH=str(binary.parent / "tools"),
        HOME=str(home),
        XDG_CACHE_HOME=str(work / "cache"),
        XDG_CONFIG_HOME=str(work / "config"),
        PROBRAW_HOME=str(work / "app"),
        PROBRAW_SETTINGS_DIR=str(work / "settings"),
        PROBRAW_PERFORMANCE_CONFIG=str(work / "hardware.json"),
    )

    def snap(name):
        time.sleep(0.35)
        ImageGrab.grab(xdisplay=os.environ["DISPLAY"], bbox=(0, 0, 1366, 858)).save(
            out / (name + ".png")
        )

    def click(x, y):
        xd("mousemove", x, y, "click", 1, "mousemove", 1900, 1090)
        time.sleep(0.35)

    def copy():
        clipboard.setText("control")
        app.processEvents()
        click(1231, 515)
        app.processEvents()
        return clipboard.text()

    with (out / "x11.log").open("wb") as log:
        proc = subprocess.Popen([binary], cwd=home, stdout=log, stderr=log, env=env)
        try:
            deadline = time.monotonic() + 20
            win = None
            while time.monotonic() < deadline and proc.poll() is None:
                ids = xd(
                    "search", "--onlyvisible", "--pid", proc.pid, allow=True
                ).splitlines()
                win = next(
                    (id for id in ids if "ProbRAW" in xd("getwindowname", id)), None
                )
                if win:
                    break
                time.sleep(0.1)
            assert win and Path(f"/proc/{proc.pid}/exe").resolve() == binary
            xd(
                "windowmove",
                win,
                0,
                0,
                "windowsize",
                win,
                1366,
                858,
                "windowfocus",
                win,
            )
            time.sleep(1.25)
            click(117, 131)
            time.sleep(0.7)
            click(370, 712)
            time.sleep(2.5)
            click(1280, 158)
            click(491, 161)
            snap("antes")
            click(1016, 515)
            xd("mousemove", 588, 350, "mousedown", 1)
            for i in range(1, 11):
                xd("mousemove", 588 + i * 10, 350 + i * 10)
            xd("mouseup", 1, "mousemove", 1900, 1090)
            time.sleep(2.2)
            snap("medir")
            value = copy()
            snap("copiar")
            print("clipboard", len(value), value[:70], flush=True)
            assert "MTF" in value and len(value) > 100
            (out / "informe.txt").write_text(value, encoding="utf8", newline="\n")
            libs = Path(f"/proc/{proc.pid}/maps").read_text()
            assert "libpython" not in libs and "PySide" not in libs
            # A wheel over an unfocused arrow must not change the unit
            # conversion. Focus the field and repeat to test the positive path.
            xd("mousemove", 1354, 641, "click", 4)
            time.sleep(0.35)
            hover = copy()
            snap("rueda")
            print("hover", len(hover), hover[:27], flush=True)
            (out / "rueda.txt").write_text(hover, encoding="utf8", newline="\n")
            click(1245, 641)
            xd("key", "ctrl+a", "4", "Return")
            time.sleep(0.35)
            xd("mousemove", 1354, 641, "click", 4)
            time.sleep(0.35)
            manual = copy()
            snap("manual")
            initial = json.loads(value)
            changed = json.loads(manual)
            assert initial["summary"]["mtf50"] == changed["summary"]["mtf50"]
            assert initial["summary"]["roi"] == changed["summary"]["roi"]
            assert initial["summary"]["pixel_pitch_um"] is None
            print("paso", changed["summary"]["pixel_pitch_um"], flush=True)
            print(
                "sin foco", json.loads(hover)["summary"]["pixel_pitch_um"], flush=True
            )
            assert changed["summary"]["pixel_pitch_um"] == 4.1
            assert hover == value
            (out / "manual.txt").write_text(manual, encoding="utf8", newline="\n")
            assert (
                changed["summary"]["measured_at"] == initial["summary"]["measured_at"]
            )
            # Editing the scale changes the displayed units. Only an explicit
            # measurement should replace the saved result.
            (sidecar,) = home.rglob("Borde.tiff.probraw.json")
            disk = json.loads(sidecar.read_bytes())["mtf_analysis"]
            assert disk == initial
            before = sha(sidecar)
            click(1068, 515)
            time.sleep(1)
            updated = copy()
            snap("actualizar")
            saved = json.loads(sidecar.read_bytes())["mtf_analysis"]
            assert json.loads(updated) == saved
            new = saved["summary"]
            assert new["measured_at"] > changed["summary"]["measured_at"]
            assert new["pixel_pitch_um"] == 4.1
            assert new["pixel_pitch_source"] == "manual_pixel_pitch"
            assert {**changed["summary"], "measured_at": new["measured_at"]} == new
            assert saved["curves"] == changed["curves"]
            (out / "actualizar.txt").write_text(updated, encoding="utf8", newline="\n")
            after = sha(sidecar)
            assert after != before
            click(1338, 515)
            snap("limpiar")
            assert copy() == "control"
            snap("vacio")
            assert sha(sidecar) == after
            assert sha(target) == original[source]
            data = {
                "desktop": sha(binary),
                "original": sha(target),
                "report": sha(out / "informe.txt"),
                "manual": sha(out / "manual.txt"),
                "sidecar": [before, after, sha(sidecar)],
                "updated": sha(out / "actualizar.txt"),
                "frames": {p.name: sha(p) for p in sorted(out.glob("*.png"))},
            }
            (out / "x11.json").write_text(
                json.dumps(data, indent=2) + "\n", encoding="utf8"
            )
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()


def main():
    if not __debug__ or len(sys.argv) not in (3, 4):
        raise SystemExit("EJECUTABLE SALIDA")
    binary = Path(sys.argv[1]).resolve(strict=True)
    out = Path(sys.argv[2]).resolve()
    if len(sys.argv) == 3:
        out.mkdir(parents=True)
        with tempfile.TemporaryDirectory(prefix="probraw-sharp-", dir="/tmp") as tmp:
            env = {
                "TMPDIR": tmp,
                "HOME": tmp,
                "XDG_RUNTIME_DIR": tmp,
                "QT_QPA_PLATFORM": "xcb",
                "PYTHONDONTWRITEBYTECODE": "1",
                "LANG": "C.UTF-8",
                "PATH": os.environ["PATH"],
                "PROBRAW_NATIVE_CLI": str(binary.parent / "probraw"),
                "PYTHONPATH": str(ROOT / "src"),
            }
            return subprocess.call(
                [
                    "xvfb-run",
                    "-a",
                    "-s",
                    "-screen 0 1920x1152x24 -dpi 96 -nolisten tcp",
                    sys.executable,
                    Path(__file__).resolve(),
                    binary,
                    out,
                    tmp,
                ],
                cwd=tmp,
                env=env,
            )
    base = Path(sys.argv[3])
    assert base == Path.cwd() and base == Path(os.environ["XDG_RUNTIME_DIR"])
    auth = Path(os.environ["XAUTHORITY"]).resolve(strict=True)
    assert auth.parent.parent == base and auth.parent.name.startswith("xvfb-run.")
    assert not os.getenv("WAYLAND_DISPLAY") and os.environ["QT_QPA_PLATFORM"] == "xcb"
    run(binary, out, base)


if __name__ == "__main__":
    raise SystemExit(main())
