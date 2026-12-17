"""Observe input, first presentation and the settled frame of the beta under Qt."""

import hashlib
import json
import sys
import time
from pathlib import Path

import numpy as np
from PySide6 import QtCore, QtGui, QtWidgets
from PySide6.QtTest import QTest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from escala import referencia as reference

from probraw import session


def actions(window, root, app, data):
    assert app.platformName() == "offscreen" and window.testAttribute(
        QtCore.Qt.WA_DontShowOnScreen
    )
    target = Path(sys.argv[1])
    app.setCursorFlashTime(0)
    window.resize(1800, 1020)
    window._activate_session(root, session.load_session(root))
    window._set_current_directory(root / "01_ORG")
    window.main_tabs.setCurrentIndex(1)
    window.right_workflow_tabs.setCurrentIndex(0)
    window.left_tabs.setCurrentIndex(0)
    window.check_image_clip_overlay.setChecked(False)
    files = window.file_list
    panel = window.image_result_single
    buttons = window.viewer_toolbar.findChildren(QtWidgets.QToolButton)
    assert len(buttons) == 14

    def selected():
        item = files.currentItem()
        if item and item.isSelected():
            return Path(item.data(QtCore.Qt.UserRole)).name
        return ""

    def choose(photo):
        item = next(
            files.item(i)
            for i in range(files.count())
            if Path(files.item(i).data(QtCore.Qt.UserRole)).name == photo
        )
        pos = files.visualItemRect(item).center()
        port = files.viewport()
        assert port.rect().contains(pos) and files.itemAt(pos) is item
        enabled = port.isEnabled()
        if enabled:
            QTest.mouseClick(port, QtCore.Qt.LeftButton, pos=pos)
        return enabled

    def wait(delay):
        start = time.monotonic()
        while time.monotonic() - start < 90:
            app.processEvents()
            time.sleep(0.008)
            if (
                time.monotonic() - start > delay
                and not window._threads
                and not window._selection_load_timer.isActive()
                and not getattr(window, "_preview_prefetch_pending_request", None)
                and not getattr(window, "_preview_prefetch_task_active", False)
            ):
                return
        raise TimeoutError("Vista pendiente")

    def pixels(arr):
        return hashlib.sha256(np.ascontiguousarray(arr)).hexdigest()

    def key():
        return panel._base_pixmap.cacheKey() if panel._base_pixmap is not None else None

    applied = {}
    original = window._apply_raw_embedded_preview_u8

    def embedded(**kwargs):
        before = key()
        original(**kwargs)
        if key() != before:
            applied[key()] = kwargs["selected"].name

    window._apply_raw_embedded_preview_u8 = embedded
    wait(0.45)
    for step in json.loads((root / ".escala").read_bytes()):
        label = step["label"]
        prior = key()
        result = {}
        (target / (label + "-start")).touch(exist_ok=False)
        begin = time.monotonic_ns()

        def clock(begin=begin):
            return (time.monotonic_ns() - begin) // 1_000_000

        if "photo" in step:
            assert choose(step["photo"]) and selected() == step["photo"]
        else:
            QTest.mouseClick(buttons[step["button"]], QtCore.Qt.LeftButton)
        last = gap = blocked = 0
        disabled = None
        while True:
            app.processEvents()
            ms = clock()
            gap = max(gap, ms - last)
            last = ms
            if not files.isEnabled():
                if disabled is None:
                    disabled = ms
            elif disabled is not None:
                blocked += ms - disabled
                disabled = None
            if "next" in step and "attempt" not in result and ms >= step["delay"]:
                result.update(
                    attempt=ms,
                    loading=window._preview_load_task_active,
                    enabled=choose(step["next"]),
                    selected=selected(),
                )
                if "last" in step:
                    result.update(third_enabled=choose(step["last"]), third=selected())
            changed = key() is not None and key() != prior
            if changed and "first" not in result:
                assert not panel.grab().isNull()
                result.update(first=clock(), first_file=window._selected_file.name)
                if key() in applied and window._current_result_display_u8 is not None:
                    result["first_file"] = applied[key()]
                    preview = window._current_result_display_u8
                    result.update(provisional=pixels(preview), preview_image=list(preview.shape[1::-1]))
            if (
                ("next" not in step or "attempt" in result)
                and not window._selection_load_timer.isActive()
                and not window._preview_load_task_active
                and changed
                and window._current_result_display_u8 is not None
            ):
                result["ready"] = clock()
                break
            if ms > 90000:
                raise TimeoutError(f"Sin vista para {label}")
            time.sleep(0.008)
        result.update(gap=gap, disabled=blocked)
        (target / (label + "-end")).touch(exist_ok=False)
        wait(0.55)
        result.update(
            photo=window._selected_file.name,
            strip=selected(),
            srgb=pixels(window._current_result_colorimetric_u8),
            rgb=pixels(window._current_result_display_u8),
            image=[panel._base_pixmap.width(), panel._base_pixmap.height()],
            scale=panel._display_geometry()[2],
            enabled_end=window.centralWidget().isEnabled() and files.isEnabled(),
        )
        camera = root / "01_ORG" / "A.NEF"
        if camera.is_file():
            size = files.iconSize().width()
            icon = window._image_thumb_cache.get(window._thumbnail_cache_key(camera, size))
            if icon and not icon.isNull():
                tile = icon.pixmap(size, size).toImage().convertToFormat(QtGui.QImage.Format_RGB888)
                rows = np.frombuffer(tile.constBits(), dtype=np.uint8).reshape(tile.height(), tile.bytesPerLine())
                result.update(tile=pixels(rows[:, : 3 * tile.width()]), tile_image=[tile.width(), tile.height()])
        data[label] = result


if __name__ == "__main__":
    QtCore.QCoreApplication.setAttribute(QtCore.Qt.AA_DontUseNativeDialogs)
    reference.actions = actions
    reference.run(Path(sys.argv[1]))
