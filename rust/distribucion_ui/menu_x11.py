"""Exercise the Ubuntu binary and clipboard in an isolated X11 server."""

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from PIL import ImageGrab


def main():
    global binary, out, base, app, clipboard
    if not __debug__ or len(sys.argv) not in (3, 4):
        raise SystemExit("EJECUTABLE SALIDA")
    binary = Path(sys.argv[1]).resolve(strict=True)
    out = Path(sys.argv[2]).resolve()
    if len(sys.argv) == 3:
        with tempfile.TemporaryDirectory(prefix="probraw-menu-", dir="/tmp") as tmp:
            env = {k: os.environ[k] for k in ("PATH", "LANG") if k in os.environ}
            env.update(
                TMPDIR=tmp,
                HOME=tmp,
                XDG_RUNTIME_DIR=tmp,
                QT_QPA_PLATFORM="xcb",
                PYTHONDONTWRITEBYTECODE="1",
            )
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
    from PySide6.QtWidgets import QApplication

    app = QApplication([])
    clipboard = app.clipboard()
    out.mkdir(parents=True)
    data = {"exe": sha(binary), "cases": {}}
    for name, path in [("larga", "Árbol ñ " + "W" * 70 + "0123"), ("corta", "a")]:
        data["cases"][name] = run(name, path, 228)
    data["frames"] = {p.name: sha(p) for p in sorted(out.glob("*.png"))}
    (out / "x11.json").write_text(json.dumps(data, indent=2) + "\n", encoding="utf8")
    assert all(
        r["mouse"] and r["menu"] and r["shortcut"] and r["cancel"]
        for r in data["cases"].values()
    )


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def xd(*args, allow=False):
    return subprocess.run(
        ["xdotool", *map(str, args)],
        capture_output=True,
        timeout=5,
        text=True,
        check=not allow,
    ).stdout.strip()


def readclip():
    for i in range(4):
        app.processEvents()
        time.sleep(0.07)
    return clipboard.text()


def snap(name):
    time.sleep(0.25)
    ImageGrab.grab(xdisplay=os.environ["DISPLAY"], bbox=(0, 0, 1366, 858)).save(
        out / (name + ".png")
    )


def run(seq, variant, y):
    # The sandbox is 58 characters long in both cases so the same label is hit.
    with tempfile.TemporaryDirectory(
        prefix=seq + "-" + "i" * (58 - len(str(base)) - len(seq) - 10), dir=base
    ) as tmp:
        root = Path(tmp)
        assert len(tmp) == 58
        home = root / variant
        home.mkdir()
        env = {key: os.environ[key] for key in ("XAUTHORITY", "DISPLAY")}
        env.update(
            QT_QPA_PLATFORM="xcb",
            QT_SCALE_FACTOR="1",
            PROBRAW_NATIVE_ONLY="1",
            ICC_DETERMINISTIC="1",
            ICC_ENABLE_ROTATION="0",
            LANG="C.UTF-8",
            PATH=str(binary.parent / "tools"),
            HOME=str(home),
            TMPDIR=tmp,
            XDG_CACHE_HOME=str(root / "cache"),
            XDG_CONFIG_HOME=str(root / "config"),
            PROBRAW_HOME=str(root / "app"),
            PROBRAW_SETTINGS_DIR=str(root / "settings"),
            PROBRAW_PERFORMANCE_CONFIG=str(root / "hardware.json"),
        )
        with (out / (seq + ".log")).open("wb") as log:
            proc = subprocess.Popen([binary], cwd=home, stdout=log, stderr=log, env=env)
            try:
                deadline = time.monotonic() + 20
                w = None
                while time.monotonic() < deadline and proc.poll() is None:
                    ids = xd(
                        "search", "--onlyvisible", "--pid", proc.pid, allow=True
                    ).splitlines()
                    w = next(
                        (id for id in ids if "ProbRAW" in xd("getwindowname", id)), None
                    )
                    if w:
                        break
                    time.sleep(0.1)
                assert w and Path(f"/proc/{proc.pid}/exe").resolve() == binary
                xd("windowmove", w, 0, 0, "windowsize", w, 1366, 858, "windowfocus", w)
                time.sleep(1.3)
                xd("mousemove", 117, 131, "click", 1, "mousemove", 1870, 1110)
                time.sleep(0.75)
                snap(seq + "-path")
                clipboard.setText("control")
                app.processEvents()
                xd("mousemove", 150, y, "click", 3)
                snap(seq + "-menu")
                xd("key", "Down", "Return")
                menu = readclip()
                print(
                    seq,
                    "copiar",
                    menu == str(home),
                    "chars",
                    len(menu),
                    len(str(home)),
                    flush=True,
                )
                clipboard.setText("clic")
                app.processEvents()
                xd("mousemove", 150, y, "click", 3)
                time.sleep(0.2)
                xd("mousemove", 187, y + 12, "click", 1)
                mouse = readclip()
                print(seq, "ratón", mouse == str(home), flush=True)
                clipboard.setText("control-2")
                app.processEvents()
                xd("mousemove", 150, y, "click", 1, "key", "ctrl+c")
                key = readclip()
                print(seq, "atajo", key == str(home), flush=True)
                clipboard.setText("sin cambios")
                app.processEvents()
                xd("mousemove", 150, y, "click", 3, "key", "Escape")
                cancel = readclip() == "sin cambios"
                print(seq, "cancelar", cancel, flush=True)
                libraries = Path(f"/proc/{proc.pid}/maps").read_text()
                assert "libpython" not in libraries and "PySide" not in libraries
                return {
                    "length": len(str(home)),
                    "mouse": mouse == str(home),
                    "menu": menu == str(home),
                    "shortcut": key == str(home),
                    "cancel": cancel,
                }
            finally:
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()


if __name__ == "__main__":
    raise SystemExit(main())
