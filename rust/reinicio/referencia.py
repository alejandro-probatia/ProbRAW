"""Reference startup and clean shutdown in a private Qt home."""

import json
import os
import time
from pathlib import Path
from unittest.mock import patch

from PySide6 import QtCore, QtGui, QtWidgets

from probraw import gui
from probraw.i18n import install_translator, resolve_language


def main():
    home = Path.home()
    out = Path(os.environ["QA_OUT"])
    step = os.environ["QA_STEP"]
    assert (home / ".qa-reinicio").is_file() and os.environ["PROBRAW_SETTINGS_DIR"]
    gui.ProbRawMainWindow._detect_storage_roots = lambda self: [home]
    gui.ProbRawMainWindow._filesystem_model_root = lambda self, folder: str(home)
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
    if fixed := os.environ.get("QA_CONTROL_TIME"):
        from probraw import session

        session._utc_now_iso = lambda: fixed
    window = gui.ProbRawMainWindow()
    window.setAttribute(QtCore.Qt.WA_DontShowOnScreen)
    assert Path(window._settings.fileName()).is_relative_to(
        Path(os.environ["PROBRAW_SETTINGS_DIR"])
    )

    def wait(ms):
        start = time.monotonic()
        while time.monotonic() - start < ms / 1000:
            app.processEvents()
            time.sleep(0.012)

    def snapshot(key):
        wait(480)
        assert window.grab().save(str(out / f"python-{key}.png"))

    def common():
        return {
            "thumb": window.thumbnail_size_slider.value(),
            "witness": window.check_histogram_clip_witness.isChecked(),
            "overlay": window.check_image_clip_overlay.isChecked(),
            "session": str(window._active_session_root or ""),
            "folder": window.current_dir_label.text(),
            "status": window.statusBar().currentMessage(),
        }

    data = {"start" + k.title(): v for k, v in common().items()}
    data.update(
        geometry=[window.width(), window.height()],
        startTab=window.main_tabs.currentIndex(),
    )
    window.resize(1440, 900)
    window.show()
    wait(500)
    if step == "guardar":
        with patch.object(
            QtWidgets.QFileDialog,
            "getExistingDirectory",
            return_value=str(home / "Proyecto ñ"),
        ):
            window._on_open_session()
        wait(500)
        window.thumbnail_size_slider.setValue(164)
        window.check_histogram_clip_witness.setChecked(False)
        window.check_image_clip_overlay.setChecked(False)
    wait(1250)
    snapshot("sesion")
    files = window.file_list
    recent = window.recent_sessions_combo
    data.update(
        **common(),
        root=window.session_root_path.text(),
        name=window.session_name_edit.text(),
        active=window.session_active_label.text(),
        info=window.session_illumination_edit.text(),
        notes=window.session_capture_edit.text(),
        input=window.batch_input_dir.text(),
        output=window.batch_out_dir.text(),
        queue=window.queue_table.rowCount(),
        selected=window.selected_file_label.text(),
        recent=[recent.itemText(i) for i in range(recent.count())],
        files=[
            files.item(i).data(QtCore.Qt.AccessibleTextRole)
            for i in range(files.count())
        ],
        workers=window.spin_tiff_maxworkers.value(),
    )
    window.main_tabs.setCurrentIndex(1)
    wait(500)
    if step == "guardar":
        window.raw_splitter.setSizes([340, 760, 312])
        window.viewer_splitter.setSizes([425, 248])
    if step == "enfoque":
        window._action_side_columns_focus.trigger()
    snapshot("ajustar")
    data.update(
        horizontal=window.raw_splitter.sizes(),
        vertical=window.viewer_splitter.sizes(),
        grid=[files.iconSize().width(), files.iconSize().height()],
    )
    window.main_tabs.setCurrentIndex(2)
    snapshot("cola")
    assert window.close()
    window._settings.sync()
    window.deleteLater()
    QtCore.QCoreApplication.sendPostedEvents(None, QtCore.QEvent.DeferredDelete)
    app.processEvents()
    (out / "python.json").write_text(
        json.dumps(data, ensure_ascii=False), encoding="utf-8"
    )


if __name__ == "__main__":
    main()
