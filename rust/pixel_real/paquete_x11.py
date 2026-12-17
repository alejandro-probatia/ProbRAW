"""Mide en X11 la lupa del paquete con un patrón cuya anchura y altura son conocidas."""

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
import tifffile
from PIL import ImageGrab

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "rust"))
from distribucion_ui.menu_x11 import sha, xd


def run(binary, out, work, percent):
    apphome = work / "home"
    apphome.mkdir()
    source = apphome / "Patron.tiff"
    y, x = np.indices((144, 256))
    pattern = np.where(((x * 29 + y * 13 + x * y) % 31) < 13, 82, 227).astype(np.uint8)
    pattern[[0, -1], :] = 227
    pattern[:, [0, -1]] = 227
    tifffile.imwrite(
        source,
        np.repeat(pattern[:, :, None], 3, axis=2),
        photometric="rgb",
        metadata=None,
    )
    ref = sha(source)
    scale = percent / 100.0
    env = {
        k: os.environ[k]
        for k in (
            "XAUTHORITY",
            "DISPLAY",
            "LANG",
            "QT_QPA_PLATFORM",
            "XDG_RUNTIME_DIR",
            "TMPDIR",
        )
    }
    env.update(
        QT_SCALE_FACTOR=str(scale),
        PROBRAW_NATIVE_ONLY="1",
        ICC_DETERMINISTIC="1",
        ICC_ENABLE_ROTATION="0",
        PATH=str(binary.parent / "tools"),
        HOME=str(apphome),
        XDG_CACHE_HOME=str(work / "cache"),
        XDG_CONFIG_HOME=str(work / "config"),
        PROBRAW_HOME=str(work / "app"),
        PROBRAW_SETTINGS_DIR=str(work / "settings"),
        PROBRAW_PERFORMANCE_CONFIG=str(work / "hardware.json"),
    )
    record = {"binary": sha(binary), "original": ref, "scale": scale}
    with (out / "x11.log").open("xb") as log:
        proc = subprocess.Popen(
            [binary, source], cwd=apphome, stdout=log, stderr=log, env=env
        )
        try:
            deadline = time.monotonic() + 25
            win = None
            while time.monotonic() < deadline and proc.poll() is None:
                ids = xd(
                    "search", "--onlyvisible", "--pid", proc.pid, allow=True
                ).splitlines()
                win = next(
                    (w for w in ids if "ProbRAW" in xd("getwindowname", w)), None
                )
                if win:
                    break
                time.sleep(0.1)
            assert win and Path(f"/proc/{proc.pid}/exe").resolve() == binary
            width, height = round(1440 * scale), round(900 * scale)
            xd(
                "windowmove",
                win,
                0,
                0,
                "windowsize",
                win,
                width,
                height,
                "windowfocus",
                win,
            )

            def click(x, y):
                xd(
                    "mousemove",
                    round(x * scale),
                    round(y * scale),
                    "click",
                    1,
                    "mousemove",
                    3080,
                    1930,
                )
                time.sleep(0.55)

            def snap(label):
                screen = ImageGrab.grab(
                    xdisplay=os.environ["DISPLAY"], bbox=(0, 0, width, height)
                )
                screen.save(out / (label + ".png"))
                roi = np.asarray(
                    screen.crop(tuple(round(i * scale) for i in [358, 224, 984, 588]))
                )
                rows, cols = np.nonzero(roi[:, :, 0] > 185)
                if rows.size == 0:
                    return {"shape": []}
                pixels = roi[rows.min() : rows.max() + 1, cols.min() : cols.max() + 1]
                shape = list(pixels.shape[:2])
                same = shape == list(pattern.shape)
                return {
                    "shape": shape,
                    "origin": [
                        int(cols.min()) + round(358 * scale),
                        int(rows.min()) + round(224 * scale),
                    ],
                    "mismatches": int(
                        np.count_nonzero((pixels[:, :, 0] > 150) != (pattern > 150))
                    )
                    if same
                    else None,
                    "rgb": hashlib.sha256(pixels.tobytes()).hexdigest(),
                    "png": sha(out / (label + ".png")),
                }

            time.sleep(1.5)
            click(122, 130)
            record["fit"] = snap("encaje")
            click(482, 165)
            record["actual"] = snap("real")
            if record["actual"].get("mismatches") == 0:
                # Test real device coordinates. The synthetic Qt events used
                # by ensayo.inc hit cell centres, while X11 sends cell edges.
                click(681, 164)
                time.sleep(0.9)
                record["lab"] = snap("armado")
                assert record["lab"]["rgb"] == record["actual"]["rgb"]
                side = source.with_name(source.name + ".probraw.json")
                probes = []
                left, top = record["lab"]["origin"]
                for i, (u, v) in enumerate([(51, 41), (98, 88), (143, 53), (219, 112)]):
                    x, y = left + u, top + v
                    xd("mousemove", x, y, "click", 1, "mousemove", 3080, 1930)
                    pending = time.monotonic() + 8
                    while time.monotonic() < pending:
                        time.sleep(0.2)
                        if side.is_file():
                            doc = json.loads(side.read_bytes())
                            samples = doc.get("color_samples", {}).get("samples", [])
                            if (
                                len(samples) == i + 1
                                and samples[-1].get("reading_status") == "ok"
                            ):
                                break
                    else:
                        raise RuntimeError("La muestra no llegó al archivo de sesión")
                    assert doc["source"]["sha256"] == ref
                    row = samples[-1]
                    probes.append(
                        {
                            "device": [x, y],
                            "expected": [u, v],
                            "saved": [row["x"], row["y"]],
                            "rgb": row["rgb"],
                            "lab": row["lab"],
                            "count": row["count"],
                            "matrix": row["matrix"],
                        }
                    )
                record["samples"] = probes
                assert [[r["x"], r["y"]] for r in samples] == [
                    q["saved"] for q in probes
                ]
                maps = Path(f"/proc/{proc.pid}/maps").read_text()
                assert "libpython" not in maps and "PySide" not in maps
            assert sha(source) == ref
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=6)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
    (out / "medida.json").write_text(
        json.dumps(record, indent=2) + "\n", encoding="utf8", newline="\n"
    )
    print(percent, record["fit"]["shape"], record["actual"], flush=True)
    return (
        0
        if record["actual"].get("mismatches") == 0
        and len(record["samples"]) == 4
        and all(p["expected"] == p["saved"] for p in record["samples"])
        else 1
    )


