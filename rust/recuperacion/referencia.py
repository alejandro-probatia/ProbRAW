"""Exercise saving and restoring a session with the original Python controls."""

import json
import shutil
import sys
import time
from pathlib import Path

from PySide6 import QtCore, QtGui, QtWidgets

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from probraw import session
from rust.grupos.referencia import run


def actions(window, root, app, snapshot, click, data):
    target = Path(sys.argv[1])
    app.setCursorFlashTime(0)
    initial_size = [window.width(), window.height()]
    window.resize(1440, 960)
    window._activate_session(root, session.load_session(root))
    window._set_current_directory(root / "01_ORG")
    window.main_tabs.setCurrentIndex(1)
    window.right_workflow_tabs.setCurrentIndex(2)
    window.batch_c2pa_timestamp_url.setText("http://127.0.0.1:1/stamp")
    files = window.file_list
    fields = {
        "brightness_ev": "brightness",
        "grade_midtones_saturation": "grade_midtones_sat",
        "grade_highlights_saturation": "grade_highlights_sat",
        "grade_shadows_saturation": "grade_shadows_sat",
    }
    names = "sharpen radius noise_luma noise_color ca_red ca_blue brightness_ev contrast highlights shadows whites blacks black_point white_point midtone vibrance saturation grade_midtones_hue grade_midtones_saturation grade_shadows_hue grade_shadows_saturation grade_highlights_hue grade_highlights_saturation grade_blending grade_balance"
    sliders = {n: getattr(window, "slider_" + fields.get(n, n)) for n in names.split()}
    apply = next(
        a
        for a in window.findChildren(QtGui.QAction)
        if a.text() == "Aplicar ajustes a selección"
    )
    save = next(
        a
        for a in window.findChildren(QtWidgets.QPushButton)
        if a.text() == "Guardar sesión"
    )
    for label, action, arg in json.loads((root / ".qa-recovery").read_bytes()):
        if action == "file":
            i = next(
                i
                for i in range(files.count())
                if Path(files.item(i).data(QtCore.Qt.UserRole)).name == arg
            )
            files.setCurrentRow(i, QtCore.QItemSelectionModel.ClearAndSelect)
        elif action == "edit":
            for k, v in sorted(arg.items()):
                sliders[k].setValue(v)
        elif action == "save":
            save.click()
        elif action == "export":
            apply.trigger()
        else:
            assert action == "open"
        start = time.monotonic()
        while time.monotonic() - start < 65:
            app.processEvents()
            time.sleep(0.01)
            if (
                time.monotonic() - start > 0.75
                and not window._threads
                and not window._selection_load_timer.isActive()
                and not getattr(window, "_preview_prefetch_pending_request", None)
                and not getattr(window, "_preview_prefetch_task_active", False)
            ):
                break
        else:
            raise TimeoutError("Vista pendiente")
        snapshot(label)
        values = {k: s.value() for k, s in sliders.items()}
        values["exposure"] = window.spin_exposure.value()
        data[label]["initial_size"] = initial_size
        data[label]["controls"] = values
        data[label]["source"] = (
            window._selected_file.name if window._selected_file else ""
        )
        if action == "export":
            data[label]["report"] = window.batch_output.toPlainText()
        shutil.copyfile(
            root / "00_configuraciones/session.json",
            target / f"python-{label}-saved.json",
        )


if __name__ == "__main__":
    run(Path(sys.argv[1]), actions)
