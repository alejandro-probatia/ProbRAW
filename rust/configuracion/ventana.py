"""Black-box preferences comparison. Only run inside a private Xvfb."""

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

from comparar import ROOT, diff, digest
from PIL import ImageGrab


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def xd(*args, optional=False):
    return subprocess.run(
        ["xdotool", *map(str, args)],
        text=True,
        capture_output=True,
        timeout=5,
        check=not optional,
    ).stdout.strip()


def capture(out, private, kind, binary):
    home = private / kind
    home.mkdir()
    settings = private / (kind + "-prefs")
    ini = settings / "ProbRAW/ProbRAW.ini"
    ini.parent.mkdir(parents=True)
    ini.write_bytes(
        b"[app]\nlanguage=en\n[proof]\nsigner_name=Firma previa\n[c2pa]\nalg=ps384\n[ensayo]\nconservar=yes\n"
    )
    env = {k: os.environ[k] for k in ("XAUTHORITY", "DISPLAY")}
    env.update(
        QT_QPA_PLATFORM="xcb",
        QT_SCALE_FACTOR="1",
        PROBRAW_NATIVE_ONLY="1",
        ICC_DETERMINISTIC="1",
        ICC_ENABLE_ROTATION="0",
        LANG="C.UTF-8",
        PATH=str(private / "bin"),
        HOME=str(home),
        TMPDIR=str(private),
        XDG_CACHE_HOME=str(home / ".cache"),
        XDG_CONFIG_HOME=str(home / ".config"),
        PROBRAW_HOME=str(home / ".probraw"),
        PROBRAW_SETTINGS_DIR=str(settings),
        PROBRAW_PERFORMANCE_CONFIG=str(private / (kind + ".json")),
    )
    require(
        not any(shutil.which(exe, path=env["PATH"]) for exe in ("python", "python3")),
        "Intérprete en PATH",
    )
    command = [binary]
    if kind == "python":
        env.update(PYTHONPATH=str(ROOT / "src"), PYTHONDONTWRITEBYTECODE="1")
        command = [sys.executable, "-m", "probraw.gui"]
    positions = {}

    def wait_window(title):
        wins = []
        until = time.monotonic() + 12
        while time.monotonic() < until and proc.poll() is None:
            wins = xd(
                "search", "--onlyvisible", "--pid", proc.pid, optional=True
            ).splitlines()
            for win in wins:
                if title in xd("getwindowname", win):
                    return win
            time.sleep(0.12)
        ImageGrab.grab(xdisplay=os.environ["DISPLAY"], bbox=(0, 0, 1440, 900)).save(
            out / (kind + "-error.png")
        )
        raise RuntimeError(
            f"No apareció {title} ({kind}) {[(w, xd('getwindowname', w)) for w in wins]}"
        )

    def click(x, y):
        xd("mousemove", x, y, "click", 1, "mousemove", 1918, 1148)

    def geometry(window):
        d = dict(
            line.split("=", 1)
            for line in xd("getwindowgeometry", "--shell", window).splitlines()
        )
        return [int(d[k]) for k in ("X", "Y", "WIDTH", "HEIGHT")]

    def shot(name):
        time.sleep(0.48)
        x, y, w, h = geometry(dialog)
        require((w, h) == (760, 620), f"Geometría inesperada de {kind}")
        positions[name] = [x, y, w, h]
        im = ImageGrab.grab(xdisplay=os.environ["DISPLAY"], bbox=(x, y, x + w, y + h))
        require(im.getbbox() and im.size == (w, h), "Vista vacía")
        im.save(out / f"{kind}-{name}.png")

    with (private / (kind + ".log")).open("wb") as stream:
        proc = subprocess.Popen(
            command, cwd=home, stdout=stream, stderr=stream, env=env
        )
        try:
            window = wait_window("ProbRAW")
            xd("windowmove", window, 0, 0, "windowsize", window, 1440, 900)
            time.sleep(2.2)
            require(geometry(window) == [0, 0, 1440, 900], "Tamaño de escritorio")
            xd("windowfocus", window)
            xd("mousemove", 195, 9, "click", 1)
            time.sleep(0.25)
            click(192, 98)
            dialog = wait_window("Configuracion global de ProbRAW")
            xd("windowfocus", dialog)
            x, y, *_ = geometry(dialog)
            click(x + 37, y + 60)
            shot("general")
            click(x + 114, y + 60)
            shot("signature")
            click(x + 241, y + 60)
            shot("monitor")
            click(x + 31, y + 189)
            shot("manual")
            require(
                b"manual_override_enabled=true" in ini.read_bytes(),
                "No se activó el modo manual",
            )
            click(x + 31, y + 166)
            shot("system")
            click(x + 565, y + 591)
            time.sleep(0.25)
            click(x + 710, y + 591)
            time.sleep(0.3)
            require(
                dialog
                not in xd(
                    "search", "--onlyvisible", "--pid", proc.pid, optional=True
                ).splitlines(),
                "El diálogo sigue abierto",
            )
            saved = ini.read_bytes()
            require(
                all(
                    key in saved
                    for key in [
                        b"manual_override_enabled=false",
                        b"conservar=yes",
                        b"alg=ps384",
                        b"max_side=0",
                        b"signer_name=Firma previa",
                    ]
                ),
                "Guardado incorrecto",
            )
            if kind == "rust":
                libs = Path(f"/proc/{proc.pid}/maps").read_text()
                require(
                    "libpython" not in libs and "PySide" not in libs, "Python cargado"
                )
                require(
                    Path(f"/proc/{proc.pid}/exe").resolve() == binary, "Otro ejecutable"
                )
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=6)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
    return positions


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
        if path := shutil.which(name):
            (tools / name).symlink_to(path)
    positions = {
        kind: capture(args.output, args.private, kind, args.binary)
        for kind in ("python", "rust")
    }
    require(positions["python"] == positions["rust"], str(positions))
    screens = {
        name: diff(
            args.output / ("python-" + name + ".png"),
            args.output / ("rust-" + name + ".png"),
        )
        for name in positions["python"]
    }
    require(
        screens["general"]["python"]
        != screens["signature"]["python"]
        != screens["monitor"]["python"]
        and screens["manual"]["python"] != screens["system"]["python"],
        "No se cambiaron las pestañas",
    )
    data = {
        "gui": digest(args.binary),
        "scale": 1,
        "dpi": 96,
        "positions": positions,
        "screens": screens,
    }
    (args.output / "report.json").write_text(
        json.dumps(data, indent=2) + "\n", encoding="utf-8"
    )
    print({k: v["pixels"] for k, v in screens.items()}, flush=True)
    return int(any(row["pixels"] for row in screens.values()))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("binary", type=Path)
    parser.add_argument("output", type=Path)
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
    with tempfile.TemporaryDirectory(prefix="probraw-config-", dir="/tmp") as tmp:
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
                "--private",
                tmp,
            ],
            cwd=ROOT,
            env=env,
        )


if __name__ == "__main__":
    raise SystemExit(main())
