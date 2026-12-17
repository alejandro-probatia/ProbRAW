"""Exercise the packaged Ubuntu program on a private X11 display."""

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
    from functional.closure.sensor import make_dng
    from PySide6.QtWidgets import QApplication

    app = QApplication([])
    clipboard = app.clipboard()
    home = work / "home"
    home.mkdir()
    target = home / "Carta.dng"
    make_dng(target)
    original = sha(target)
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
            bbox=(0, 0, 1500 if name == "lista" else 1366, 858),
        ).save(out / (name + ".png"))

    def click(x, y):
        xd("mousemove", x, y, "click", 1, "mousemove", 1900, 1090)
        time.sleep(0.35)

    with (out / "x11.log").open("wb") as log:
        proc = subprocess.Popen([binary], cwd=home, stdout=log, stderr=log, env=env)
        try:

            def select_raw():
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
                click(1323, 158)

            select_raw()
            snap("inicio")
            # Edit a temporary path. Clearing it must not affect the original.
            click(1160, 262)
            xd("key", "ctrl+a")
            xd("type", "--delay", 15, "Prueba-RAW.yml")
            snap("ruta")

            def copied():
                clipboard.setText("sin dato")
                app.processEvents()
                xd("key", "ctrl+a", "ctrl+c")
                time.sleep(0.2)
                app.processEvents()
                return clipboard.text()

            typed = copied()
            click(1268, 264)
            click(1160, 262)
            cleared = copied()
            snap("borrada")
            print("path", typed, cleared, flush=True)
            click(1310, 404)
            snap("lista")
            click(1150, 539)
            time.sleep(1.7)
            snap("lineal")

            def state():
                found = list(home.rglob("Carta.dng.probraw.json"))
                assert len(found) == 1
                data = json.loads(found[0].read_bytes())
                color = data["color_management"]
                assert (
                    color["icc_profile_sha256"] == icc
                    and color["icc_profile_role"] == "generic_output_icc"
                )
                assert (
                    data["source"]["sha256"] == original
                    and data["status"] == "configured"
                )
                return {
                    k: data["recipe"][k]
                    for k in [
                        "demosaic_algorithm",
                        "demosaic_edge_quality",
                        "false_color_suppression_steps",
                    ]
                }

            icc = sha(binary.parent / "tools/argyll/ref/ProPhoto.icm")
            assert typed == "Prueba-RAW.yml" and cleared == "sin dato"
            first = state()
            click(1205, 459)
            xd("key", "ctrl+a", "5", "Return")
            time.sleep(1.6)
            snap("borde")
            second = state()
            print("first", first, "second", second, flush=True)
            proc.terminate()
            proc.wait(timeout=8)
            proc = subprocess.Popen([binary], cwd=home, stdout=log, stderr=log, env=env)
            select_raw()
            snap("reabrir")
            click(1205, 459)
            value = copied()
            print("reopened", value, flush=True)
            assert value == "5" and state() == second
            click(1309, 403)
            xd("key", "Home", "Return")
            time.sleep(1.8)
            snap("dcb")
            third = state()
            print("third", third, flush=True)
            click(1281, 304)
            time.sleep(1.7)
            snap("restablecer")
            fourth = state()
            print("reset", fourth, flush=True)
            maps = Path(f"/proc/{proc.pid}/maps").read_text()
            assert "libpython" not in maps and "PySide" not in maps
            assert sha(target) == original
            assert [first, second, third, fourth] == [
                {
                    "demosaic_algorithm": m,
                    "demosaic_edge_quality": q,
                    "false_color_suppression_steps": 0,
                }
                for m, q in [("linear", 0), ("linear", 5), ("dcb", 5), ("dcb", 0)]
            ]
            data = {
                "icc": icc,
                "reopened": value,
                "desktop": sha(binary),
                "original": sha(target),
                "path": [typed, cleared],
                "steps": [first, second, third, fourth],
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
        with tempfile.TemporaryDirectory(prefix="probraw-raw-", dir="/dev/shm") as tmp:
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
