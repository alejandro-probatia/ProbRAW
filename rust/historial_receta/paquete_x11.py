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
    source = home / "control.json"
    source.write_text(
        json.dumps(
            {
                "demosaic_algorithm": "linear",
                "demosaic_edge_quality": 6,
                "exposure_compensation": 1.25,
                "white_balance_mode": "camera_metadata",
                "output_space": "prophoto_rgb",
                "tone_curve": "linear",
                "profiling_mode": False,
            }
        ),
        encoding="utf8",
    )
    before = sha(source)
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
            icc = sha(binary.parent / "tools/argyll/ref/ProPhoto.icm")
            steps = {}

            def check(name, method, edge, ev):
                limit = time.monotonic() + 9
                values = None
                while time.monotonic() < limit and proc.poll() is None:
                    time.sleep(0.15)
                    side = home / "Carta.dng.probraw.json"
                    if not side.is_file():
                        continue
                    data = json.loads(side.read_bytes())
                    r = data["recipe"]
                    values = [
                        r["demosaic_algorithm"],
                        r["demosaic_edge_quality"],
                        r["exposure_compensation"],
                    ]
                    if values == [method, edge, ev]:
                        break
                snap(name)
                print(name, values, flush=True)
                assert proc.poll() is None and values == [method, edge, ev], (
                    name,
                    values,
                )
                assert (
                    data["source"]["sha256"] == original == sha(target)
                    and sha(source) == before
                )
                assert data["color_management"]["icc_profile_sha256"] == icc
                assert data["status"] == "configured"
                steps[name] = values

            click(1205, 459)
            xd("key", "ctrl+a", "4", "Return")
            check("edited", "dcb", 4, 0.0)
            click(1160, 262)
            xd("key", "ctrl+a")
            xd("type", "--delay", 15, "control.json")
            xd("key", "Return")
            check("loaded", "linear", 6, 1.25)
            # Leave the line editor. Ctrl+Z should act on the photograph.
            xd("key", "Tab")
            xd("key", "ctrl+z")
            check("undo_load", "dcb", 4, 0.0)
            xd("key", "ctrl+y")
            check("redo_load", "linear", 6, 1.25)
            click(1281, 304)
            check("reset", "dcb", 0, 0.0)
            xd("key", "ctrl+z")
            check("undo_reset", "linear", 6, 1.25)
            xd("key", "ctrl+y")
            check("redo_reset", "dcb", 0, 0.0)
            xd("key", "ctrl+z")
            check("previous", "linear", 6, 1.25)
            click(1205, 459)
            xd("key", "ctrl+a", "3", "Return")
            check("branch", "linear", 3, 1.25)
            xd("key", "Tab", "ctrl+y")
            time.sleep(0.9)
            check("after_branch", "linear", 3, 1.25)
            proc.terminate()
            proc.wait(timeout=8)
            proc = subprocess.Popen([binary], cwd=home, stdout=log, stderr=log, env=env)
            select_raw()
            check("reopen", "linear", 3, 1.25)
            click(1205, 459)
            xd("key", "ctrl+a", "2", "Return")
            check("new", "linear", 2, 1.25)
            xd("key", "Tab", "ctrl+z")
            check("restored", "linear", 3, 1.25)
            maps = Path(f"/proc/{proc.pid}/maps").read_text()
            assert "libpython" not in maps and "PySide" not in maps
            data = {
                "icc": icc,
                "desktop": sha(binary),
                "original": sha(target),
                "recipe": before,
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