def main():
    if not __debug__ or len(sys.argv) not in (4, 5):
        raise SystemExit("EJECUTABLE SALIDA PORCENTAJE")
    binary = Path(sys.argv[1]).resolve(strict=True)
    out = Path(sys.argv[2]).resolve()
    percent = int(sys.argv[3])
    assert percent in (100, 125, 150, 175, 200)
    if len(sys.argv) == 4:
        out.mkdir(parents=True)
        with tempfile.TemporaryDirectory(prefix="qa-zoom-", dir="/dev/shm") as work:
            env = {
                "TMPDIR": work,
                "HOME": work,
                "XDG_RUNTIME_DIR": work,
                "QT_QPA_PLATFORM": "xcb",
                "PYTHONDONTWRITEBYTECODE": "1",
                "LANG": "C.UTF-8",
                "PATH": os.environ["PATH"],
            }
            return subprocess.call(
                [
                    "xvfb-run",
                    "-a",
                    "-s",
                    "-screen 0 3120x1960x24 -dpi 96 -nolisten tcp",
                    sys.executable,
                    Path(__file__).resolve(),
                    binary,
                    out,
                    str(percent),
                    work,
                ],
                cwd=work,
                env=env,
            )
    base = Path(sys.argv[4])
    assert base == Path.cwd() == Path(os.environ["XDG_RUNTIME_DIR"])
    auth = Path(os.environ["XAUTHORITY"]).resolve(strict=True)
    assert auth.parent.parent == base and auth.parent.name.startswith("xvfb-run.")
    assert not os.getenv("WAYLAND_DISPLAY") and os.environ["QT_QPA_PLATFORM"] == "xcb"
    return run(binary, out, base, percent)


if __name__ == "__main__":
    raise SystemExit(main())
