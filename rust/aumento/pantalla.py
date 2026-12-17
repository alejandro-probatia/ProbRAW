"""Exercise the unmodified desktop with real X11 wheel, keyboard and drag input."""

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
from aplicar.teclado import wait_window
from plataformas.x11 import ROOT, digest, require, xd

SIZE = (1440, 900)
STEPS = (
    "carta",
    "tecla",
    "rueda",
    "arrastre",
    "espacio",
    "real",
    "menos",
    "rejilla",
    "rejilla_ab",
    "rueda_ab",
    "resultado",
)


def capture(args, side, tools):
    base = args.private / "isolated"
    base.mkdir()
    home = base / "home"
    home.mkdir()
    original = ROOT / "testdata/charts/synthetic_colorchecker.tiff"
    copy = home / "Carta.tiff"
    shutil.copyfile(original, copy)
    for folder in ("Cartas", "Exportaciones", "Originales"):
        (home / folder).mkdir()
    env = {k: os.environ[k] for k in ("DISPLAY", "XAUTHORITY")}
    env.update(
        QT_QPA_PLATFORM="xcb",
        QT_SCALE_FACTOR="1",
        PROBRAW_NATIVE_ONLY="1",
        ICC_DETERMINISTIC="1",
        ICC_ENABLE_ROTATION="0",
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

            def click(x, y, button=1):
                xd("mousemove", x, y, "click", button, "mousemove", 1918, 1148)

            def shot(name, delay=0.46):
                time.sleep(delay)
                require(proc.poll() is None, f"Cierre durante {name}")
                path = args.out / f"{side}-{name}.png"
                img = ImageGrab.grab(xdisplay=os.environ["DISPLAY"], bbox=(0, 0, *SIZE))
                require(
                    img.size == SIZE and img.mode == "RGB" and img.getbbox(),
                    "Captura X11 inválida",
                )
                img.save(path)
                outcomes[name] = {"png": digest(path)}

            def drag(x, y):
                xd(
                    "mousemove",
                    693,
                    413,
                    "mousedown",
                    1,
                    "sleep",
                    0.15,
                    "mousemove",
                    x,
                    y,
                    "sleep",
                    0.15,
                    "mouseup",
                    1,
                    "mousemove",
                    1918,
                    1148,
                )

            xd("windowfocus", window)
            click(117, 131)
            time.sleep(0.8)
            strip = ImageGrab.grab(xdisplay=os.environ["DISPLAY"], bbox=(0, 0, *SIZE))
            patch = [
                (x, y)
                for y in range(int(0.63 * SIZE[1]), SIZE[1] - 22, 2)
                for x in range(260, 550, 2)
                if strip.getpixel((x, y)) == (17, 21, 25)
            ]
            require(patch, "Falta la miniatura de la carta")
            x, y = patch[0]
            click(x + 8, y + 7)
            shot("carta", 2.4)
            xd("key", "ctrl+equal")
            shot("tecla")
            click(693, 413, 4)
            shot("rueda")
            drag(651, 377)
            shot("arrastre")
            xd("keydown", "space")
            drag(715, 431)
            xd("keyup", "space")
            shot("espacio")
            click(487, 164)
            shot("real")
            xd("key", "ctrl+minus")
            shot("menos")
            xd("key", "--repeat", 13, "--delay", 75, "ctrl+equal")
            shot("rejilla")
            click(329, 165)
            shot("rejilla_ab", 1.3)
            click(442, 413, 5)
            shot("rueda_ab")
            click(329, 165)
            shot("resultado", 1.3)
            require(digest(copy) == digest(original), "Cambió la carta original")
            require(tuple(outcomes) == STEPS, "Faltan etapas")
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
    colprof = Path(shutil.which("colprof")).resolve()
    for name in ("colprof", "xicclu", "cctiff", "iccdump", "exiftool"):
        if path := shutil.which(name):
            (tools / name).symlink_to(path)
    ref = next(
        p
        for p in [
            colprof.parents[1] / "share/color/argyll/ref",
            colprof.parents[1] / "share/argyllcms/ref",
            colprof.parents[1] / "ref",
        ]
        if (p / "ProPhoto.icm").is_file()
    )
    (args.private / "ref").symlink_to(ref, target_is_directory=True)
    left, right = [capture(args, side, tools) for side in ("python", "rust")]
    screens = {}
    for name in STEPS:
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
        "profile": digest(ref / "ProPhoto.icm"),
        "input": digest(ROOT / "testdata/charts/synthetic_colorchecker.tiff"),
        "desktop": digest(args.binary),
        "size": SIZE,
        "scale": 1,
        "dpi": 96,
        "python": left,
        "rust": right,
        "screens": screens,
    }
    (args.out / "pantalla.json").write_text(
        json.dumps(data, indent=2) + "\n", encoding="utf-8"
    )
    print({k: v["pixels"] for k, v in screens.items()})
    require(
        len({v["png"] for v in left.values()}) == len(STEPS),
        "Se repiten vistas en la referencia",
    )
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
    with tempfile.TemporaryDirectory(prefix="probraw-zoom-", dir="/tmp") as tmp:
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
