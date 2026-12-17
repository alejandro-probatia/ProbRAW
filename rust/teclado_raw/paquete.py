"""Compara tecla, selección guardada y cancelación con el DNG del paquete en X11."""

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
            bbox=(0, 0, 1500 if name in {"inicio", "fin", "fin-esc"} else 1366, 858),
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
            side = target.with_name(target.name + ".probraw.json")
            profile = sha(binary.parent / "tools/argyll/ref/ProPhoto.icm")

            def wait_menu(present):
                limit = time.monotonic() + 5
                while time.monotonic() < limit:
                    ids = xd(
                        "search", "--onlyvisible", "--pid", proc.pid, allow=True
                    ).splitlines()
                    if len(ids) == (2 if present else 1):
                        return
                    time.sleep(0.05)
                raise RuntimeError("Estado de la lista inesperado")

            def state():
                if not side.exists():
                    return None
                data = json.loads(side.read_bytes())
                assert data["source"]["sha256"] == original
                assert data["color_management"]["icc_profile_sha256"] == profile
                assert data["recipe"]["demosaic_edge_quality"] == 0
                return data["recipe"]["demosaic_algorithm"]

            steps = []
            for name, keys, accept in [
                ("abajo", ["Home", "Down"], "Return"),
                ("fin-esc", ["End"], "Escape"),
                ("fin", ["End"], "Return"),
                ("inicio", ["Home"], "Return"),
                ("fin-arriba", ["End", "Up"], "Return"),
                ("inicio-abajo", ["Home", "Down"], "Return"),
                ("fin-abajo", ["End", "Down"], "Return"),
                ("inicio-esc", ["Home"], "Escape"),
                ("inicio-arriba", ["Home", "Up"], "Return"),
            ]:
                before = sha(side) if side.exists() else None
                click(1310, 404)
                wait_menu(True)
                xd("key", "--delay", 60, *keys)
                if name in {"inicio", "fin", "fin-esc"}:
                    snap(name)
                assert (sha(side) if side.exists() else None) == before
                xd("key", accept)
                wait_menu(False)
                time.sleep(1.3)
                if name in {"abajo", "fin", "fin-arriba", "fin-abajo", "inicio-arriba"}:
                    snap(name + "-resultado")
                after = sha(side)
                if accept == "Escape":
                    assert after == before
                steps.append([name, state(), before == after])
                assert original == sha(target)
                print(steps[-1], flush=True)
            maps = Path(f"/proc/{proc.pid}/maps").read_text()
            assert "libpython" not in maps and "PySide" not in maps
            data = {
                "desktop": sha(binary),
                "original": original,
                "icc": profile,
                "keys": steps,
                "screens": {f.name: sha(f) for f in sorted(out.glob("*.png"))},
            }
            (out / "lista.json").write_text(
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
                "PROBRAW_TEST_MTF": os.getenv("PROBRAW_TEST_MTF", "0"),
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
    if os.getenv("PROBRAW_TEST_MTF") == "1":
        from barra_mtf.paquete_x11 import run as measure

        measure(binary, out, base)
        home = base / "home"
        target = home / "Borde.tiff"
        side = target.with_name(target.name + ".probraw.json")
        snapshot = json.loads((out / "x11.json").read_bytes())
        assert snapshot["sidecar"][-1] == sha(side) and snapshot["original"] == sha(
            target
        )
        source = json.loads(side.read_bytes())["source"]
        record = {
            "original": sha(target),
            "recorded": source["sha256"],
            "sidecar": sha(side),
            "desktop": sha(binary),
        }
        print("Huella guardada", record["recorded"], flush=True)
        (out / "huella.json").write_text(
            json.dumps(record, indent=2) + "\n", encoding="utf8"
        )
    else:
        run(binary, out, base)


if __name__ == "__main__":
    raise SystemExit(main())
