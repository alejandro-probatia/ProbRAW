"""Compare unmodified ProbRAW applications through X11 in a private Xvfb.

The controller owns the server, X authority file, HOME, Qt settings, and files.
Capture whole windows, including status lines. Do not mask timing or text.
"""

import argparse
import hashlib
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

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "rust/plataformas"))
from x11 import digest, require, xd

SIZES = [(1440, 900)]


def apply_clock(env, clock):
    if clock:
        env.update(
            LD_PRELOAD=str(clock),
            TZ="UTC",
            FAKETIME="2026-12-15 12:00:00",
            FAKETIME_DONT_FAKE_MONOTONIC="1",
            NO_FAKE_STAT="1",
        )


def run_mtf(args):
    # Share the previous MTF controller, including all of its pixel, file
    # and display checks. Only the two GUI subprocess environments differ.
    from unittest.mock import patch

    sys.path.insert(0, str(ROOT / "rust"))
    from interaccion import ventana as edge

    native_launch = subprocess.Popen

    def launch(cmd, *pos, **kwargs):
        if cmd in ([args.binary], [sys.executable, "-m", "probraw.gui"]):
            apply_clock(kwargs["env"], args.clock)
        return native_launch(cmd, *pos, **kwargs)

    with patch.object(edge.subprocess, "Popen", launch):
        code = edge.run(args)
    file = args.output / "x11.json"
    data = json.loads(file.read_bytes())
    data["clock"] = digest(args.clock) if args.clock else "system"
    file.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return code


def capture(out, kind, binary, size, tools, clock):
    base = out / "isolated"
    base.mkdir()
    home = base / "home"
    home.mkdir()
    import numpy as np
    import tifffile

    src = base / "Muestras.tiff"
    target = home / src.name
    y, x = np.indices((480, 720), dtype=np.float64)
    rgb = np.stack(
        [
            0.12 + 0.72 * x / 719,
            0.16 + 0.65 * y / 479,
            0.73 - 0.34 * x / 719 - 0.20 * y / 479,
        ],
        axis=-1,
    )
    tifffile.imwrite(
        src, np.rint(rgb * 65535).astype("uint16"), photometric="rgb", metadata=None
    )
    # Both processes have an independent copy of the exact same input and
    # filesystem metadata. Keep application-generated wall times untouched.
    stamp = 1_797_336_000_000_000_000
    os.utime(src, ns=(stamp, stamp))
    shutil.copy2(src, target)
    require(target.stat().st_mtime_ns == stamp, "Cambio de fecha del TIFF")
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
    apply_clock(env, clock)
    if kind == "python":
        env.update(
            PYTHONPATH=str(ROOT / "src"), PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1"
        )
        command = [sys.executable, "-m", "probraw.gui"]
    else:
        command = [binary]
    width, height = size
    shots = {}

    def record(step):
        p = target.with_name(target.name + ".probraw.json")
        require(p.is_file(), f"Falta el archivo de {kind} en {step}")
        shutil.copyfile(p, out / f"{kind}-{step}.sidecar")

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
            xd("windowfocus", window)
            click(123, 130)
            time.sleep(0.7)
            click(366, 746)
            time.sleep(1.7)
            shot("inicio", 0.4)
            click(684, 165)
            shot("activo", 0.55)
            click(19, 262)
            shot("panel", 0.6)
            click(495, 322)
            shot("primera", 0.8)
            record("primera")
            time.sleep(2.0)
            shot("reposo", 0.2)
            click(207, 227)
            shot("grupo", 0.5)
            xd("key", "Return")
            shot("nuevo", 0.65)
            record("nuevo")
            click(821, 543)
            shot("segunda", 0.95)
            record("segunda")
            shot("dos", 1.9)
            click(222, 260)
            xd("key", "End", "Return")
            shot("referencia", 0.6)
            record("referencia")
            click(267, 194)
            xd("key", "End", "Return")
            shot("fichas", 0.65)
            click(267, 194)
            xd("key", "Home", "Return")
            shot("tabla", 0.35)
            click(260, 540)
            shot("grafico", 0.45)
            xd("key", "Escape")
            time.sleep(0.25)
            xd("windowfocus", window)
            click(232, 450)
            xd("key", "ctrl+a")
            xd("type", "Zona azul")
            xd("key", "Return")
            shot("nombre", 0.55)
            record("nombre")
            click(174, 194)
            xd("key", "End", "Return")
            shot("matriz", 0.4)
            click(901, 281)
            shot("tercera", 1.0)
            record("tercera")
            shot("tres", 1.9)
            click(684, 165)
            shot("inactivo", 0.4)
            click(66, 449)
            shot("seleccion", 0.3)
            click(154, 849)
            shot("eliminar", 0.55)
            record("eliminar")
            xd("key", "ctrl+z")
            shot("deshacer", 1.5)
            record("deshacer")
            xd("key", "ctrl+y")
            shot("rehacer", 1.5)
            record("rehacer")
            click(243, 849)
            shot("limpiar", 0.6)
            record("limpiar")
            click(154, 849)
            shot("sin_seleccion", 0.3)
            click(73, 850)
            shot("sin_marcador", 0.35)
            click(267, 315)
            shot("precision", 0.4)
            xd("key", "Escape")
            time.sleep(0.2)
            xd("windowfocus", window)
            click(684, 165)
            time.sleep(0.25)
            click(173, 193)
            xd("key", "Home", "Return")
            shot("matriz_uno", 0.35)
            click(640, 386)
            shot("individual", 0.85)
            record("individual")
            shot("individual_reposo", 1.85)
            click(268, 385)
            shot("advertencia", 0.5)
            xd("key", "Escape")
            time.sleep(0.25)
            xd("windowfocus", window)
            click(70, 447)
            click(75, 848)
            shot("color", 0.5)
            xd("key", "Escape")
            time.sleep(0.25)
            xd("windowfocus", window)
            shot("cancelar", 0.3)
            click(75, 848)
            time.sleep(0.3)
            click(638, 311)
            shot("amarillo", 0.4)
            click(874, 595)
            shot("marcador", 0.5)
            xd("key", "Escape")
            time.sleep(0.2)
            xd("windowfocus", window)
            record("marcador")
            click(240, 850)
            shot("vacio", 0.55)
            record("vacio")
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


