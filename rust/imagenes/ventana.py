"""Compare unmodified ProbRAW applications through X11 in a private Xvfb.

The controller owns the server, X authority file, HOME, Qt settings, and files.
Capture whole windows, including status lines. Do not mask timing or text.
"""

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

from PIL import Image, ImageGrab

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "rust/plataformas"))
from x11 import MENUS, SIZES, compare, digest, require, xd


def capture(out, kind, binary, size, tools, image_format="tiff"):
    base = out / "isolated"
    base.mkdir()
    home = base / "home"
    home.mkdir()
    src = ROOT / "testdata/charts/synthetic_colorchecker.tiff"
    target = home / ("Carta." + image_format)
    if image_format != "tiff":
        with Image.open(src) as reference:
            rgb = reference.convert("RGB")
        src = base / target.name
        rgb.save(src, quality=95, subsampling=0)
    shutil.copyfile(src, target)
    for name in ["Cartas", "Exportaciones", "Originales"]:
        (home / name).mkdir()
    env = {k: os.environ[k] for k in ("XAUTHORITY", "DISPLAY")}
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
    require(
        not any(shutil.which(exe, path=env["PATH"]) for exe in ("python", "python3")),
        "Un intérprete está en la ruta aislada",
    )
    if kind == "python":
        env.update(
            PYTHONPATH=str(ROOT / "src"), PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1"
        )
        command = [sys.executable, "-m", "probraw.gui"]
    else:
        command = [binary]
    width, height = size
    shots = {}

    def shot(name, delay):
        time.sleep(delay)
        require(proc.poll() is None, f"{kind} terminó en {name}")
        image = ImageGrab.grab(
            xdisplay=os.environ["DISPLAY"], bbox=(0, 0, width, height)
        )
        require(
            image.size == size and image.mode == "RGB", f"Captura inválida en {name}"
        )
        require(image.getbbox() is not None, f"Vista vacía en {name}")
        path = out / f"{kind}-{name}.png"
        image.save(path)
        shots[name] = path

    def click(x, y, button=1):
        xd("mousemove", x, y, "click", button, "mousemove", 1918, 1148)

    with (out / f"{kind}.log").open("wb") as stream:
        proc = subprocess.Popen(
            command, cwd=home, stdout=stream, stderr=stream, env=env
        )
        try:
            until = time.monotonic() + 30
            window = None
            while time.monotonic() < until and proc.poll() is None:
                ids = xd(
                    "search", "--onlyvisible", "--pid", proc.pid, optional=True
                ).splitlines()
                window = next(
                    (w for w in ids if "ProbRAW" in xd("getwindowname", w)), None
                )
                if window:
                    break
                time.sleep(0.1)
            require(window, f"No apareció la ventana de {kind}")
            xd("windowmove", window, 0, 0, "windowsize", window, width, height)
            xd("mousemove", 1918, 1148)
            time.sleep(2.2)
            bounds = dict(
                line.split("=", 1)
                for line in xd("getwindowgeometry", "--shell", window).splitlines()
            )
            actual = tuple(int(bounds[k]) for k in ("X", "Y", "WIDTH", "HEIGHT"))
            require(actual == (0, 0, *size), f"{kind} tiene tamaño {actual}")
            shot("sesion", 0.2)
            xd("windowfocus", window)
            for name, x in MENUS:
                xd("mousemove", x, 9, "click", 1)
                shot("menu-" + name, 0.24)
                xd("key", "Escape")
            for name, x in [("ajustar", 117), ("cola", 270)]:
                click(x, 131)
                shot(name, 0.65)
            click(117, 131)
            time.sleep(0.4)
            # Locate the chart in the initial filmstrip using the stable dark
            # first patch. Side panes and vertical splitter depend on screen size.
            with Image.open(src) as original:
                dark = original.convert("RGB").getpixel((20, 20))
            with Image.open(shots["ajustar"]) as image:
                patch = [
                    (x, y)
                    for y in range(int(0.63 * height), height - 22, 2)
                    for x in range(260, 550, 2)
                    if image.getpixel((x, y)) == dark
                ]
            require(patch, f"Miniatura ausente en {kind}")
            x0, y0 = patch[0]
            click(x0 + 8, y0 + 7)
            shot("carta", 2.4)
            if size == SIZES[0]:
                click(329, 165)
                shot("comparar", 1.2)
                click(329, 165)
                shot("resultado", 1.2)
                for name, x in [("color", 1240), ("nitidez", 1351)]:
                    click(x, 160)
                    shot(name, 0.5)
                click(1111, 160)
                time.sleep(0.3)
                click(568, 166)
                shot("giro", 0.85)
                click(95, 9)
                shot("historial", 0.25)
                for name, keys in [
                    ("eliminar", ("Up", "Return")),
                    ("deshacer", ("ctrl+z",)),
                    ("rehacer", ("ctrl+y",)),
                ]:
                    xd("key", *keys)
                    shot(name, 1.1)
                click(x0 + 10, y0 + 10, 3)
                shot("contextual", 0.35)
                xd("key", "Escape")
            if kind == "rust":
                libraries = Path(f"/proc/{proc.pid}/maps").read_text()
                require(
                    "libpython" not in libraries and "PySide" not in libraries,
                    "Python cargado",
                )
                require(
                    Path(f"/proc/{proc.pid}/exe").resolve() == binary,
                    "Se ejecutó otro fichero",
                )
            require(digest(src) == digest(target), "Cambio del original")
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=6)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
    base.rename(out / kind)
    return shots


def run(args):
    # Refuse the desktop even if called directly with the internal option.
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
    data = {
        "desktop": digest(args.binary),
        "profile": digest(ref / "ProPhoto.icm"),
        "scale": 1,
        "dpi": 96,
        "sizes": {},
    }
    data["format"] = args.image_format
    for size in SIZES[:1] if args.short else SIZES:
        key = f"{size[0]}x{size[1]}"
        folder = args.private / key
        folder.mkdir()
        pair = {
            kind: capture(folder, kind, args.binary, size, tools, args.image_format)
            for kind in ("python", "rust")
        }
        dest = args.output / key
        shutil.copytree(
            folder, dest, ignore=shutil.ignore_patterns("python", "rust", "isolated")
        )
        data["sizes"][key] = result = compare(pair, size)
        print(
            key, {k: r["pixels"] for k, r in result.items() if r["pixels"]}, flush=True
        )
        (args.output / "x11.json").write_text(
            json.dumps(data, indent=2) + "\n", encoding="utf-8"
        )
    if any(v["pixels"] for cases in data["sizes"].values() for v in cases.values()):
        return 1
    return 0


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("binary", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument(
        "--image-format", choices=("tiff", "JPG", "jpeg", "png"), default="tiff"
    )
    parser.add_argument("--short", action="store_true")
    parser.add_argument("--private", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    args.binary = args.binary.resolve(strict=True)
    args.output = args.output.resolve()
    if args.private:
        return run(args)
    args.output.mkdir(parents=True)
    env = os.environ.copy()
    for key in ("DISPLAY", "WAYLAND_DISPLAY", "XAUTHORITY", "DBUS_SESSION_BUS_ADDRESS"):
        env.pop(key, None)
    with tempfile.TemporaryDirectory(prefix="probraw-x11-", dir="/tmp") as tmp:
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
                str(args.output),
                "--image-format",
                args.image_format,
                "--private",
                tmp,
                *(["--short"] if args.short else []),
            ],
            cwd=ROOT,
            env=env,
        )


if __name__ == "__main__":
    raise SystemExit(main())
