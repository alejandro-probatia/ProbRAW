"""Drive the Python preferences through the real Qt controls, in a private HOME."""

import hashlib
import json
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
    messages = []
    confirm = False

    def answer():
        box = app.activeModalWidget()
        if isinstance(box, QtWidgets.QMessageBox):
            content = box.text()
            if box.windowTitle() == "Identidad Proof generada":
                content, data["fingerprint"] = content.split("\n")
            messages.append([box.windowTitle(), content])
            button = QtWidgets.QMessageBox.Ok
            if box.standardButtons() & QtWidgets.QMessageBox.No:
                button = (
                    QtWidgets.QMessageBox.Yes if confirm else QtWidgets.QMessageBox.No
                )
            box.button(button).click()

    timer = QtCore.QTimer()
    timer.timeout.connect(answer)
    timer.start(50)
    try:
        window.setAttribute(QtCore.Qt.WA_DontShowOnScreen)
        window.resize(1440, 900)
        window.show()
        window._open_global_settings_dialog()
        dlg = window.global_settings_dialog
        assert not dlg.isModal()
        pages = window.global_settings_tabs
        lang = window.combo_app_language
        signer = window.batch_proof_signer_name
        alg = window.batch_c2pa_alg
        pwd = window.batch_proof_key_passphrase
        monitor = window.path_display_profile
        again = "PROBRAW_QA_AGAIN" in os.environ
        data = {
            "pages": [pages.tabText(i) for i in range(pages.count())],
            "language": [lang.count(), lang.isEnabled(), lang.currentData()],
            "initial_signer": signer.text(),
            "initial_algorithm": alg.currentText(),
            "masked": all(
                p.echoMode() == QtWidgets.QLineEdit.Password
                for p in (pwd, window.batch_c2pa_key_passphrase)
            ),
            "initial_password": bool(pwd.text()),
        }

        def press(label):
            next(
                b for b in dlg.findChildren(QtWidgets.QPushButton) if b.text() == label
            ).click()

        def state(label):
            data[label] = [
                window.check_display_color_management.isChecked(),
                window.check_manual_profile_override.isChecked(),
            ]

        def capture(name, page):
            pages.setCurrentIndex(page)
            pages.tabBar().setFocus()
            loop = QtCore.QEventLoop()
            QtCore.QTimer.singleShot(360, loop.quit)
            loop.exec()
            controls = []
            for w in dlg.findChildren(QtWidgets.QWidget):
                kind = w.metaObject().className()
                if w.isVisible() and kind in (
                    "QComboBox",
                    "QCheckBox",
                    "QLineEdit",
                    "QGroupBox",
                    "QPushButton",
                    "QLabel",
                    "QToolButton",
                ):
                    p = w.mapTo(dlg, QtCore.QPoint(0, 0))
                    controls.append([kind, p.x(), p.y(), w.width(), w.height()])
            data[name + "_controls"] = controls
            assert dlg.grab().save(str(out / ("python-" + name + ".png")))

        if not again:
            capture("general", 0)
            capture("signature", 1)
            capture("monitor", 2)
            state("initial")
            window.check_display_color_management.click()
            state("system_off")
            monitor.setText("Perfil de prueba.icc")
            monitor.editingFinished.emit()
            window.check_manual_profile_override.click()
            state("manual")
            capture("manual", 2)
            window.check_display_color_management.click()
            state("system")
            capture("system", 2)
            window.check_manual_profile_override.click()
            cache = root / ".probraw/ProbRAW"
            if sys.platform == "darwin":
                cache = root / "Library/Caches/ProbRAW"
            assert all(
                window._user_disk_cache_dir(n) == cache / n and (cache / n).is_dir()
                for n in ("thumbnails", "previews", "raw-demosaic")
            )
            assert window._active_session_root is None
            press("Limpiar caché")
            data["cancel_cache"] = all(
                (cache / n).exists() for n in ("thumbnails", "previews", "raw-demosaic")
            )
            confirm = True
            press("Limpiar caché")
            confirm = False
            data["clear_cache"] = window.statusBar().currentMessage()
            pages.setCurrentIndex(1)
            signer.setText("  Prueba Álvarez  ")
            signer.editingFinished.emit()
            alg.setCurrentText("es384")
            window.batch_c2pa_signer_name.setText("  Laboratorio ñ  ")
            window.batch_c2pa_timestamp_url.setText("http://127.0.0.1:1/prueba")
            press("Guardar configuracion")
            press("Cerrar")
            window._open_global_settings_dialog()
            data["reopened"] = dlg == window.global_settings_dialog and dlg.isVisible()
            secret = os.environ["PROBRAW_QA_SECRET"]
            pwd.setText(secret)
            pwd.editingFinished.emit()
            press("Generar identidad local Proof")
            data["secret_retained"] = pwd.text() == secret

            def pair_digest():
                return hashlib.sha256(
                    Path(window.batch_proof_key_path.text()).read_bytes()
                    + Path(window.batch_proof_public_key_path.text()).read_bytes()
                ).digest()

            first = pair_digest()
            press("Generar identidad local Proof")
            data["stable_pair"] = first == pair_digest()
            data["generated_name"] = Path(window.batch_proof_key_path.text()).name
        else:
            state("restored")
            data.update(
                restored_path=monitor.text(),
                restored_tsa=window.batch_c2pa_timestamp_url.text(),
                restored_agent=window.batch_c2pa_signer_name.text(),
            )
        data["identity_paths"] = bool(
            window.batch_proof_key_path.text()
            and window.batch_proof_public_key_path.text()
        )
        data["messages"] = messages
        press("Cerrar")
        (out / ("python-reopen.json" if again else "python.json")).write_text(
            json.dumps(data, indent=2) + "\n", encoding="utf-8"
        )
    finally:
        timer.stop()
        window._shutdown_background_threads(timeout_ms=30000)
        window.close()
        window.deleteLater()
        app.processEvents()


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O")
    run(Path(sys.argv[1]))
