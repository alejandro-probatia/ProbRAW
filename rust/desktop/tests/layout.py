"""Compare the real PySide and native Qt windows with a disposable session.

Run separately from packaging. Requires PySide6 and the reference ICC profiles.
The offscreen platform and an isolated QSettings root are mandatory. No existing
session is opened. The comparisons concern the specified widgets and RGB planes,
not every pixel of the two different Qt versions' application chrome.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

import numpy as np
from PIL import Image

os.environ.update(QT_QPA_PLATFORM="offscreen", QT_SCALE_FACTOR="1")
from verify import EXE, ROOT, gui_env

# The SDK of the C++ executable need not be the one PySide ships.
QT_ENV = {k: os.environ.pop(k) for k in ("QT_PLUGIN_PATH", "QT_QPA_PLATFORM_PLUGIN_PATH")
          if k in os.environ}

from PySide6 import QtCore, QtGui, QtTest, QtWidgets

KEYS = (
    ("main_tabs", "global_progress", "session_name_edit", "session_root_path",
     "session_capture_edit", "recent_sessions_combo", "session_dir_exports"),
    ("left_tabs", "dir_tree", "viewer_splitter", "viewer_toolbar", "image_result_single",
     "file_list", "right_workflow_tabs"),
    ("queue_table", "monitor_tasks", "monitor_log"),
)
TABS = ["1. Sesión", "2. Ajustar / Aplicar", "3. Cola de Revelado"]


def reference(window, folder, demo, width, height):
    window.setAttribute(QtCore.Qt.WA_DontShowOnScreen)
    window.resize(width, height)
    window.show()
    QtTest.QTest.qWait(450)
    tabs = window.main_tabs
    assert tabs.currentIndex() == 0
    assert [tabs.tabText(i) for i in range(tabs.count())] == TABS
    rects = {}
    for i, keys in enumerate(KEYS):
        tabs.setCurrentIndex(i)
        QtTest.QTest.qWait(180)
        for key in keys:
            widget = getattr(window, key)
            assert widget.isVisible(), key
            p = widget.mapTo(window, QtCore.QPoint())
            rects[key] = [p.x(), p.y(), widget.width(), widget.height()]
        assert window.grab().save(str(folder / f"python{i}.png"))

    tabs.setCurrentIndex(1)
    window._set_current_directory(demo / "Originales")
    assert window.file_list.count() == 1
    window.file_list.setCurrentRow(0)
    for _ in range(300):
        QtTest.QTest.qWait(100)
        if (getattr(window, "_current_result_display_u8", None) is not None
                and getattr(window, "_current_result_colorimetric_u8", None) is not None):
            break
    QtTest.QTest.qWait(400)
    # On a cold load the reference can keep the completion message for
    # 1.8 s. Wait for the loaded, idle view. Do not edit the progress bar.
    for _ in range(100):
        if window._global_progress_owner != "preview":
            break
        QtTest.QTest.qWait(50)
    assert window._global_progress_owner != "preview", window.global_status_label.text()
    assert window.grab().save(str(folder / "python3.png"))
    display = window._current_result_display_u8
    srgb = window._current_result_colorimetric_u8
    assert display is not None and srgb is not None, window.statusBar().currentMessage()
    for i in range(1, 4):
        window.right_workflow_tabs.setCurrentIndex(i)
        QtTest.QTest.qWait(180)
        assert window.grab().save(str(folder / f"python{i+4}.png"))
        for key in {
            1: ("slider_vibrance", "slider_brightness"),
            2: ("mtf_graph_tabs", "spin_mtf_pixel_pitch_um", "slider_sharpen"),
            3: ("path_recipe", "combo_demosaic", "spin_demosaic_edge_quality"),
        }[i]:
            widget = getattr(window, key)
            assert widget.isVisible(), key
            p = widget.mapTo(window, QtCore.QPoint())
            rects[key] = [p.x(), p.y(), widget.width(), widget.height()]
    return rects, {"screen": display.copy(), "srgb": srgb.copy()}


def comparison(folder):
    """Arrange actual window grabs without changing any controls or masking text."""
    margin, bar = 18, 68
    sample = QtGui.QImage(str(folder / "python0.png"))
    width, height = sample.width(), sample.height()
    sheet = QtGui.QImage(width * 2 + margin * 3, 3 * (height + margin) + bar,
                         QtGui.QImage.Format_RGB32)
    sheet.fill(QtGui.QColor("#101215"))
    painter = QtGui.QPainter(sheet)
    painter.setPen(QtGui.QColor("#f2f4f5"))
    font = QtGui.QFont("Segoe UI")
    font.setPixelSize(26)
    font.setWeight(QtGui.QFont.DemiBold)
    painter.setFont(font)
    for col, (prefix, title) in enumerate((("python", "Python · referencia"), ("native", "Rust · Qt 6"))):
        x = margin + col * (width + margin)
        painter.drawText(x, 44, title)
        for row, i in enumerate((0, 3, 2)):
            capture = QtGui.QImage(str(folder / f"{prefix}{i}.png"))
            painter.drawImage(x, bar + row * (height + margin), capture)
    painter.end()
    assert sheet.save(str(folder / "comparacion.png"))


def compare(folder, demo, env, dimensions, rects, planes, *, collect=False):
    result = subprocess.run(
        [str(EXE.resolve()), "--check-layout-offscreen", str(demo), dimensions, str(folder)],
        cwd=folder, env=env, capture_output=True, timeout=120,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    if result.returncode:
        raise RuntimeError((result.returncode, result.stderr))
    native = json.loads((folder / "native.json").read_text(encoding="utf-8"))
    errors = {k: (rects.get(k), native.get(k)) for k in rects.keys() | native.keys()
              if rects.get(k) != native.get(k)}
    report = {"requested": dimensions, "python": rects, "native": native, "differences": errors,
              "rgb": {}, "windows": {}}
    for i in (0, 1, 2, 3, 5, 6, 7):
        with Image.open(folder / f"python{i}.png") as ref, Image.open(folder / f"native{i}.png") as actual:
            assert ref.size == actual.size, (ref.size, actual.size)
            # Record residual chrome differences. A match in geometry does not
            # imply equal fonts, controls, icons or identical widget contents.
            a, b = np.asarray(ref.convert("RGB")), np.asarray(actual.convert("RGB"))
            report["windows"][i] = {"size": ref.size, "pixels": ref.width * ref.height,
                                    "different_pixels": int(np.any(a != b, axis=2).sum())}
    for name, expected in planes.items():
        with Image.open(folder / f"{name}.png") as image:
            observed = np.asarray(image.convert("RGB"))
        assert expected.shape == observed.shape
        report["rgb"][name] = {"samples": expected.size,
                               "different": int(np.count_nonzero(expected != observed)),
                               "python_sha256": hashlib.sha256(expected.tobytes()).hexdigest(),
                               "native_sha256": hashlib.sha256(observed.tobytes()).hexdigest()}
    comparison(folder)
    (folder / "comparison.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(dimensions, report["windows"][0]["size"], len(rects), "controls", len(errors),
          "geometry differences", report["rgb"], flush=True)
    if not collect:
        assert not errors, errors
    for name, counts in report["rgb"].items():
        assert not counts["different"], (name, counts)


class WaitForWorker(QtCore.QObject):
    """The reference can queue deleteLater just before QThread.run returns."""

    timed_out = False

    def eventFilter(self, obj, event):
        if (event.type() == QtCore.QEvent.DeferredDelete
                and isinstance(obj, QtCore.QThread) and obj.isRunning()):
            if not obj.wait(30_000):
                self.timed_out = True
                return True
        return False


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--sizes", nargs="+", default=["1800x1020", "1440x900", "1366x768"])
    parser.add_argument("--collect",action="store_true",help="Keep all geometry differences for an independent audit. RGB checks still run.")
    args = parser.parse_args()
    root = ROOT / "rust/target/qa"
    root.mkdir(parents=True, exist_ok=True)
    output = Path(tempfile.mkdtemp(prefix="visual-", dir=root))
    print(output, flush=True)
    with tempfile.TemporaryDirectory(prefix="case-", dir=root) as temp:
        case = Path(temp)
        demo = case / "demo"
        for name in ("Cartas", "Exportaciones", "Originales", "Referencias", "probraw_session"):
            (demo / name).mkdir(parents=True)
        example = ROOT / "testdata/charts/synthetic_colorchecker.tiff"
        source = demo / "Originales/Carta.tiff"
        shutil.copy2(example, source)
        native_env = dict(gui_env(case), **QT_ENV)
        if sdk := os.environ.get("PROBRAW_NATIVE_QT_LIB_DIR"):
            native_env["LD_LIBRARY_PATH"] = sdk + os.pathsep + native_env.get("LD_LIBRARY_PATH", "")
        # PySide prepends its own Qt DLLs to PATH on Windows at import time.
        native_env["PATH"] = os.pathsep.join(
            path for path in native_env["PATH"].split(os.pathsep) if "pyside6" not in path.lower()
        )
        for key in ("PROBRAW_SETTINGS_DIR", "PROBRAW_HOME", "USERPROFILE", "HOME",
                    "XDG_CONFIG_HOME", "XDG_CACHE_HOME"):
            os.environ[key] = str(case)
        from probraw import gui
        from probraw.profile.generic import ensure_generic_output_profile
        # Both processes see the same files when they count the session's
        # ICCs, even when the reference lazily installs its preview profile.
        ensure_generic_output_profile(
            "prophoto_rgb", directory=demo / "probraw_session/00_configuraciones/profiles/standard"
        )
        gui.ProbRawMainWindow._default_work_directory = lambda self: demo
        gui.ProbRawMainWindow._detect_storage_roots = lambda self: [demo]
        gui.ProbRawMainWindow._filesystem_model_root = lambda self, folder: str(demo)
        app = QtWidgets.QApplication([])
        assert app.platformName() == "offscreen"
        app.setOrganizationName(gui.ORG_NAME)
        app.setApplicationName(gui.APP_NAME)
        if os.name == "nt":
            for name in ("segoeui", "segoeuib", "seguisb", "segoeuii", "consola"):
                QtGui.QFontDatabase.addApplicationFont(str(Path(os.environ["WINDIR"]) / "Fonts" / (name + ".ttf")))
            app.setFont(QtGui.QFont("Segoe UI", 9))
        gui.apply_probraw_dark_theme(app)
        app.setQuitOnLastWindowClosed(False)
        workers = WaitForWorker(app)
        app.installEventFilter(workers)
        for size in args.sizes:
            width, height = map(int, size.split("x"))
            folder = output / f"{width}x{height}"
            folder.mkdir()
            os.environ["PROBRAW_SETTINGS_DIR"] = str(case / size)
            window = gui.ProbRawMainWindow()
            try:
                rects, planes = reference(window, folder, demo, width, height)
            finally:
                window._shutdown_background_threads(timeout_ms=30_000)
                window.close()
                window.deleteLater()
                QtCore.QCoreApplication.sendPostedEvents(None, QtCore.QEvent.DeferredDelete)
                app.processEvents()
                assert not workers.timed_out, "El hilo de la referencia no terminó"
            if args.collect:
                compare(folder, demo, native_env, size, rects, planes, collect=True)
            else:
                compare(folder, demo, native_env, size, rects, planes)
            assert source.read_bytes() == example.read_bytes()
        print("Geometry recorded for review" if args.collect else "Layout and display checks passed", output, flush=True)


if __name__ == "__main__":
    main()

