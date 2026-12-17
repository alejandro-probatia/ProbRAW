"""Render the original signature panel with isolated settings at scale 1."""

import os
import sys
from pathlib import Path

os.environ.update(QT_QPA_PLATFORM="offscreen", QT_SCALE_FACTOR="1")
for key in ("QT_PLUGIN_PATH", "QT_QPA_PLATFORM_PLUGIN_PATH"):
    os.environ.pop(key, None)
base = Path(sys.argv[1]).resolve()
base.mkdir(parents=True, exist_ok=True)
for key in (
    "PROBRAW_SETTINGS_DIR",
    "PROBRAW_HOME",
    "USERPROFILE",
    "HOME",
    "XDG_CONFIG_HOME",
    "XDG_CACHE_HOME",
):
    os.environ[key] = str(base)
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from PySide6 import QtWidgets, QtGui, QtCore
from probraw import gui


def run():
    gui.ProbRawMainWindow._default_work_directory = lambda self: base
    gui.ProbRawMainWindow._detect_storage_roots = lambda self: [base]
    gui.ProbRawMainWindow._filesystem_model_root = lambda self, folder: str(base)
    app = QtWidgets.QApplication([])
    assert app.platformName() == "offscreen"
    app.setOrganizationName(gui.ORG_NAME)
    app.setApplicationName(gui.APP_NAME)
    if os.name == "nt":
        for name in ("segoeui", "segoeuib", "seguisb", "segoeuii", "consola"):
            QtGui.QFontDatabase.addApplicationFont(
                str(Path(os.environ["WINDIR"]) / "Fonts" / (name + ".ttf"))
            )
        app.setFont(QtGui.QFont("Segoe UI", 9))
    gui.apply_probraw_dark_theme(app)
    app.setQuitOnLastWindowClosed(False)
    window = gui.ProbRawMainWindow()
    try:
        dialog = window.global_settings_dialog
        dialog.setAttribute(QtCore.Qt.WA_DontShowOnScreen)
        window.global_settings_tabs.setCurrentIndex(1)
        dialog.show()
        app.processEvents()
        assert not window.isVisible()
        assert dialog.grab().save(str(base / "python.png"))
        print(dialog.size(), window.global_settings_tabs.tabText(1))
        dialog.hide()
    finally:
        window._shutdown_background_threads()
        window.close()
        window.deleteLater()
        app.processEvents()


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O")
    run()
