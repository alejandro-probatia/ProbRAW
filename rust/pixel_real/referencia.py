"""Measure displayed pixels in the unmodified beta."""

import json
import os
import sys
from pathlib import Path

from PySide6 import QtCore, QtGui, QtWidgets
from PySide6.QtTest import QTest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from probraw import gui
from probraw.i18n import install_translator, resolve_language


def actions(window, root, app, data):
    import hashlib
    import time

    import numpy as np

    from probraw import session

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
    split = window.raw_splitter
    files = window.file_list
    buttons = window.viewer_toolbar.findChildren(QtWidgets.QToolButton)
    assert len(buttons) == 14

    def wait(delay):
        start = time.monotonic()
        while time.monotonic() - start < 65:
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
        return hashlib.sha256(np.ascontiguousarray(arr).tobytes()).hexdigest()

    def measure(panel):
        _pm, rect, scale, *_ = panel._display_geometry()
        img = panel.grab().toImage().convertToFormat(QtGui.QImage.Format_RGB888)
        raw = np.frombuffer(img.constBits(), dtype=np.uint8).reshape(
            img.height(), img.bytesPerLine()
        )
        return {
            "scale": scale,
            "physical": scale * img.devicePixelRatio(),
            "ratio": img.devicePixelRatio(),
            "port": [img.width(), img.height()],
            "draw": [rect.width(), rect.height()],
            "image": [panel._base_pixmap.width(), panel._base_pixmap.height()],
            "panel": [panel.width(), panel.height()],
            "display": pixels(raw[:, : img.width() * 3]),
        }

    wait(0.35)
    for step in json.loads((root / ".escala").read_bytes()):
        if "photo" in step:
            index = next(
                i
                for i in range(files.count())
                if Path(files.item(i).data(QtCore.Qt.UserRole)).name == step["photo"]
            )
            files.setCurrentRow(index, QtCore.QItemSelectionModel.ClearAndSelect)
        elif "button" in step:
            button = buttons[step["button"]]
            assert button.isEnabled()
            QTest.mouseClick(button, QtCore.Qt.LeftButton)
        elif "width" in step:
            width = step["width"]
            split.setSizes(
                [split.width() - 2 * split.handleWidth() - width - 370, width, 370]
            )
        elif "size" in step:
            window.resize(*step["size"])
        wait(0.85 if "photo" in step else 0.47)
        dual = window.image_original_compare.isVisible()
        panel = window.image_result_compare if dual else window.image_result_single
        # Large RAWs can finish rendering the second panel after the file
        # worker has gone idle. Wait for both images without requesting a redraw.
        visible = [panel, window.image_original_compare] if dual else [panel]
        ready = time.monotonic()
        while any(widget._base_pixmap is None for widget in visible):
            if time.monotonic() - ready > 65:
                break
            app.processEvents()
            time.sleep(0.012)
        if panel._base_pixmap is None:
            raise TimeoutError(f"Vista de resultado vacía en {step['label']}")
        state = {
            "photo": window._selected_file.name,
            "dual": dual,
            "sides": window.left_tabs.isVisible()
            and window.right_workflow_tabs.isVisible(),
            "width": split.widget(1).width(),
            "window": [window.width(), window.height()],
            "zoom": window.viewer_zoom_label.text(),
            "result": measure(panel),
            "srgb": pixels(window._current_result_colorimetric_u8),
        }
        state["result"]["rgb"] = pixels(window._current_result_display_u8)
        if dual:
            original = window.image_original_compare
            if original._base_pixmap is None:
                state["original"] = {
                    "available": False,
                    "wait_seconds": 65,
                    "linear": window._original_linear is not None,
                }
                if (root / ".qa-nef").exists():
                    details = [
                        window.statusBar().currentMessage(),
                        window.preview_log.toPlainText()[-1000:],
                    ]
                    (target / (step["label"] + ".log")).write_text(
                        "\n".join(details), encoding="utf8"
                    )
            else:
                state["original"] = measure(original)
        label = step["label"]
        data[label] = state
        if step.get("capture"):
            assert window.grab().save(str(target / f"python-{label}.png"))


def run(out):
    home = Path.home()
    assert (home / ".probraw/.qa-private").is_file() and Path(
        os.environ["PROBRAW_HOME"]
    ) == home / ".probraw"
    assert os.environ["QT_QPA_PLATFORM"] == "offscreen"
    root = Path(sys.argv[2])
    gui.ProbRawMainWindow._default_work_directory = lambda self: root
    gui.ProbRawMainWindow._detect_storage_roots = lambda self: [root]
    gui.ProbRawMainWindow._filesystem_model_root = lambda self, folder: str(root)
    app = QtWidgets.QApplication([])
    assert app.platformName() == "offscreen"
    app.setOrganizationName(gui.ORG_NAME)
    app.setApplicationName(gui.APP_NAME)
    install_translator(app, resolve_language("en"))
    if os.name == "nt":
        for name in ("segoeui", "segoeuib", "seguisb", "segoeuii", "consola"):
            QtGui.QFontDatabase.addApplicationFont(
                str(Path(os.environ["WINDIR"]) / "Fonts" / (name + ".ttf"))
            )
        app.setFont(QtGui.QFont("Segoe UI", 9))
    gui.apply_probraw_dark_theme(app)
    app.setQuitOnLastWindowClosed(False)
    window = gui.ProbRawMainWindow()
    window.setAttribute(QtCore.Qt.WA_DontShowOnScreen)
    window.resize(1440, 900)
    window.show()
    QTest.qWait(170)
    data = {}
    root = Path(sys.argv[2])
    assert (root / ".qa-monitor").is_file()
    actions(window, root, app, data)
    (out / "python.json").write_text(
        json.dumps(data, ensure_ascii=False), encoding="utf-8"
    )
    assert window.close()
    window.deleteLater()
    QtCore.QCoreApplication.sendPostedEvents(None, QtCore.QEvent.DeferredDelete)
    app.processEvents()


if __name__ == "__main__":
    QtCore.QCoreApplication.setAttribute(QtCore.Qt.AA_DontUseNativeDialogs)
    run(Path(sys.argv[1]))
