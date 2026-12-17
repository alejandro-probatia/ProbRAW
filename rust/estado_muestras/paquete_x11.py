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
                click(1075, 158)
                click(19, 271)

            select_raw()
            icc = sha(binary.parent / "tools/argyll/ref/ProPhoto.icm")
            steps = {}

            def check(name, ev):
                limit = time.monotonic() + 12
                side = home / "Carta.dng.probraw.json"
                last = None
                while time.monotonic() < limit and proc.poll() is None:
                    time.sleep(0.15)
                    if not side.is_file():
                        continue
                    doc = json.loads(side.read_bytes())
                    rows = doc.get("color_samples", {}).get("samples", [])
                    actual = doc.get("render_adjustments", {}).get("brightness_ev", 0.0)
                    last = (
                        len(rows),
                        actual,
                        rows[0].get("reading_status") if rows else None,
                    )
                    if last == (1, ev, "ok"):
                        break
                snap(name)
                print(name, last, flush=True)
                assert proc.poll() is None and last == (1, ev, "ok")
                assert doc["source"]["sha256"] == original == sha(target)
                if ev:
                    assert doc["color_management"]["icc_profile_sha256"] == icc
                steps[name] = {
                    "ev": actual,
                    "rgb": rows[0]["rgb"],
                    "lab": rows[0]["lab"],
                    "x": rows[0]["x"],
                    "y": rows[0]["y"],
                    "status": rows[0]["reading_status"],
                }

            click(681, 164)
            time.sleep(1.5)
            click(376, 235)
            time.sleep(1.1)
            click(681, 164)
            check("original", 0)
            click(1171, 810)
            xd("key", "Home")
            check("dark", -2)
            xd("key", "ctrl+z")
            check("undo", 0)
            xd("key", "ctrl+y")
            check("redo", -2)
            proc.terminate()
            proc.wait(timeout=8)
            proc = subprocess.Popen([binary], cwd=home, stdout=log, stderr=log, env=env)
            select_raw()
            check("reopen", -2)
            assert steps["original"] == steps["undo"]
            assert steps["dark"] == steps["redo"] == steps["reopen"]
            assert steps["original"]["rgb"] != steps["dark"]["rgb"]
            maps = Path(f"/proc/{proc.pid}/maps").read_text()
            assert "libpython" not in maps and "PySide" not in maps
            data = {
                "icc": icc,
                "desktop": sha(binary),
                "original": sha(target),
                "steps": steps,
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
        with tempfile.TemporaryDirectory(prefix="probraw-lab-", dir="/dev/shm") as tmp:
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
