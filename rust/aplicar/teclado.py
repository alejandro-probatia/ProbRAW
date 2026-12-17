"""Send Ctrl+R to the shipped desktop on a fresh, private X server."""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from PIL import Image, ImageChops, ImageGrab

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from plataformas.x11 import ROOT, digest, require, xd

SIZE = (1440, 900)
TABS = [("sesion", 32), ("ajustar", 117), ("cola", 270)]


def wait_window(proc, title):
    stop = time.monotonic() + 15
    while time.monotonic() < stop and proc.poll() is None:
        for wid in xd(
            "search", "--onlyvisible", "--pid", proc.pid, optional=True
        ).splitlines():
            if title in xd("getwindowname", wid, optional=True):
                return wid
        time.sleep(0.08)
    raise RuntimeError(f"No se encontró la ventana {title!r}")


def capture(args, side, tools):
    base = args.private / "isolated"
    base.mkdir()
    home = base / "home"
    home.mkdir()
    env = {k: os.environ[k] for k in ("DISPLAY", "XAUTHORITY")}
    env.update(
        QT_QPA_PLATFORM="xcb",
        QT_SCALE_FACTOR="1",
        PROBRAW_NATIVE_ONLY="1",
        ICC_DETERMINISTIC="1",
        LANG="C.UTF-8",
        PATH=str(tools),
        HOME=str(home),
        TMPDIR=str(base),
        XDG_CACHE_HOME=str(base / "cache"),
        XDG_CONFIG_HOME=str(base / "config"),
        PROBRAW_HOME=str(base / "app"),
        PROBRAW_SETTINGS_DIR=str(base / "settings"),
        PROBRAW_PERFORMANCE_CONFIG=str(base / "hardware.json"),
    )
    command = [args.binary]
    if side == "python":
        command = [sys.executable, "-m", "probraw.gui"]
        env.update(PYTHONPATH=str(ROOT / "src"), PYTHONDONTWRITEBYTECODE="1")
    outcomes = {}
    with (base / "process.log").open("wb") as stream:
        proc = subprocess.Popen(
            command, cwd=home, env=env, stdout=stream, stderr=stream
        )
        try:
            window = wait_window(proc, "ProbRAW")
            xd("windowmove", window, 0, 0, "windowsize", window, *SIZE)
            time.sleep(2.2)
            for name, x in TABS:
                xd(
                    "windowfocus",
                    window,
                    "mousemove",
                    x,
                    131,
                    "click",
                    1,
                    "mousemove",
                    1918,
                    1148,
                )
                time.sleep(0.45)
                xd("key", "ctrl+r")
                dialog = wait_window(proc, "Info")
                require(dialog != window, "Se esperaba un aviso modal")
                time.sleep(0.4)
                geo = dict(
                    r.split("=", 1)
                    for r in xd("getwindowgeometry", "--shell", dialog).splitlines()
                )
                bounds = [int(geo[k]) for k in ("X", "Y", "WIDTH", "HEIGHT")]
                require(
                    0 <= bounds[0] < SIZE[0] - bounds[2]
                    and 0 <= bounds[1] < SIZE[1] - bounds[3],
                    "Diálogo fuera de la captura",
                )
                path = args.out / f"{side}-{name}.png"
                img = ImageGrab.grab(xdisplay=os.environ["DISPLAY"], bbox=(0, 0, *SIZE))
                require(img.size == SIZE and img.mode == "RGB", "Captura X11 inválida")
                img.save(path)
                outcomes[name] = {
                    "dialog": bounds,
                    "title": xd("getwindowname", dialog),
                    "png": digest(path),
                }
                xd("windowfocus", dialog, "key", "Escape")
                time.sleep(0.3)
                ids = xd(
                    "search", "--onlyvisible", "--pid", proc.pid, optional=True
                ).splitlines()
                require(window in ids and dialog not in ids, "Escape no cerró el aviso")
            require(
                len({v["png"] for v in outcomes.values()}) == 3,
                "No se alcanzaron las tres pestañas",
            )
            if side == "rust":
                libs = Path(f"/proc/{proc.pid}/maps").read_text()
                require(
                    "libpython" not in libs
                    and "PySide" not in libs
                    and Path(f"/proc/{proc.pid}/exe").resolve() == args.binary,
                    "No se ha probado el ejecutable autónomo",
                )
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=6)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
    base.rename(args.private / side)
    return outcomes


def run(args):
    auth = Path(os.environ.get("XAUTHORITY", ""))
    require(
        re.fullmatch(r":[0-9]+", os.environ.get("DISPLAY", ""))
        and auth.is_file()
        and auth.parent.name.startswith("xvfb-run.")
        and auth.parent.parent == args.private
        and args.private.stat().st_uid == os.getuid()
        and args.private.stat().st_mode & 0o077 == 0,
        "Se necesita una instancia privada de Xvfb",
    )
    tools = args.private / "bin"
    tools.mkdir()
    for name in ("colprof", "xicclu", "cctiff", "iccdump", "exiftool"):
        if tool := shutil.which(name):
            (tools / name).symlink_to(tool)
    left, right = [capture(args, side, tools) for side in ("python", "rust")]
    screens = {}
    for name, _ in TABS:
        with (
            Image.open(args.out / f"python-{name}.png") as a,
            Image.open(args.out / f"rust-{name}.png") as b,
        ):
            r, g, blue = ImageChops.difference(a, b).split()
            peak = ImageChops.lighter(r, ImageChops.lighter(g, blue))
            screens[name] = {
                "python": left[name]["png"],
                "rust": right[name]["png"],
                "pixels": sum(peak.histogram()[1:]),
                "bounds": peak.getbbox(),
            }
    data = {
        "desktop": digest(args.binary),
        "size": SIZE,
        "scale": 1,
        "dpi": 96,
        "python": left,
        "rust": right,
        "screens": screens,
    }
    (args.out / "teclado.json").write_text(
        json.dumps(data, indent=2) + "\n", encoding="utf-8"
    )
    print({k: v["pixels"] for k, v in screens.items()})
    return int(any(s["pixels"] for s in screens.values()) or left != right)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--private", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    args.binary = args.binary.resolve(strict=True)
    args.out = args.out.resolve()
    if args.private:
        return run(args)
    args.out.mkdir(parents=True)
    env = os.environ.copy()
    for k in ("DISPLAY", "WAYLAND_DISPLAY", "XAUTHORITY", "DBUS_SESSION_BUS_ADDRESS"):
        env.pop(k, None)
    with tempfile.TemporaryDirectory(prefix="probraw-keys-", dir="/tmp") as tmp:
        env["TMPDIR"] = tmp
        return subprocess.call(
            [
                "xvfb-run",
                "-a",
                "-s",
                "-screen 0 1920x1152x24 -dpi 96 -nolisten tcp",
                sys.executable,
                str(Path(__file__).resolve()),
                str(args.binary),
                str(args.out),
                "--private",
                tmp,
            ],
            cwd=ROOT,
            env=env,
        )


if __name__ == "__main__":
    raise SystemExit(main())
