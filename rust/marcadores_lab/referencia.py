"""Exercise the unmodified beta UI on the same chips as the Qt probe."""

import sys
import time
from pathlib import Path

from PySide6 import QtCore, QtGui, QtWidgets
from PySide6.QtTest import QTest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from panel_mtf import referencia as beta

from probraw import session


def actions(window, root, app, states):
    def wait():
        limit = time.monotonic() + 45
        start = time.monotonic()
        while time.monotonic() < limit:
            app.processEvents()
            time.sleep(0.02)
            if (
                time.monotonic() - start > 0.74
                and not window._threads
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

    raw = (root / "01_ORG/Color.NEF").exists()
    filename = "Color.NEF" if raw else "Borde.tiff"
    choose(filename)
    if not window._color_picker_active:
        window.btn_color_picker.click()
    wait()
    assert window._color_picker_source_is_real_pixels()
    table = window.color_samples_table

    def record(key):
        wait()
        samples = window._color_picker_samples_state()["samples"]
        states[key] = {
            "table": [
                [table.item(i, j).text() for j in range(table.columnCount())]
                for i in range(table.rowCount())
            ],
            "markers": [p["color"] for p in window.image_result_single._sample_markers],
            "rows": samples,
            "caption": window.label_color_picker.text(),
            "reference": window.color_sample_group_reference_combo.currentText(),
            "view": window._selected_file.name,
        }

    def measure(m, x, y):
        window.color_picker_matrix_combo.setCurrentIndex(m)
        expected = table.rowCount() + 1
        window._apply_color_picker_at(x, y)
        wait()
        assert table.rowCount() == expected

    def color(i, value):
        def answer():
            dialog = app.activeModalWidget()
            if isinstance(dialog, QtWidgets.QColorDialog):
                if value:
                    dialog.setCurrentColor(QtGui.QColor(value))
                    dialog.accept()
                else:
                    dialog.reject()

        timer = QtCore.QTimer(window)
        timer.timeout.connect(answer)
        timer.start(60)
        try:
            window._choose_color_sample_marker_color(i)
        finally:
            timer.stop()

    if (Path(sys.argv[1]) / ".reabrir").exists():
        record("cold")
        return
    origin = (4144, 2760) if raw else (0, 0)
    measure(4, *origin)
    measure(4, *origin)
    window._create_color_sample_group(name="Patrón")
    measure(2, *((2144, 1760) if raw else (160, 130)))
    record("original")
    color(0, "#ff00ff")
    record("table")
    window.color_samples_view_combo.setCurrentIndex(1)
    color(2, "#ffff80")
    record("cards")
    color(0, None)
    record("cancel")
    window.color_samples_view_combo.setCurrentIndex(0)
    if not raw:
        window._edit_undo()
        record("undo")
        window._edit_redo()
        record("redo")
    window.color_sample_group_reference_combo.setCurrentIndex(1)
    record("reference")
    table.setFocus()
    QTest.keyClick(table, QtCore.Qt.Key_F5)
    record("shortcut")
    measure(0, *((6144, 3560) if raw else (600, 420)))
    record("append")
    window.gamut_profile_b_combo.setCurrentIndex(3)
    wait()
    window._refresh_color_picker_samples_from_current_image()
    record("gamut")
    if not raw:
        window.spin_exposure.setValue(-1.0)
        record("exposure")
    table.item(0, 3).setText("Control de color")
    record("note")
    choose("Otra.tiff")
    record("other")
    choose(filename)
    record("reopen")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Sin -O")
    beta.actions = actions
    QtCore.QCoreApplication.setAttribute(QtCore.Qt.AA_DontUseNativeDialogs)
    beta.run(Path(sys.argv[1]))
