"""Measure the beta's viewer controls and pointer targets."""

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
    assert app.platformName() == "offscreen" and window.testAttribute(
        QtCore.Qt.WA_DontShowOnScreen
    )
    QtWidgets.QApplication.setActiveWindow(window)
    app.setCursorFlashTime(0)
    target = Path(sys.argv[1])
    window.resize(1800, 1020)
    window.main_tabs.setCurrentIndex(1)
    window.right_workflow_tabs.setCurrentIndex(0)
    window.left_tabs.setCurrentIndex(0)
    QTest.qWait(180)
    frame = window.viewer_toolbar
    split = window.raw_splitter
    center = split.widget(1)
    buttons = frame.findChildren(QtWidgets.QToolButton)
    assert len(buttons) == 14

    def facts(widget):
        p = widget.mapTo(center, QtCore.QPoint())
        e = widget.visibleRegion().boundingRect()
        hits = []
        for x in (3, widget.width() // 2, widget.width() - 4):
            for y in (3, widget.height() // 2, widget.height() - 4):
                point = widget.mapTo(window, QtCore.QPoint(x, y))
                child = window.childAt(point)
                hits.append(
                    child == widget
                    or (child is not None and widget.isAncestorOf(child))
                )
        return {
            "rect": [p.x(), p.y(), widget.width(), widget.height()],
            "visible": [e.width(), e.height()],
            "min": widget.minimumWidth(),
            "hint": widget.sizeHint().width(),
            "enabled": widget.isEnabled(),
            "hits": hits,
        }

    def resize(requested):
        split.setSizes(
            [split.width() - 2 * split.handleWidth() - requested - 370, requested, 370]
        )
        QTest.qWait(180)

    states = data["states"] = {}
    for step in json.loads((root / ".barra").read_bytes()):
        label = step["label"]
        window.selected_file_label.setText(step["text"])
        window.viewer_zoom_label.setText(step["scale"])
        resize(step["width"])
        states[label] = {
            "width": center.width(),
            "requested": step["width"],
            "bar": facts(frame),
            "tools": [
                dict(
                    facts(b),
                    name=b.defaultAction().text(),
                    checked=b.isChecked(),
                    icon=b.iconSize().width(),
                )
                for b in buttons
            ],
            "file": facts(window.selected_file_label),
            "zoom": facts(window.viewer_zoom_label),
            "text": window.viewer_zoom_label.text(),
            "window": [window.width(), window.height()],
        }
        if step["capture"]:
            assert window.grab().save(str(target / f"python-{label}.png"))
    data["keyboard"] = {}
    for width in (420, 602, 688):
        resize(width)
        buttons[0].setFocus(QtCore.Qt.TabFocusReason)
        rows = data["keyboard"][str(width)] = []
        for i, button in enumerate(buttons):
            if i and app.focusWidget():
                QTest.keyClick(app.focusWidget(), QtCore.Qt.Key_Tab)
                app.processEvents()
            rows.append(
                [
                    button.hasFocus(),
                    facts(button)["visible"],
                    button.width(),
                    button.height(),
                ]
            )

    import time

    from probraw import session

    def wait():
        start = time.monotonic()
        while time.monotonic() - start < 65:
            app.processEvents()
            time.sleep(0.008)
            if (
                time.monotonic() - start > 0.45
                and not window._threads
                and not window._selection_load_timer.isActive()
                and not getattr(window, "_preview_prefetch_pending_request", None)
                and not getattr(window, "_preview_prefetch_task_active", False)
            ):
                return
        raise TimeoutError("Vista pendiente")

    window._activate_session(root, session.load_session(root))
    window._set_current_directory(root / "01_ORG")
    window.main_tabs.setCurrentIndex(1)
    files = window.file_list
    wait()
    row = next(
        i
        for i in range(files.count())
        if Path(files.item(i).data(QtCore.Qt.UserRole)).name == "Borde.tiff"
    )
    files.setCurrentRow(row, QtCore.QItemSelectionModel.ClearAndSelect)
    wait()
    clicks = data["clicks"] = []
    for w in (420, 602, 688):
        resize(w)
        for i in (0, 0, 1, 1, 5, 2, 3, 4, 5, 6, 7):
            b = buttons[i]
            p = b.mapTo(window, b.rect().center())
            hit = window.childAt(p) == b
            width = center.width()
            QTest.mouseClick(b, QtCore.Qt.LeftButton)
            wait()
            clicks.append(
                {
                    "button": i,
                    "width": width,
                    "width_after": center.width(),
                    "hit": hit,
                    "scale": window._viewer_display_scale(),
                    "text": window.viewer_zoom_label.text(),
                }
            )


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
