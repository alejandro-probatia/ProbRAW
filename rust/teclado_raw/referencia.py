"""Observa el menú abierto en la beta de ProbRAW con Qt fuera de pantalla."""

import sys
import time
from pathlib import Path

from PySide6 import QtCore, QtWidgets
from PySide6.QtTest import QTest

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "desktop/tests"), str(HERE.parent)]
from layout import WaitForWorker
from panel_mtf import referencia as beta


def actions(window, root, app, report):
    assert app.platformName() == "offscreen" and (root / ".qa-teclado").is_file()
    workers = WaitForWorker(app)
    app.installEventFilter(workers)
    QtWidgets.QApplication.setActiveWindow(window)
    window.main_tabs.setCurrentIndex(1)
    window._set_current_directory(root / "Originales")
    assert window.file_list.count() == 4
    window.file_list.setCurrentRow(0)

    def wait():
        limit = time.monotonic() + 45
        QTest.qWait(220)
        while (
            window._threads
            or window._selection_load_timer.isActive()
            or window._current_result_display_u8 is None
        ):
            assert time.monotonic() < limit
            app.processEvents()
            time.sleep(0.03)
        QTest.qWait(150)

    wait()
    assert window._selected_file.name == "Carta.tiff"
    window.right_workflow_tabs.setCurrentIndex(3)
    method = window.combo_demosaic
    method.setFocus(QtCore.Qt.TabFocusReason)
    wait()
    report["methods"] = [
        [method.itemData(i), method.model().item(i).isEnabled()]
        for i in range(method.count())
    ]
    actions = report["actions"] = []

    def step(name, keys, accept=QtCore.Qt.Key_Return):
        initial = method.currentData()
        method.showPopup()
        app.processEvents()
        view = method.view()
        assert view.isVisible()
        for key in keys:
            QTest.keyClick(view, key)
        highlighted = method.itemData(view.currentIndex().row())
        current = method.currentData()
        QTest.keyClick(view, accept)
        wait()
        actions.append(
            [
                name,
                initial,
                current,
                highlighted,
                method.currentData(),
                window._build_effective_recipe().demosaic_algorithm,
                view.isVisible(),
            ]
        )

    k = QtCore.Qt
    step("cancel-end", [k.Key_End], k.Key_Escape)
    step("end", [k.Key_End])
    step("home", [k.Key_Home])
    step("down", [k.Key_Down])
    step("end-up", [k.Key_End, k.Key_Up])
    step("home-down", [k.Key_Home, k.Key_Down])
    step("end-down", [k.Key_End, k.Key_Down])
    step("cancel-home", [k.Key_Home], k.Key_Escape)
    step("home-up", [k.Key_Home, k.Key_Up])
    QTest.keyClick(method, k.Key_End)
    wait()
    last = method.currentData()
    QTest.keyClick(method, k.Key_Home)
    wait()
    report["closed"] = [last, method.currentData()]
    app.removeEventFilter(workers)
    assert not workers.timed_out


if __name__ == "__main__":
    QtCore.QCoreApplication.setAttribute(QtCore.Qt.AA_DontUseNativeDialogs)
    beta.actions = actions
    beta.run(Path(sys.argv[1]))
