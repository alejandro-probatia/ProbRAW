"""Exercise the reference's real Save As dialog with isolated Qt events."""

import hashlib
import json
import os
import shutil
import sys
import time
from pathlib import Path

import numpy as np
from PySide6 import QtCore, QtGui, QtWidgets
from PySide6.QtTest import QTest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from probraw import gui, session
from probraw.i18n import install_translator, resolve_language


def pixels(data):
    if data is None:
        return [0, 0, hashlib.sha256(b"").hexdigest()]
    return [
        int(data.shape[1]),
        int(data.shape[0]),
        hashlib.sha256(data.tobytes()).hexdigest(),
    ]


def actions(window, root, app, data):
    target = Path(sys.argv[1])
    app.setCursorFlashTime(0)
    window.resize(1440, 960)
    window._activate_session(root, session.load_session(root))
    window._set_current_directory(root / "01_ORG")
    window.main_tabs.setCurrentIndex(1)
    window.right_workflow_tabs.setCurrentIndex(2)
    files = window.file_list

    def wait():
        start = time.monotonic()
        while time.monotonic() - start < 65:
            app.processEvents()
            time.sleep(0.008)
            if (
                time.monotonic() - start > 0.82
                and not window._threads
                and not window._selection_load_timer.isActive()
                and not getattr(window, "_preview_prefetch_pending_request", None)
                and not getattr(window, "_preview_prefetch_task_active", False)
            ):
                return
        raise TimeoutError("Vista pendiente")

    def snap(label, state):
        state["source"] = window._selected_file.name if window._selected_file else ""
        state["status"] = window.statusBar().currentMessage()
        state["log"] = window.preview_log.toPlainText()
        state["monitor"] = window.monitor_log.toPlainText()
        state["zoom"] = window.viewer_zoom_label.text()
        panel = window.image_result_single
        if panel._base_pixmap is not None:
            _, rect, state["scale"], *_ = panel._display_geometry()
            state["draw"] = [rect.width(), rect.height()]
        state["rgb"] = pixels(window._current_result_display_u8)
        state["srgb"] = pixels(getattr(window, "_current_result_colorimetric_u8", None))
        srgb = window._preview_srgb
        state["export"] = pixels(
            None
            if srgb is None
            else np.clip(np.round(srgb * 255.0), 0, 255).astype(np.uint8)
        )
        img = (
            window.image_result_single.grab()
            .toImage()
            .convertToFormat(QtGui.QImage.Format_RGB888)
        )
        rows = np.frombuffer(img.constBits(), dtype=np.uint8).reshape(
            (img.height(), img.bytesPerLine())
        )
        state["view"] = pixels(
            rows[:, : img.width() * 3].reshape(img.height(), img.width(), 3)
        )
        data[label] = state
        assert window.grab().save(str(target / f"python-{label}.png"))

    def action(name):
        return next(a for a in window.findChildren(QtGui.QAction) if a.text() == name)

    key = action("Guardar vista previa PNG")
    assert key.shortcut() == QtGui.QKeySequence("Ctrl+S")
    hits = []
    key.triggered.connect(lambda: hits.append(True))

    def save(cmd):
        label = cmd["label"]
        path = cmd["path"]
        dialog = {}
        messages = []
        failed = []
        start = time.monotonic()

        def answer():
            widget = app.activeModalWidget()
            if widget is None:
                return
            if time.monotonic() - start > 7:
                failed.append("timeout")
                widget.close()
            elif isinstance(widget, QtWidgets.QMessageBox):
                messages.append([widget.windowTitle(), widget.text()])
                btn = widget.button(
                    QtWidgets.QMessageBox.Yes
                    if cmd.get("confirm")
                    else QtWidgets.QMessageBox.No
                )
                if btn is None:
                    widget.accept()
                else:
                    btn.click()
            elif isinstance(widget, QtWidgets.QFileDialog) and dialog:
                if messages and not cmd.get("confirm"):
                    widget.reject()
            elif isinstance(widget, QtWidgets.QFileDialog) and not dialog:
                dialog.update(
                    title=widget.windowTitle(),
                    proposed=widget.selectedFiles()[0],
                    filter=widget.selectedNameFilter(),
                )
                if not path:
                    widget.reject()
                    return
                assert not Path(path).is_absolute() and ".." not in path
                line = widget.findChild(QtWidgets.QLineEdit, "fileNameEdit")
                if line is None:
                    failed.append("dialog")
                    widget.reject()
                    return
                line.setText((root / path).as_posix())
                QtCore.QTimer.singleShot(0, widget.accept)

        timer = QtCore.QTimer()
        timer.timeout.connect(answer)
        timer.start(4)
        before = len(hits)
        old = window.statusBar().currentMessage()
        if cmd["via"] == "menu":
            key.trigger()
        else:
            app.setActiveWindow(window)
            window.image_result_single.setFocus(QtCore.Qt.ShortcutFocusReason)
            QTest.keyClick(
                app.focusWidget() or window, QtCore.Qt.Key_S, QtCore.Qt.ControlModifier
            )
        if "switch" in cmd:
            choose(cmd["switch"])
            wait()
        app.processEvents()
        timer.stop()
        state = {
            "hits": len(hits) - before,
            "dialogs": dialog,
            "messages": messages,
            "timeout": bool(failed),
            "old": old,
        }
        for rel in {path, cmd["png"]}:
            if rel and (root / rel).is_file():
                suffix = "selected" if rel == path else "actual"
                shutil.copyfile(root / rel, target / f"python-{label}-{suffix}.bin")
        snap(label, state)
        assert not failed, (label, failed, messages)

    def choose(name):
        i = next(
            i
            for i in range(files.count())
            if Path(files.item(i).data(QtCore.Qt.UserRole)).name == name
        )
        files.setCurrentRow(i, QtCore.QItemSelectionModel.ClearAndSelect)

    wait()
    for cmd in json.loads((root / ".qa-png").read_bytes()):
        if "photo" in cmd:
            choose(cmd["photo"])
        for k, v in sorted(cmd.get("edit", {}).items()):
            getattr(
                window, "slider_" + ("brightness" if k == "brightness_ev" else k)
            ).setValue(v)
        if "button" in cmd:
            action(cmd["button"]).trigger()
        if not cmd.get("immediate"):
            wait()
        if "via" in cmd:
            save(cmd)
        else:
            snap(cmd["label"], {})


def run(out):
    home = Path.home()
    assert (home / ".probraw/.qa-private").is_file() and Path(
        os.environ["PROBRAW_HOME"]
    ) == home / ".probraw"
    assert os.environ["QT_QPA_PLATFORM"] == "offscreen"
    gui.ProbRawMainWindow._default_work_directory = lambda self: home
    gui.ProbRawMainWindow._detect_storage_roots = lambda self: [home]
    gui.ProbRawMainWindow._filesystem_model_root = lambda self, folder: str(home)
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
