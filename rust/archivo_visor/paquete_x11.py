"""Select only B with Ctrl + click and check which RAW received the edit."""

import json
import os
import subprocess
import sys
import time
from pathlib import Path

from PIL import ImageGrab
from PySide6.QtWidgets import QApplication

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "rust"))
import tempfile

from distribucion_ui.menu_x11 import sha, xd


def run(binary, out, work):
    from functional.closure.sensor import make_dng

    app = QApplication([])
    assert app.platformName() == "xcb"
    clipboard = app.clipboard()
    home = work / "home"
    home.mkdir()
    inputs = {}
    for k in ("A", "B"):
        photo = home / (k + ".dng")
        make_dng(photo, clipped=k == "B")
        inputs[photo.name] = sha(photo)
    env = {
        k: os.environ[k]
        for k in (
            "XAUTHORITY",
            "DISPLAY",
            "LANG",
            "QT_QPA_PLATFORM",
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
    captures = {}

    def click(x, y, ctrl=False):
        if ctrl:
            xd("keydown", "ctrl")
        try:
            xd("mousemove", x, y, "click", 1, "mousemove", 1900, 1090)
        finally:
            if ctrl:
                xd("keyup", "ctrl")
        time.sleep(0.4)

    with (out / "x11.log").open("wb") as log:
        proc = subprocess.Popen([binary], cwd=home, stdout=log, stderr=log, env=env)
        try:
            deadline = time.monotonic() + 25
            win = None
            while time.monotonic() < deadline and proc.poll() is None:
                ids = xd(
                    "search", "--onlyvisible", "--pid", proc.pid, allow=True
                ).splitlines()
                win = next(
                    (w for w in ids if "ProbRAW" in xd("getwindowname", w)), None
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

            def snap(name):
                time.sleep(1.8)
                f = out / (name + ".png")
                ImageGrab.grab(
                    xdisplay=os.environ["DISPLAY"], bbox=(0, 0, 1366, 858)
                ).save(f)
                captures[name] = {
                    "image": sha(f),
                    "title": xd("getwindowname", win).strip(),
                }

            time.sleep(1.2)
            click(117, 131)
            time.sleep(0.8)
            click(515, 713)
            snap("inicial")
            click(370, 713, True)
            snap("ambas")
            click(370, 713, True)
            snap("restante")
            clipboard.setText("sin dato")
            app.processEvents()
            click(881, 164)
            xd("key", "ctrl+c")
            for _ in range(8):
                app.processEvents()
                time.sleep(0.03)
            copied = clipboard.text() == str(home / "B.dng")
            click(1323, 158)
            click(1205, 459)
            xd("key", "ctrl+a", "5", "Return")
            snap("borde")
            assert inputs == {p.name: sha(p) for p in home.glob("*.dng")}
            files = {}
            for f in home.glob("*.probraw.json"):
                side = json.loads(f.read_bytes())
                files[f.name] = {
                    "sha256": sha(f),
                    "original": side["source"]["sha256"],
                    "border": side["recipe"]["demosaic_edge_quality"],
                }
            maps = Path(f"/proc/{proc.pid}/maps").read_text()
            assert "libpython" not in maps and "PySide" not in maps
            data = {
                "desktop": sha(binary),
                "captures": captures,
                "inputs": inputs,
                "copyB": copied,
                "files": files,
            }
            (out / "x11.json").write_text(
                json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
            )
            print([v["title"] for v in captures.values()], copied, files, flush=True)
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
        with tempfile.TemporaryDirectory(
            prefix="probraw-strip-", dir="/dev/shm"
        ) as tmp:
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
