"""Prueba el menú Perfil ICC y el portapapeles de un servidor X11 privado."""

import json
import os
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
    import shutil

    from PySide6.QtWidgets import QApplication

    from probraw.qa_compare import compare_qa_reports

    app = QApplication([])
    clipboard = app.clipboard()
    home = work / "home"
    home.mkdir()
    src = Path(os.environ["DATOS_QA"])
    paths = [home / (k + ".json") for k in "ABC"]
    for path in paths:
        shutil.copyfile(src / path.name, path)
    original = {p.name: sha(p) for p in paths}
    expected = json.dumps(compare_qa_reports(paths), indent=2, ensure_ascii=False)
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
        ImageGrab.grab(
            xdisplay=os.environ["DISPLAY"],
            bbox=(0, 0, 1366, 858),
        ).save(out / (name + ".png"))

    def click(x, y):
        xd("mousemove", x, y, "click", 1, "mousemove", 1900, 1090)
        time.sleep(0.35)

    with (out / "x11.log").open("wb") as log:
        proc = subprocess.Popen([binary], cwd=home, stdout=log, stderr=log, env=env)
        try:

            def start():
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

            start()

            def windows():
                return [
                    xd("getwindowname", win).strip()
                    for win in xd(
                        "search", "--onlyvisible", "--pid", proc.pid, allow=True
                    ).splitlines()
                ]

            def focus(prefix):
                ids = xd(
                    "search", "--onlyvisible", "--pid", proc.pid, allow=True
                ).splitlines()
                exact = [w for w in ids if xd("getwindowname", w).startswith(prefix)]
                assert len(exact) == 1, windows()
                xd("windowfocus", exact[0])
                time.sleep(0.14)
                assert xd("getwindowfocus").strip() == exact[0]

            def opened():
                click(242, 10)
                click(289, 73)
                time.sleep(0.65)
                titles = windows()
                if "Comparar reportes QA de sesion" not in titles:
                    snap("selector")
                    raise AssertionError(titles)
                focus("Comparar reportes QA de sesion")

            def select(all_rows):
                click(515, 261)
                if all_rows:
                    xd("key", "shift+Down", "shift+Down")
                    snap("entradas")
                click(941, 543)
                time.sleep(0.65)

            def copy(name):
                focus("ProbRAW -")
                snap(name)
                click(1132, 778)
                xd("key", "ctrl+a", "ctrl+c")
                time.sleep(0.45)
                value = clipboard.text()
                print(name, len(value), value == expected, flush=True)
                assert value == expected
                return value

            opened()
            select(True)
            if len(windows()) != 1:
                snap("seleccion")
            assert len(windows()) == 1, windows()
            content = copy("tres")
            opened()
            xd("key", "Escape")
            time.sleep(0.6)
            assert copy("cancelar") == content
            opened()
            select(False)
            snap("uno")
            assert "Comparacion QA" in windows(), windows()
            focus("Comparacion QA")
            xd("key", "Return")
            time.sleep(0.45)
            assert copy("conservado") == content
            assert original == {p.name: sha(p) for p in paths}
            import hashlib

            data = {
                "originals": original,
                "clipboard": hashlib.sha256(content.encode()).hexdigest(),
                "length": len(content),
                "copies": 3,
                "warning": True,
                "desktop": sha(binary),
                "screens": {f.name: sha(f) for f in sorted(out.glob("*.png"))},
            }
            maps = Path(f"/proc/{proc.pid}/maps").read_text()
            assert "libpython" not in maps and "PySide" not in maps
            (out / "registros.json").write_text(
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
    if not __debug__ or len(sys.argv) not in (4, 5):
        raise SystemExit("EJECUTABLE SALIDA INFORMES")
    binary = Path(sys.argv[1]).resolve(strict=True)
    out = Path(sys.argv[2]).resolve()
    if len(sys.argv) == 4:
        out.mkdir(parents=True)
        with tempfile.TemporaryDirectory(prefix="probraw-raw-", dir="/dev/shm") as tmp:
            env = {
                "TMPDIR": tmp,
                "HOME": tmp,
                "XDG_RUNTIME_DIR": tmp,
                "QT_QPA_PLATFORM": "xcb",
                "PYTHONDONTWRITEBYTECODE": "1",
                "LANG": "C.UTF-8",
                "DATOS_QA": str(Path(sys.argv[3]).resolve(strict=True)),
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
                    "privado",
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
