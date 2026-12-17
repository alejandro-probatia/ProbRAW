"""Measure the real Python beta before and after re-opening the same directory."""

import hashlib
import sys
import time
from pathlib import Path

import numpy as np
from PySide6 import QtCore, QtGui
from PySide6.QtTest import QTest

RUST = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RUST / "desktop/tests"), str(RUST)]
from layout import WaitForWorker
from panel_mtf import referencia as beta


def digest(pix):
    image = pix.toImage().convertToFormat(QtGui.QImage.Format_RGB888)
    w, h = image.width(), image.height()
    assert w * h
    data = np.frombuffer(image.bits(), dtype=np.uint8).reshape(h, -1)[:, : w * 3]
    return [
        w,
        h,
        hashlib.sha256(data.tobytes()).hexdigest(),
        image.pixelColor(w // 2, h // 2).name(),
    ]


def icon(i):
    return digest(i.pixmap(i.availableSizes()[-1]))


def actions(window, root, app, report):
    assert (root / ".qa-miniaturas").exists()
    workers = WaitForWorker(app)
    app.installEventFilter(workers)
    window.main_tabs.setCurrentIndex(1)
    window.left_tabs.setCurrentIndex(0)
    files = window.file_list
    slider = window.thumbnail_size_slider
    slider.setValue(72 if (root / ".small").exists() else 132)
    window._set_current_directory(root / "Serie")
    assert files.count() == (8 if (root / ".formats").exists() else 5)

    def inspect(key):
        QTest.qWait(450)
        limit = time.monotonic() + 135
        while window._threads or window._thumbnail_timer.isActive():
            assert time.monotonic() < limit
            app.processEvents()
            time.sleep(0.03)
        QTest.qWait(170)
        frames = {}
        for n in range(files.count()):
            item = files.item(n)
            file = Path(item.data(QtCore.Qt.UserRole))
            pixel_key = window._thumbnail_cache_key(file, slider.value())
            original = window._image_thumb_cache[pixel_key]
            frames[file.name] = {"source": icon(original), "icon": icon(item.icon())}
        report[key] = {
            "size": slider.value(),
            "frames": frames,
            "strip": digest(files.viewport().grab()),
        }

    inspect("first")
    for size in (72, 220, 161, 132):
        slider.setValue(size)
        inspect(str(size))
    window._set_current_directory(root / "Vacia")
    QTest.qWait(180)
    window._set_current_directory(root / "Serie")
    inspect("return")
    manual = window.check_manual_profile_override
    line = window.path_display_profile
    for label in ("prophoto", "srgb", "auto"):
        if label == "auto":
            manual.setChecked(False)
        else:
            profile = root / (label + ".icc")
            line.setText(str(profile))
            if manual.isChecked():
                line.editingFinished.emit()
            else:
                manual.setChecked(True)
            assert window._active_display_profile_path() == profile
        inspect(label)
        if label == "prophoto":
            slider.setValue(220)
            inspect("prophoto220")
            slider.setValue(132)
    assert not workers.timed_out and not window._threads


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Sin -O")
    beta.actions = actions
    beta.run(Path(sys.argv[1]))
