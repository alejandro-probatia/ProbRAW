"""Measure the beta's visible sample controls and actual window height."""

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
    assert (root / ".altura").is_file()
    assert app.platformName() == "offscreen" and window.testAttribute(
        QtCore.Qt.WA_DontShowOnScreen
    )
    QtWidgets.QApplication.setActiveWindow(window)
    app.setCursorFlashTime(0)
    target = Path(sys.argv[1])
    for width, height in ((1366, 768), (1280, 700), (1440, 900)):
        window.resize(width, height)
        QTest.qWait(180)
        row = data[str(height)] = {}
        row["window"] = [
            window.width(),
            window.height(),
            window.minimumSizeHint().width(),
            window.minimumSizeHint().height(),
        ]
        window.main_tabs.setCurrentIndex(1)
        window.right_workflow_tabs.setCurrentIndex(3)
        window.left_tabs.setCurrentIndex(1)
        window.analysis_tabs.setCurrentIndex(3)
        QTest.qWait(200)
        tab = window.analysis_tabs.widget(3)
        last = next(
            b
            for b in tab.findChildren(QtWidgets.QPushButton)
            if b.text() == "Limpiar tomas"
        )

        def reach(name, button, row=row):
            button.setFocus(QtCore.Qt.TabFocusReason)
            QTest.qWait(180)
            hit = window.childAt(button.mapTo(window, button.rect().center()))
            rect = button.visibleRegion().boundingRect()
            row[name] = [
                button.hasFocus(),
                hit == button,
                rect.width(),
                rect.height(),
                button.width(),
                button.height(),
            ]

        reach("picker", window.btn_color_picker)
        assert window.grab().save(str(target / f"python-{height}-samples.png"))
        reach("clearSamples", last)
        row["buttonHint"] = last.sizeHint().width()
        row["panelWidth"] = tab.width()
        assert window.grab().save(str(target / f"python-{height}-samplesEnd.png"))
        window.left_tabs.setCurrentIndex(0)
        window.analysis_tabs.setCurrentIndex(0)
        window.main_tabs.setCurrentIndex(2)
        QTest.qWait(160)
        row["final"] = [window.width(), window.height()]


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
