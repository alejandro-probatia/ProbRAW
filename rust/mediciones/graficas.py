"""Compare both unmasked Qt plot widgets, at the same sizes and pointer position."""
from pathlib import Path
import os
import sys
import argparse
import subprocess
import json
from hashlib import sha256
from types import SimpleNamespace
import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
os.environ.update(QT_QPA_PLATFORM="offscreen", QT_SCALE_FACTOR="1")
ORIGINAL_PATH = os.environ.get("PATH", "")
PLUGINS = {key: os.environ.pop(key) for key in ("QT_PLUGIN_PATH", "QT_QPA_PLATFORM_PLUGIN_PATH") if key in os.environ}
sys.path.insert(0, str(HERE.parents[1] / "src"))
from PySide6 import QtCore, QtGui, QtWidgets
from probraw.ui.widgets import MTFPlotWidget


def build(dest):
    build_env = os.environ.copy()
    if build_env.get("PROBRAW_QT_SDK_LIBS"):
        build_env["LD_LIBRARY_PATH"] = build_env["PROBRAW_QT_SDK_LIBS"]
    def qt(query):
        return subprocess.check_output([os.environ.get("QMAKE", "qmake"), "-query", query], env=build_env, text=True).strip()
    exe = dest / ("plot.exe" if os.name == "nt" else "plot")
    libs, include = qt("QT_INSTALL_LIBS"), qt("QT_INSTALL_HEADERS")
    cmd = [os.environ.get("CXX", "g++"), "-std=c++17", "-O1", "-fPIC", "-I" + include]
    cmd += ["-I" + str(Path(include) / name) for name in ("QtWidgets", "QtCore", "QtGui")]
    cmd += [str(HERE / "grafica.cpp"), "-L" + libs, "-lQt6Widgets", "-lQt6Gui", "-lQt6Core", "-o", str(exe)]
    subprocess.run(cmd, check=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return exe


def compare(args, case, exe, app):
    dest = args.output.resolve() / case
    dest.mkdir()
    data = args.inputs / case
    native = data / "native.all"
    original = data / "original.all"
    ref = SimpleNamespace(**json.loads(original.read_bytes()))
    env = dict(os.environ, **PLUGINS)
    env["PATH"] = ORIGINAL_PATH
    if os.name == "nt":
        env["PATH"] = str(Path(os.environ["PROBRAW_NATIVE_GUI"]).parent) + os.pathsep + ORIGINAL_PATH
    if args.qt:
        env["LD_LIBRARY_PATH"] = str(args.qt.resolve() / "lib")
        env["QT_PLUGIN_PATH"] = str(args.qt.resolve() / "plugins")
    subprocess.run([exe, native, dest], timeout=30, check=True, env=env, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    results = []
    for w, h in ((497, 260), (944, 560)):
        for name in ("esf", "lsf", "mtf", "ca"):
            plot = MTFPlotWidget(name)
            plot.resize(w, h)
            for tag in ("empty", "data", "hover", "clear"):
                if tag == "data":
                    plot.set_result(ref)
                if tag == "hover":
                    pos = QtCore.QPointF(w * .76, h * .51)
                    ev = QtGui.QMouseEvent(QtCore.QEvent.MouseMove, pos, pos, QtCore.Qt.NoButton, QtCore.Qt.NoButton, QtCore.Qt.NoModifier)
                    app.sendEvent(plot, ev)
                if tag == "clear":
                    plot.clear()
                pair = f"{name[:2].upper()}{w}-{tag}"
                a, b = [dest / (pair + "-" + s + ".png") for s in ["python", "rust"]]
                assert plot.grab().save(str(a))
                pixels = [np.asarray(Image.open(p).convert("RGBA")) for p in (a, b)]
                assert all(x.shape == (h, w, 4) for x in pixels)
                y, x = np.where(np.any(pixels[0] != pixels[1], axis=2))
                entry = dict(pair=pair, dimensions=[w,h], differences=len(x),
                             rgba=[sha256(z.tobytes()).hexdigest() for z in pixels])
                if len(x):
                    entry["box"] = [int(x.min()), int(y.min()), int(x.max()), int(y.max())]
                    print(case, pair, len(x), entry["box"])
                results.append(entry)
    count = sum(r["differences"] == 0 for r in results)
    result = dict(platform=sys.platform, qt=QtCore.qVersion(), case=case, matches=count, pairs=results)
    return result


def run(args):
    dest = args.output.resolve()
    dest.mkdir(parents=True, exist_ok=False)
    exe = build(dest)
    app = QtWidgets.QApplication([])
    assert app.platformName() == "offscreen"
    names = [args.case] if args.case != "all" else sorted(p.parent.name for p in args.inputs.glob("*/original.all"))
    assert names
    cases = [compare(args, name, exe, app) for name in names]
    count = sum(item["matches"] for item in cases)
    results = [p for c in cases for p in c["pairs"]]
    result = dict(platform=sys.platform, qt=QtCore.qVersion(), matches=count, total=len(results), cases=cases, probe=sha256(exe.read_bytes()).hexdigest())
    (dest / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"{count}/{len(results)} vistas iguales")
    return int(count != len(results))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--case", default="rgb")
    parser.add_argument("--qt", type=Path)
    sys.exit(run(parser.parse_args()))
