"""Ejecutar el comando original de revelado en la interfaz Python con datos privados."""
import json
import sys
import time
from pathlib import Path
from unittest.mock import patch

from PySide6 import QtCore, QtWidgets

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from panel_mtf import referencia as beta


def actions(window, root, app, data):
    assert app.platformName() == "offscreen" and window.testAttribute(QtCore.Qt.WA_DontShowOnScreen)
    out = Path(sys.argv[1])
    window.main_tabs.setCurrentIndex(1)
    files = window.file_list
    prompts, errors = [], []

    def answer():
        box = app.activeModalWidget()
        if isinstance(box, QtWidgets.QMessageBox):
            errors.append(box.text())
            box.accept()

    timer = QtCore.QTimer(window)
    timer.timeout.connect(answer)
    timer.start(40)

    def wait():
        start = time.monotonic()
        while time.monotonic() - start < 52:
            app.processEvents()
            time.sleep(0.012)
            if time.monotonic() - start > 0.9 and not (
                window._threads or window._selection_load_timer.isActive()
                or getattr(window, "_preview_prefetch_pending_request", None)
                or getattr(window, "_preview_prefetch_task_active", False)
            ):
                return
        raise RuntimeError("Lectura pendiente")

    def press(row):
        files.setCurrentRow(row, QtCore.QItemSelectionModel.ClearAndSelect)

    def path(target):
        return Path(target).relative_to(root).as_posix() if target else ""

    def state():
        item = files.currentItem()
        return {
            "selected": path(item.data(QtCore.Qt.UserRole)) if item and item.isSelected() else "",
            "shown": path(window._selected_file),
            "delay": window._selection_load_timer.isActive(),
            "status": window.statusBar().currentMessage(),
        }

    def choose(_parent, caption, suggestion, *_args, **_kwargs):
        prompts.append(dict(state(), title=caption, suggestion=Path(suggestion).name))
        if cmd.get("mode") == "png":
            return str(out / "Entregas" / (label + ".png")), "PNG (*.png)"
        return str(out / "Entregas" / (label + ".tiff")), "TIFF (*.tif *.tiff)"

    for cmd in json.loads((root / ".plan").read_bytes()):
        label = cmd["name"]
        prompts.clear()
        errors.clear()
        if "folder" in cmd:
            window._set_current_directory(root / cmd["folder"])
            wait()
        if "load" in cmd:
            press(cmd["load"])
            wait()
        begin = state()
        if "pick" in cmd:
            press(cmd["pick"])
        before = state()
        with patch.object(QtWidgets.QFileDialog, "getSaveFileName", choose):
            if cmd.get("mode") == "png":
                window._on_save_preview()
            elif cmd.get("export"):
                window._on_develop_selected()
        after = state()
        if "then" in cmd:
            press(cmd["then"])
        wait()
        if cmd.get("pixels") and window._preview_srgb is not None:
            import numpy as np
            from PIL import Image
            frame = np.clip(np.round(window._preview_srgb * 255.0), 0, 255).astype(np.uint8)
            Image.fromarray(frame).save(out / (label + "-srgb.png"))
        data[label] = dict(begin=begin, when=before, after=after, end=state(),
                           prompt=list(prompts), errors=list(errors))
        (out / "avance.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf8")
    timer.stop()


if __name__ == "__main__":
    QtCore.QCoreApplication.setAttribute(QtCore.Qt.AA_DontUseNativeDialogs)
    beta.actions = actions
    beta.run(Path(sys.argv[1]))