def encode(obj):
    return json.dumps(obj, indent=2, ensure_ascii=False, allow_nan=False).encode()


def different_fields(left, right, path=""):
    if isinstance(left, dict) and isinstance(right, dict):
        for key in sorted(left.keys() | right.keys()):
            field = f"{path}.{key}" if path else key
            if key not in left or key not in right:
                yield field
            else:
                yield from different_fields(left[key], right[key], field)
    elif encode(left) != encode(right):
        yield path


STEPS = {
    "primera": 1,
    "nuevo": 1,
    "segunda": 2,
    "referencia": 2,
    "nombre": 2,
    "tercera": 3,
    "eliminar": 2,
    "deshacer": 3,
    "rehacer": 2,
    "limpiar": 0,
    "individual": 1,
    "marcador": 1,
    "vacio": 0,
}


def measurements(folder, controlled, profile):
    results = {}
    sheets = {}
    for step, count in STEPS.items():
        paths = [folder / f"{kind}-{step}.sidecar" for kind in ("python", "rust")]
        raw = [p.read_bytes() for p in paths]
        first, second = [json.loads(data) for data in raw]
        entries = [data["color_samples"] for data in (first, second)]
        for i, (data, sheet) in enumerate(zip((first, second), entries)):
            samples = sheet["samples"]
            require(len(samples) == count, f"{step} no produjo {count} muestras")
            require(
                data["session"] == {"name": "probraw_session", "root_path": ""},
                f"Sesión incorrecta en {step}",
            )
            if controlled:
                require(
                    data["created_at"]
                    == data["updated_at"]
                    == "2026-12-15T12:00:00+00:00",
                    "Reloj de prueba inactivo",
                )
            for sample in samples:
                require(
                    sample["count"] == int(sample["matrix"].split("x")[0]) ** 2
                    and sample["reading_status"] == "ok",
                    f"Lectura incompleta en {step}",
                )
                require(
                    len(sample["rgb"]) == len(sample["lab"]) == 3,
                    f"Faltan canales en {step}",
                )
                expected = (
                    folder
                    / "isolated/home/probraw_session/00_configuraciones/profiles/standard/ProPhoto.icm"
                )
                require(
                    Path(sample["source_profile"]) == expected,
                    f"Perfil incorrecto en {step}",
                )
            require(
                digest(
                    folder
                    / ("python", "rust")[i]
                    / "home/probraw_session/00_configuraciones/profiles/standard/ProPhoto.icm"
                )
                == profile,
                "La copia del perfil ha cambiado",
            )
        sheets[step] = entries
        # Compare the raw file first. Replacing the two UTC values in a copy
        # only identifies the cause of a discrepancy, never an accepted pass.
        check = raw[1]
        for field in ("created_at", "updated_at"):

            def pair(data, field=field):
                return (json.dumps(field) + ": " + json.dumps(data[field])).encode()

            check = check.replace(pair(second), pair(first), 1)
        results[step] = {
            "count": count,
            "samples_sha256": [
                hashlib.sha256(encode(sheet)).hexdigest() for sheet in entries
            ],
            "samples_equal": encode(entries[0]) == encode(entries[1]),
            "file_sha256": [digest(p) for p in paths],
            "file_equal": raw[0] == raw[1],
            "fields": list(different_fields(first, second)),
            "diagnostic_same_utc": check == raw[0],
            "matrices": [s["matrix"] for s in entries[0]["samples"]],
        }
    for i in (0, 1):

        def get(k, i=i):
            return sheets[k][i]

        require(
            get("nuevo")["active_group"] == "Conjunto 2"
            and get("segunda")["group_reference"] == "Conjunto 1"
            and get("referencia")["group_reference"] == "Conjunto 2",
            "Falta el cambio de conjunto",
        )
        require(
            get("nombre")["samples"][0]["name"] == "Zona azul",
            "Falta la edición del nombre",
        )
        require(
            get("tercera") == get("deshacer") and get("eliminar") == get("rehacer"),
            "Historial incorrecto",
        )
        require(
            [s["matrix"] for s in get("tercera")["samples"]] == ["5x5", "5x5", "17x17"]
            and get("individual")["samples"][0]["matrix"] == "1x1",
            "Matriz incorrecta",
        )
        require(
            get("individual")["samples"][0]["marker_color"] != "#ffff00"
            and get("marcador")["samples"][0]["marker_color"] == "#ffff00"
            and get("marcador")["samples"][0]["marker_text_color"] == "#202020",
            "Falta el cambio de marcador",
        )
        require(
            get("limpiar") == get("vacio") and get("vacio")["groups"] == ["Conjunto 1"],
            "Persisten grupos tras limpiar",
        )
    return results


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
            record.update(
                pixels=sum(maximum.histogram()[1:]),
                bounds=maximum.getbbox(),
                max_channel=maximum.getextrema()[1],
            )
            # Extra diagnostics never replace the unmasked full-window count.
            for field, rect in {
                "image": (295, 188, 1057, 658),
                "panel": (44, 144, 282, 878),
                "progress": (4, 61, 1436, 111),
                "status": (0, 878, 1440, 900),
            }.items():
                record[field + "_pixels"] = sum(maximum.crop(rect).histogram()[1:])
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
    data["clock"] = digest(args.clock) if args.clock else "system"
    for size in SIZES:
        key = f"{size[0]}x{size[1]}"
        folder = args.private / key
        folder.mkdir()
        pair = {
            kind: capture(folder, kind, args.binary, size, tools, args.clock)
            for kind in ("python", "rust")
        }
        dest = args.output / key
        shutil.copytree(
            folder, dest, ignore=shutil.ignore_patterns("python", "rust", "isolated")
        )
        data["sizes"][key] = result = compare(pair, size)
        data["measurements"] = measurements(folder, bool(args.clock), data["profile"])
        print(
            "Archivos idénticos",
            sum(m["file_equal"] for m in data["measurements"].values()),
            "/",
            len(STEPS),
            flush=True,
        )
        print(
            key, {k: r["pixels"] for k, r in result.items() if r["pixels"]}, flush=True
        )
        (args.output / "x11.json").write_text(
            json.dumps(data, indent=2) + "\n", encoding="utf-8"
        )
    return int(
        any(v["pixels"] for cases in data["sizes"].values() for v in cases.values())
        or any(
            not (m["samples_equal"] and m["file_equal"])
            for m in data["measurements"].values()
        )
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("binary", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--clock", type=Path)
    parser.add_argument("--mtf", action="store_true")
    parser.add_argument("--private", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    args.binary = args.binary.resolve(strict=True)
    args.output = args.output.resolve()
    if args.clock:
        args.clock = args.clock.resolve(strict=True)
        require(
            digest(args.clock)
            == "8dd8d5be9678516a8260d2778b8513b10629cfa173486b3e647b42774c0a6c27",
            "Versión distinta de libfaketime",
        )
    if args.private:
        return run_mtf(args) if args.mtf else run(args)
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
                "--private",
                tmp,
                *(["--clock", str(args.clock)] if args.clock else []),
                *(["--mtf"] if args.mtf else []),
            ],
            cwd=ROOT,
            env=env,
        )


if __name__ == "__main__":
    raise SystemExit(main())
