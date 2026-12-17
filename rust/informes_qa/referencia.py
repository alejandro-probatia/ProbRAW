"""Ejecuta la acción original de menú y el selector real de Qt sin ventanas visibles."""

import json
import sys
from pathlib import Path

from PySide6 import QtCore, QtGui, QtWidgets
from PySide6.QtTest import QTest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from panel_mtf import referencia as beta


def actions(window, root, app, data):
    assert app.platformName() == "offscreen" and window.testAttribute(
        QtCore.Qt.WA_DontShowOnScreen
    )
    QtWidgets.QApplication.setActiveWindow(window)
    window.main_tabs.setCurrentIndex(1)
    window.right_workflow_tabs.setCurrentIndex(0)
    QTest.qWait(220)
    requests = json.loads((root / "casos.json").read_bytes())
    action = next(
        a
        for a in window.findChildren(QtGui.QAction)
        if a.text() == "Comparar reportes QA..."
    )

    def view(name):
        viewport = window.right_workflow_tabs.currentWidget()
        if not isinstance(viewport, QtWidgets.QScrollArea):
            viewport = viewport.findChild(QtWidgets.QScrollArea)
        if viewport:
            bar = viewport.verticalScrollBar()
            bar.setValue(bar.maximum())
        QTest.qWait(180)
        assert window.grab().save(str(Path(sys.argv[1]) / f"python-{name}.png"))

    for name, request in requests.items():
        info = {}
        loops = 0

        def handle(request=request, info=info):
            nonlocal loops
            loops += 1
            dialog = app.activeModalWidget()
            if not dialog:
                return
            if loops > 40:
                info["timeout"] = True
                dialog.reject()
                return
            if isinstance(dialog, QtWidgets.QFileDialog):
                info.update(
                    title=dialog.windowTitle(),
                    folder=dialog.directory().absolutePath(),
                    filters=dialog.nameFilters(),
                )
                if not request:
                    dialog.reject()
                    return
                dialog.setDirectory(str(root / "Comparación"))
                entry = dialog.findChild(QtWidgets.QLineEdit, "fileNameEdit")
                entry.setText(" ".join('"' + k + '"' for k in request))
                dialog.accept()
            elif isinstance(dialog, QtWidgets.QMessageBox):
                info["warning"] = [dialog.windowTitle(), dialog.text()]
                dialog.accept()
            else:
                info["modal"] = dialog.windowTitle()
                dialog.reject()

        timer = QtCore.QTimer()
        timer.timeout.connect(handle)
        timer.start(100)
        action.trigger()
        timer.stop()
        assert "timeout" not in info and "title" in info, info
        info.update(
            status=window.statusBar().currentMessage(),
            output=window.profile_output.toPlainText(),
            summary=window.profile_summary_label.text(),
            enabled=window.profile_output.isEnabled(),
            read_only=window.profile_output.isReadOnly(),
            current=str(window._current_dir),
            tabs=[
                window.main_tabs.currentIndex(),
                window.right_workflow_tabs.currentIndex(),
            ],
        )
        if name in ("tres", "sin_media", "repetir"):
            QTest.qWait(180)
            info["reached"] = (
                not window.profile_summary_label.visibleRegion().isEmpty()
                and not window.profile_output.visibleRegion().isEmpty()
            )
            if name == "tres":
                assert window.grab().save(str(Path(sys.argv[1]) / "python-inicio.png"))
            view(name)
            assert window.profile_summary_label.grab().save(
                str(Path(sys.argv[1]) / f"resumen-{name}.png")
            )
            QtWidgets.QApplication.setActiveWindow(window)
            field = window.profile_output
            field.setFocus(QtCore.Qt.TabFocusReason)
            QTest.keyClick(field, QtCore.Qt.Key_A, QtCore.Qt.ControlModifier)
            cursor = field.textCursor()
            info["focus"] = field.hasFocus()
            info["selection"] = cursor.hasSelection()
            info["selected"] = (
                field.hasFocus()
                and cursor.hasSelection()
                and cursor.selection().toPlainText() == field.toPlainText()
            )
            field.moveCursor(QtGui.QTextCursor.Start)
        data[name] = info


if __name__ == "__main__":
    QtCore.QCoreApplication.setAttribute(QtCore.Qt.AA_DontUseNativeDialogs)
    beta.actions = actions
    beta.run(Path(sys.argv[1]))
