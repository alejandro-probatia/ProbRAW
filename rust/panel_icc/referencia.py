"""Exercise the reference window with an isolated home."""

import os
import sys
from pathlib import Path

from PySide6 import QtCore, QtGui, QtWidgets

from probraw import gui
from probraw.i18n import install_translator, resolve_language


def run(out):
    root = Path.home()
    assert (root / ".probraw/.qa-private").is_file() and Path(
        os.environ["PROBRAW_HOME"]
    ) == root / ".probraw"
    assert os.environ["QT_QPA_PLATFORM"] == "offscreen"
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
    import json

    from PySide6.QtTest import QTest

    window.setAttribute(QtCore.Qt.WA_DontShowOnScreen)
    window.resize(1440, 900)
    window.show()
    QTest.qWait(180)
    app.setActiveWindow(window)
    window.main_tabs.setCurrentIndex(1)
    right = window.right_workflow_tabs
    right.setCurrentIndex(0)
    area = right.widget(0)
    vp = area.viewport()
    page = area.widget()
    side = window.raw_splitter

    def dims():
        return [
            window.width(),
            window.height(),
            right.width(),
            vp.width(),
            page.width(),
            page.height(),
            area.horizontalScrollBar().maximum(),
            area.verticalScrollBar().maximum(),
        ]

    def step(w, h, requested):
        window.resize(w, h)
        window._reset_layout_splitters()
        if requested:
            side.setSizes(
                [
                    260,
                    side.width() - 260 - requested - 2 * side.handleWidth(),
                    requested,
                ]
            )
        QTest.qWait(180)
        name = f"{w}-{requested}"

        def capture(tag):
            app.processEvents()
            assert area.grab().save(str(out / f"python-{name}-{tag}.png"))

        window.radio_icc_generic.click()
        area.verticalScrollBar().setValue(0)
        area.horizontalScrollBar().setValue(0)
        QTest.qWait(180)
        state = {"generic": dims()}
        capture("choice")
        window.radio_icc_generate.click()
        QTest.qWait(180)
        assert window.radio_icc_generate.isChecked()
        area.horizontalScrollBar().setValue(0)
        area.verticalScrollBar().setValue(0)
        state["profile"] = dims()

        def top(widget):
            area.verticalScrollBar().setValue(
                widget.mapTo(page, QtCore.QPoint()).y() - 36
            )
            area.horizontalScrollBar().setValue(0)

        top(window.profile_charts_dir)
        capture("reference")
        control = window.combo_profile_format
        top(control)
        capture("options")
        area.verticalScrollBar().setValue(area.verticalScrollBar().maximum())
        capture("manual")
        state["buttons"] = {}
        for b in page.findChildren(QtWidgets.QPushButton):
            if b.text() and b.isVisible():
                p = b.mapTo(page, QtCore.QPoint())
                state["buttons"][b.text()] = [
                    p.x(),
                    p.y(),
                    b.width(),
                    b.height(),
                    b.sizeHint().width(),
                ]
        state["tab"] = []
        window.profile_charts_dir.setFocus(QtCore.Qt.TabFocusReason)
        for _ in range(60):
            app.processEvents()
            field = app.focusWidget()
            if not field or not page.isAncestorOf(field):
                break
            box = QtCore.QRect(field.mapTo(vp, QtCore.QPoint()), field.size())
            state["tab"].append(
                [
                    field.metaObject().className(),
                    vp.rect().contains(box),
                    area.horizontalScrollBar().value(),
                ]
            )
            if isinstance(field, QtWidgets.QPlainTextEdit):
                break
            QTest.keyClick(field, QtCore.Qt.Key_Tab)
        state["reverse"] = []
        for _ in range(60):
            app.processEvents()
            field = app.focusWidget()
            if not field or not page.isAncestorOf(field):
                break
            box = QtCore.QRect(field.mapTo(vp, QtCore.QPoint()), field.size())
            state["reverse"].append(
                [
                    field.metaObject().className(),
                    vp.rect().contains(box),
                    area.horizontalScrollBar().value(),
                ]
            )
            if field is window.profile_charts_dir:
                break
            QTest.keyClick(field, QtCore.Qt.Key_Backtab, QtCore.Qt.ShiftModifier)
        print(name, state["profile"], flush=True)
        return name, state

    stages = [(1280, 700, 0), (1366, 768, 0), (1440, 900, 0), (1800, 1020, 0)]
    stages.extend((1800, 1020, n) for n in (280, 320, 380, 460, 600, 820, 300))
    payload = dict(step(*s) for s in stages)
    (out / "python.json").write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    window.hide()


if __name__ == "__main__":
    run(Path(sys.argv[1]))
