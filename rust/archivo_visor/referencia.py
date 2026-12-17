"""Apply the same thumbnail actions in the original editor, off screen."""

import json
import sys
import time
from pathlib import Path

from PySide6 import QtCore, QtWidgets

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from panel_mtf import referencia as beta


def actions(window, root, app, data):
    assert app.platformName() == "offscreen" and window.testAttribute(
        QtCore.Qt.WA_DontShowOnScreen
    )
    out = Path(sys.argv[1])
    window.main_tabs.setCurrentIndex(1)
    window._set_current_directory(root / "Tomas")
    files = window.file_list
    label = window.selected_file_label
    bar = window.viewer_toolbar
    dialogs = []

    def answer():
        box = app.activeModalWidget()
        if isinstance(box, QtWidgets.QMessageBox):
            dialogs.append(box.text())
            box.accept()

    timer = QtCore.QTimer(window)
    timer.timeout.connect(answer)
    timer.start(35)

    def idle():
        start = time.monotonic()
        while time.monotonic() - start < 30:
            app.processEvents()
            time.sleep(0.015)
            if time.monotonic() - start > 0.7 and not (
                window._threads
                or window._selection_load_timer.isActive()
                or getattr(window, "_preview_prefetch_pending_request", None)
                or getattr(window, "_preview_prefetch_task_active", False)
            ):
                return
        raise RuntimeError("Lectura pendiente")

    def select(row):
        files.setCurrentRow(row, QtCore.QItemSelectionModel.ClearAndSelect)

    def name(item):
        return Path(item.data(QtCore.Qt.UserRole)).name if item else ""

    idle()
    assert files.count() == 4
    for key, op, n in json.loads((root / ".plan").read_bytes()):
        dialogs.clear()
        if op == "select":
            select(n)
        elif op == "add":
            files.item(n).setSelected(True)
        elif op == "remove":
            files.item(n).setSelected(False)
        elif op == "clear":
            files.clearSelection()
        elif op == "cancel":
            select(n)
            files.clearSelection()
        elif op == "switch":
            select(n)
            select(2)
        elif op in ("reading", "stop"):
            select(n)
            window._selection_load_timer.stop()
            window._on_load_selected()
            if op == "stop":
                files.clearSelection()
            else:
                select(2)
        elif op == "width":
            window.resize(n, 900)
        else:
            raise ValueError(op)
        idle()
        current = window._selected_file
        pos = label.mapTo(bar, QtCore.QPoint())
        rect = label.contentsRect()
        data[key] = {
            "active": Path(current).name if current else "",
            "selected": [name(i) for i in files.selectedItems()],
            "row": name(files.currentItem()),
            "label": label.text(),
            "tip": label.toolTip(),
            "status": window.statusBar().currentMessage(),
            "dialog": dialogs.copy(),
            "bar": [bar.width(), bar.height()],
            "rect": [pos.x(), pos.y(), rect.width(), rect.height()],
            "textWidth": label.fontMetrics().horizontalAdvance(label.text()),
        }
        pixels = window.image_result_single._base_pixmap
        if pixels and not pixels.isNull():
            assert pixels.save(str(out / (key + ".png")))
        assert bar.grab().save(str(out / (key + "-barra.png")))
    timer.stop()


if __name__ == "__main__":
    QtCore.QCoreApplication.setAttribute(QtCore.Qt.AA_DontUseNativeDialogs)
    beta.actions = actions
    beta.run(Path(sys.argv[1]))
