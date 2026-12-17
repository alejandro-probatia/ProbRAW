"""Exercise the unmodified beta UI on the same chips as the Qt probe."""

import sys
import time
from pathlib import Path

from PySide6 import QtCore, QtWidgets
from PySide6.QtTest import QTest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from panel_mtf import referencia as beta

from probraw import session


def actions(window, root, app, states):
    def wait():
        limit = time.monotonic() + 45
        QTest.qWait(635)
        while time.monotonic() < limit:
            QTest.qWait(25)
            if (
                not window._threads
                and not window._selection_load_timer.isActive()
                and not getattr(window, "_preview_prefetch_pending_request", None)
                and not getattr(window, "_preview_prefetch_task_active", False)
            ):
                return
        raise TimeoutError("Revelado")

    window._activate_session(root, session.load_session(root))
    window._set_current_directory(root / "01_ORG")
    window.main_tabs.setCurrentIndex(1)
    window.left_tabs.setCurrentIndex(1)
    window.activateWindow()
    wait()

    def choose(filename):
        items = window.file_list
        row = next(
            i
            for i in range(items.count())
            if Path(items.item(i).data(QtCore.Qt.UserRole)).name == filename
        )
        items.setCurrentRow(row, QtCore.QItemSelectionModel.ClearAndSelect)
        wait()
        assert window._selected_file.name == filename

    choose("Borde.tiff")
    window.btn_color_picker.click()
    wait()
    assert window._color_picker_source_is_real_pixels()
    table = window.color_samples_table
    combo = window.color_sample_group_reference_combo

    def snapshot(name):
        def cells(widget):
            return [
                [widget.item(i, j).text() for j in range(widget.columnCount())]
                for i in range(widget.rowCount())
            ]

        QTest.qWait(60)
        cards = []
        for i in range(table.rowCount()):
            widget = window.color_sample_cards_layout.itemAt(i).widget()
            for label in widget.findChildren(QtWidgets.QLabel):
                if "DE76 ref " in label.text():
                    cards.append(" | ".join(label.text().split(" | ")[:3]))
        marks = window.image_result_single._sample_markers
        states[name] = {
            "table": cells(table),
            "selected": sorted(r.row() for r in table.selectionModel().selectedRows()),
            "cursor": table.currentRow(),
            "marker": next((i for i, m in enumerate(marks) if m["selected"]), -1),
            "overlay": len(marks),
            "cards": cards,
            "reference": combo.currentText(),
            "caption": window.label_color_picker.text(),
            "focus": table.hasFocus(),
            "summary": cells(window.color_sample_group_table),
            "labs": [s["lab"] for s in window._color_picker_samples_state()["samples"]],
        }

    def key(target, code, mod=QtCore.Qt.NoModifier):
        target.setFocus()
        QTest.keyClick(target, code, mod)
        QTest.qWait(35)

    def measure(i):
        window.color_picker_matrix_combo.setCurrentIndex(i % 5)
        previous = table.rowCount()
        window._apply_color_picker_at(50 + 70 * i, 30 + 25 * i)
        wait()
        assert table.rowCount() == previous + 1

    def button(text):
        return next(
            b for b in window.findChildren(QtWidgets.QPushButton) if b.text() == text
        )

    for i in range(5):
        if i == 2:
            window._create_color_sample_group(name="Grises y color")
        measure(i)
    snapshot("initial")
    key(combo, QtCore.Qt.Key_Down)
    snapshot("reference")
    table.item(4, 1).setText("Conjunto 1")
    snapshot("regroup")
    window._create_color_sample_group(name="Vacio")
    key(combo, QtCore.Qt.Key_Down)
    snapshot("empty")
    key(combo, QtCore.Qt.Key_Up)
    snapshot("return")
    table.setCurrentCell(0, 0)
    key(table, QtCore.Qt.Key_Down)
    snapshot("keyboard")
    measure(5)
    snapshot("append")
    erase = button("Eliminar seleccion")
    key(erase, QtCore.Qt.Key_Space)
    snapshot("delete")
    key(erase, QtCore.Qt.Key_Space)
    snapshot("repeat")
    window._edit_undo()
    wait()
    snapshot("undo")
    window._edit_redo()
    wait()
    snapshot("redo")
    table.setCurrentCell(0, 0)
    key(table, QtCore.Qt.Key_Down, QtCore.Qt.ShiftModifier)
    snapshot("range")
    key(erase, QtCore.Qt.Key_Space)
    snapshot("removeRange")
    window._edit_undo()
    wait()
    snapshot("restoreRange")
    choose("Otra.tiff")
    snapshot("other")
    choose("Borde.tiff")
    snapshot("reopen")
    key(button("Limpiar tomas"), QtCore.Qt.Key_Space)
    snapshot("clear")
    if not window._color_picker_active:
        window.btn_color_picker.click()
        wait()
    measure(0)
    key(table, QtCore.Qt.Key_Home)
    key(table, QtCore.Qt.Key_Space)
    snapshot("only")
    key(erase, QtCore.Qt.Key_Space)
    snapshot("last")
    for i in range(4):
        measure(i)
    table.setCurrentCell(
        0,
        0,
        QtCore.QItemSelectionModel.ClearAndSelect | QtCore.QItemSelectionModel.Rows,
    )
    table.selectionModel().select(
        table.model().index(2, 0),
        QtCore.QItemSelectionModel.Select | QtCore.QItemSelectionModel.Rows,
    )
    snapshot("apart")
    key(erase, QtCore.Qt.Key_Space)
    snapshot("removeApart")
    window._edit_undo()
    wait()
    snapshot("restoreApart")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Sin -O")
    beta.actions = actions
    QtCore.QCoreApplication.setAttribute(QtCore.Qt.AA_DontUseNativeDialogs)
    beta.run(Path(sys.argv[1]))
