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

    from probraw import session

    root = Path(sys.argv[2])
    assert (root / ".qa-session").is_file()
    data = {}

    def read(label):
        QTest.qWait(240)
        q = window.queue_table
        box = window.combo_tiff_compression
        threads = window.spin_tiff_maxworkers
        recent = window.recent_sessions_combo
        data[label] = {
            "source": window.batch_input_dir.text(),
            "destination": window.batch_out_dir.text(),
            "recipe": window.path_recipe.text(),
            "folder": str(window._current_dir),
            "charts": window.profile_charts_dir.text(),
            "selected": list(map(str, window._selected_chart_files)),
            "icc": window.profile_out_path_edit.text(),
            "apply": window.batch_apply_adjustments.isChecked(),
            "list": [[box.itemText(i), box.itemData(i)] for i in range(box.count())],
            "compression": box.currentData(),
            "threads": threads.value(),
            "editable": not threads.isReadOnly(),
            "help": threads.toolTip(),
            "status": window.statusBar().currentMessage(),
            "name": window.session_name_edit.text(),
            "recent": [recent.itemText(i) for i in range(recent.count())],
            "active": window.session_active_label.text(),
            "counts": [
                window.session_stats_labels[k].text()
                for k in [
                    "raw_images",
                    "tiff_images",
                    "icc_profiles",
                    "development_profiles",
                    "raw_sidecars",
                    "queue_items",
                ]
            ],
            "items": [
                [
                    q.cellWidget(i, j).text() if j == 3 else q.item(i, j).text()
                    for j in range(6)
                ]
                for i in range(q.rowCount())
            ],
            "total": window.queue_status_label.text(),
        }
        assert window.grab().save(str(out / ("python-" + label + ".png")))

    window.setAttribute(QtCore.Qt.WA_DontShowOnScreen)
    window.resize(1440, 900)
    window.show()
    QTest.qWait(180)
    window._activate_session(root, session.load_session(root))
    read("abrir")
    window.main_tabs.setCurrentIndex(2)
    window._queue_add_session_raws()
    window._queue_add_session_raws()
    read("lista")
    window.main_tabs.setCurrentIndex(0)
    box = window.combo_tiff_compression
    box.setCurrentIndex(box.findData("zip"))
    window.spin_tiff_maxworkers.setValue(3)
    window.batch_apply_adjustments.setChecked(False)
    window.batch_out_dir.setText(str(root / "02_DRV/Exportar ñ"))
    window.session_capture_edit.setText("Óptica D50 · segunda toma")
    window._on_save_session()
    read("guardar")
    window._activate_session(root, session.load_session(root))
    read("recuperar")
    window.main_tabs.setCurrentIndex(2)
    read("cola")
    (out / "python.json").write_text(
        json.dumps(data, ensure_ascii=False), encoding="utf-8"
    )
    window.hide()


if __name__ == "__main__":
    run(Path(sys.argv[1]))
