"""Compare unmodified ProbRAW applications through X11 in a private Xvfb.

The controller owns the server, X authority file, HOME, Qt settings, and files.
Capture whole windows, including status lines. Do not mask timing or text.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time

from PIL import Image, ImageChops, ImageGrab


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT / "rust/plataformas"))
from x11 import require, xd, digest

SIZES = [(1440, 900)]


def capture(out, kind, binary, size, tools):
    base = out / "isolated"
    base.mkdir()
    home = base / "home"
    home.mkdir()
    import numpy as np
    import tifffile
    src = base / "Borde.tiff"
    target = home / "Borde.tiff"
    y, x = np.indices((480,720),dtype=np.float64)
    edge = (x - 360.) + (y - 240.)*0.12
    rgb=np.stack([0.18+0.64/(1.+np.exp(-(edge-shift)/1.4)) for shift in (-0.4,0.,0.25)],axis=-1)
    tifffile.imwrite(src, np.rint(rgb*65535).astype("uint16"), photometric="rgb",metadata=None)
    # Both processes have an independent copy of the exact same input and
    # filesystem metadata. Keep application-generated wall times untouched.
    stamp = 1_797_336_000_000_000_000
    os.utime(src, ns=(stamp, stamp))
    shutil.copy2(src, target)
    require(target.stat().st_mtime_ns == stamp, "Cambio de fecha del TIFF")
    for name in ["Cartas", "Exportaciones", "Originales"]:
        (home / name).mkdir()
    env = {k: os.environ[k] for k in ("XAUTHORITY", "DISPLAY")}
    env.update(QT_QPA_PLATFORM="xcb", QT_SCALE_FACTOR="1", PROBRAW_NATIVE_ONLY="1",
               ICC_DETERMINISTIC="1", ICC_ENABLE_ROTATION="0", LANG="C.UTF-8",
               PATH=str(tools), HOME=str(home), TMPDIR=str(base),
               XDG_CACHE_HOME=str(base / "cache"), XDG_CONFIG_HOME=str(base / "config"),
               PROBRAW_HOME=str(base / "app"), PROBRAW_SETTINGS_DIR=str(base / "settings"),
               PROBRAW_PERFORMANCE_CONFIG=str(base / "hardware.json"))
    require(not any(shutil.which(exe, path=env["PATH"]) for exe in ("python", "python3")),
            "Un intérprete está en la ruta aislada")
    if kind == "python":
        env.update(PYTHONPATH=str(ROOT / "src"), PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1")
        command = [sys.executable, "-m", "probraw.gui"]
    else:
        command = [binary]
    width, height = size
    shots = {}

    def inspect_data(step):
        # Both sessions save measurements next to a fresh synthetic TIFF.
        file = target.with_name(target.name + ".probraw.json")
        payload = json.loads(file.read_bytes())["mtf_analysis"]
        require(set(payload) == {"summary", "curves"}, "Faltan datos de la medición")
        (out / f"{kind}-{step}.json").write_bytes(encode(payload))
        shutil.copyfile(file, out / f"{kind}-{step}.sidecar")

    def shot(name, delay):
        time.sleep(delay)
        require(proc.poll() is None, f"{kind} terminó en {name}")
        image = ImageGrab.grab(xdisplay=os.environ["DISPLAY"], bbox=(0, 0, width, height))
        require(image.size == size and image.mode == "RGB", f"Captura inválida en {name}")
        require(image.getbbox() is not None, f"Vista vacía en {name}")
        path = out / f"{kind}-{name}.png"
        image.save(path)
        shots[name] = path

    def click(x, y, button=1):
        xd("mousemove", x, y, "click", button, "mousemove", 1918, 1148)

    with (out / f"{kind}.log").open("wb") as stream:
        proc = subprocess.Popen(command, cwd=home, stdout=stream, stderr=stream, env=env)
        try:
            until = time.monotonic() + 30
            window = None
            while time.monotonic() < until and proc.poll() is None:
                ids = xd("search", "--onlyvisible", "--pid", proc.pid, optional=True).splitlines()
                window = next((w for w in ids if "ProbRAW" in xd("getwindowname", w)), None)
                if window:
                    break
                time.sleep(.1)
            require(window, f"No apareció la ventana de {kind}")
            xd("windowmove", window, 0, 0, "windowsize", window, width, height)
            xd("mousemove", 1918, 1148)
            time.sleep(2.2)
            bounds = dict(line.split("=", 1) for line in xd("getwindowgeometry", "--shell", window).splitlines())
            actual = tuple(int(bounds[k]) for k in ("X", "Y", "WIDTH", "HEIGHT"))
            require(actual == (0, 0, *size), f"{kind} tiene tamaño {actual}")
            xd("windowfocus", window)
            click(123, 130)
            time.sleep(0.7)
            click(366,746)
            time.sleep(1.7)
            click(1351,160)
            shot("vacio",.55)
            click(1145,515)
            shot("sin-region",.35)
            click(1195,515)
            shot("auto-sin-region",.35)
            click(1408,515)
            shot("reinicio",.35)
            click(1090,515)
            shot("seleccionar",.3)
            xd("mousemove",626,372,"mousedown",1,"mousemove",725,471)
            shot("arrastre",.35)
            xd("mouseup",1,"mousemove",1918,1148)
            shot("medida",2.4)
            inspect_data("primera")
            for x, name in [(1130,"lsf"),(1178,"mtf"), (1241,"ca"),(1338,"metricas")]:
                click(x,186)
                shot(name,.32)
            click(1088,186)
            click(1254,515)
            shot("ampliada",.7)
            xd("key","Escape")
            time.sleep(.45)
            click(1195,515)
            shot("auto",5.2)
            inspect_data("final")
            click(1240,160)
            shot("otro-panel",.45)
            click(1351,160)
            shot("regreso",.45)
            click(1408,515)
            shot("limpio",.65)
            click(1090,515)
            xd("mousemove",430,372,"mousedown",1,"mousemove",485,430,"sleep",.15,"mouseup",1,"mousemove",1918,1148)
            shot("uniforme",1.3)
            click(1408,515)
            shot("ultimo",.5)
            if kind == "rust":
                libraries = Path(f"/proc/{proc.pid}/maps").read_text()
                require("libpython" not in libraries and "PySide" not in libraries, "Python cargado")
                require(Path(f"/proc/{proc.pid}/exe").resolve() == binary, "Se ejecutó otro fichero")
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


def encode(obj):
    return json.dumps(obj, indent=2, ensure_ascii=False, allow_nan=False).encode()


def different_fields(left, right, path=""):
    if isinstance(left, dict) and isinstance(right, dict):
        for key in sorted(left.keys() | right.keys()):
            field = f"{path}.{key}" if path else key
            if key not in left or key not in right:
                yield field
            else:
                yield from different_fields(left[key],right[key],field)
    elif encode(left) != encode(right):
        yield path


def measurements(folder):
    result = {}
    for step in ("primera","final"):
        paths = [folder / f"{side}-{step}.json" for side in ("python","rust")]
        py, rs = (json.loads(path.read_bytes()) for path in paths)
        entry = {"files": [digest(path) for path in paths],
                 "sidecar": [digest(path.with_suffix(".sidecar")) for path in paths]}
        for key in ("summary","curves"):
            entry[key] = {field: [hashlib.sha256(encode(doc[key].get(field))).hexdigest()
                                 if field in doc[key] else None for doc in (py,rs)]
                          for field in sorted(set(py[key]) | set(rs[key]))}
        for field in ("roi","display_roi","mtf50","mtf50p","measured_at"):
            entry[field] = [doc["summary"].get(field) for doc in (py,rs)]
        raw = [path.with_suffix(".sidecar").read_bytes() for path in paths]
        first, second = map(json.loads, raw)
        entry["sidecar_fields"] = list(different_fields(first, second))
        entry["source_mtime_ns"] = [s["source"]["mtime_ns"] for s in (first,second)]
        entry["session"] = [s["session"]["name"] for s in (first,second)]
        entry["outputs"] = [s.get("outputs") for s in (first,second)]
        # Additional diagnostic only. Both untouched byte hashes above count
        # in the verdict, even if substituting these timestamps explains it.
        diagnostic = raw[1]
        for field in ("created_at", "updated_at", "measured_at"):
            def value(doc):
                return doc["mtf_analysis"]["summary"][field] if field=="measured_at" else doc[field]
            key = ('"'+field+'": ').encode()
            diagnostic = diagnostic.replace(key+encode(value(second)),key+encode(value(first)),1)
        entry["timestamp_diagnostic"] = diagnostic == raw[0]
        result[step] = entry
    return result


def compare(pair, size):
    shots = {}

    for kind in ("python", "rust"):
        require(pair[kind].keys() == pair["python"].keys(), "Faltan capturas")
        for key, path in pair[kind].items():
            shots.setdefault(key, {})[kind] = digest(path)
    for key, record in shots.items():
        with Image.open(pair["python"][key]) as a, Image.open(pair["rust"][key]) as b:
            r, g, blue = ImageChops.difference(a, b).split()
            maximum = ImageChops.lighter(r, ImageChops.lighter(g, blue))
            record.update(pixels=sum(maximum.histogram()[1:]), bounds=maximum.getbbox(),
                          max_channel=maximum.getextrema()[1])
            # Extra diagnostics never replace the unmasked full-window count.
            for field, rect in {"image": (295,188,1057,658), "panel": (1066,144,1440,878),
                                "progress": (4,61,1436,111), "status": (0,878,1440,900)}.items():
                record[field+"_pixels"] = sum(maximum.crop(rect).histogram()[1:])
    return shots


def run(args):
    # Refuse the desktop even if called directly with the internal option.
    auth = Path(os.environ.get("XAUTHORITY", ""))
    require(re.fullmatch(r":[0-9]+", os.environ.get("DISPLAY", "")) and auth.is_file()
            and auth.parent.name.startswith("xvfb-run.") and auth.parent.parent == args.private
            and args.private.stat().st_uid == os.getuid() and args.private.stat().st_mode & 0o077 == 0,
            "Se necesita una instancia privada de Xvfb")
    tools = args.private / "bin"
    tools.mkdir()
    colprof = Path(shutil.which("colprof")).resolve()
    for name in ("colprof", "xicclu", "cctiff", "iccdump", "exiftool"):
        if path := shutil.which(name):
            (tools / name).symlink_to(path)
    ref = next(p for p in [colprof.parents[1] / "share/color/argyll/ref",
                           colprof.parents[1] / "share/argyllcms/ref", colprof.parents[1] / "ref"]
               if (p / "ProPhoto.icm").is_file())
    (args.private / "ref").symlink_to(ref, target_is_directory=True)
    data = {"desktop": digest(args.binary), "profile": digest(ref / "ProPhoto.icm"),
            "scale": 1, "dpi": 96, "sizes": {}}
    for size in SIZES:
        key = f"{size[0]}x{size[1]}"
        folder = args.private / key
        folder.mkdir()
        pair = {kind: capture(folder, kind, args.binary, size, tools) for kind in ("python", "rust")}
        data["measurements"] = measurements(folder)
        dest = args.output / key
        shutil.copytree(folder, dest, ignore=shutil.ignore_patterns("python", "rust", "isolated"))
        data["sizes"][key] = result = compare(pair, size)
        print(key, {k: r["pixels"] for k, r in result.items() if r["pixels"]}, flush=True)
        (args.output / "x11.json").write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    for step, entry in data["measurements"].items():
        print(step, entry["sidecar_fields"], "bytes con tiempos compartidos", entry["timestamp_diagnostic"], flush=True)
    if any(v["pixels"] for cases in data["sizes"].values() for v in cases.values()) or any(
        entry["files"][0] != entry["files"][1] or entry["sidecar"][0] != entry["sidecar"][1]
        for entry in data["measurements"].values()
    ):
        return 1
    return 0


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
    with tempfile.TemporaryDirectory(prefix="probraw-x11-", dir="/tmp") as tmp:
        env["TMPDIR"] = tmp
        return subprocess.call(["xvfb-run", "-a", "-s", "-screen 0 1920x1152x24 -dpi 96 -nolisten tcp",
                                sys.executable, str(Path(__file__).resolve()), str(args.binary),
                                str(args.output), "--private", tmp],
                               cwd=ROOT, env=env)


if __name__ == "__main__":
    raise SystemExit(main())
