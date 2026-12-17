"""Drive the original Qt controls, including the menu shortcut."""

import sys
from pathlib import Path

from PySide6 import QtCore, QtGui
from PySide6.QtTest import QTest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from probraw import session
from rust.grupos.referencia import run


def actions(window, root, app, snapshot, click, data):
    import time

    src = root / "01_ORG"
    assert (root / ".qa-aplicar").is_file()

    def choose(names):
        files = window.file_list
        with QtCore.QSignalBlocker(files):
            files.clearSelection()
            for i in reversed(range(files.count())):
                item = files.item(i)
                if Path(item.data(QtCore.Qt.UserRole)).name in names:
                    item.setSelected(True)
            assert len(files.selectedItems()) == len(names), (files.count(), names)

    def capture(label):
        snapshot(label)
        data[label].update(
            selection=[
                Path(item.data(QtCore.Qt.UserRole)).name
                for item in window.file_list.selectedItems()
            ],
            active=window.main_tabs.currentIndex(),
            report=window.batch_output.toPlainText(),
            input=window.batch_input_dir.text(),
            target=window.batch_out_dir.text(),
            adjust=window.batch_apply_adjustments.isChecked(),
        )

    def drive(label, action):
        window.batch_c2pa_timestamp_url.setText("http://127.0.0.1:1/stamp")
        if action == 2:
            item = next(
                v
                for v in window.findChildren(QtGui.QAction)
                if v.text() == "Aplicar ajustes a selección"
            )
            assert item.shortcut() == QtGui.QKeySequence("Ctrl+R")
            item.trigger()
        else:
            click("Aplicar a carpeta" if action else "Aplicar a selección")
        deadline = time.monotonic() + 100
        while window._threads and time.monotonic() < deadline:
            app.processEvents()
            time.sleep(0.005)
        assert not window._threads
        capture(label)

    window._activate_session(root, session.load_session(root))
    window._set_current_directory(src)
    window.main_tabs.setCurrentIndex(1)
    window.right_workflow_tabs.setCurrentIndex(3)
    choose([])
    capture("inicio")
    QTest.qWait(1080)
    drive("vacia", 0)
    window.batch_input_dir.setText(str(root / "ausente"))
    drive("invalida", 1)
    window.batch_input_dir.setText(str(root / "vacia"))
    drive("sinimagenes", 1)
    window.batch_input_dir.setText(str(src))
    scroll = window.right_workflow_tabs.widget(3).verticalScrollBar()
    scroll.setValue(scroll.maximum())
    capture("derivados")
    choose(["01_Muestra.dng", "01_Muestra.png"])
    drive("seleccion", 0)
    QTest.qWait(2160)
    capture("seleccionreposo")
    window.main_tabs.setCurrentIndex(1)
    choose(["02_Azul.TIF"])
    drive("atajo", 2)
    QTest.qWait(2160)
    capture("atajoreposo")
    window.main_tabs.setCurrentIndex(1)
    window.batch_apply_adjustments.setChecked(False)
    drive("carpeta", 1)
    QTest.qWait(2050)
    window.main_tabs.setCurrentIndex(2)
    capture("monitor")
    window._activate_session(root, session.load_session(root))
    window.main_tabs.setCurrentIndex(2)
    capture("volver")


if __name__ == "__main__":
    run(Path(sys.argv[1]), actions)
