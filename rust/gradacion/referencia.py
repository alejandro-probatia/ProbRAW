"""Use the reference widgets and their actual controller callbacks."""

import hashlib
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
    replay = (root / ".qa-grade-time").is_file()
    if replay:
        from datetime import datetime

        from probraw.provenance import probraw_proof

        issued = iter(json.loads((root / ".qa-grade-time").read_bytes()))

        class ReferenceClock:
            @staticmethod
            def now(tz):
                return datetime.fromisoformat(next(issued)).astimezone(tz)

        probraw_proof.datetime = ReferenceClock
    plan = json.loads((root / ".qa-grade").read_bytes())
    window._activate_session(root, session.load_session(root))
    window._set_current_directory(root / "01_ORG")
    window.main_tabs.setCurrentIndex(1)
    window.batch_c2pa_timestamp_url.setText("http://127.0.0.1:1/stamp")
    window.right_workflow_tabs.setCurrentIndex(1)
    page = window.right_workflow_tabs.widget(1).findChild(QtWidgets.QScrollArea)
    apply = next(
        a
        for a in window.findChildren(QtGui.QAction)
        if a.text() == "Aplicar ajustes a selección"
    )
    files = window.file_list

    def wait(ms):
        start = time.monotonic()
        idle = None
        while time.monotonic() - start < 65:
            app.processEvents()
            time.sleep(0.01)
            if (
                window._threads
                or window._selection_load_timer.isActive()
                or getattr(window, "_preview_prefetch_pending_request", None)
                or getattr(window, "_preview_prefetch_task_active", False)
            ):
                idle = None
                continue
            idle = idle or time.monotonic()
            if 1000 * (time.monotonic() - start) >= ms and (
                ms < 2600 or time.monotonic() - idle >= 2.34
            ):
                return
        raise RuntimeError("Tarea pendiente en el visor")

    wait(680)
    fields = {
        "brightness_ev": "brightness",
        "grade_midtones_saturation": "grade_midtones_sat",
        "grade_highlights_saturation": "grade_highlights_sat",
        "grade_shadows_saturation": "grade_shadows_sat",
    }
    names = "brightness_ev contrast highlights shadows whites blacks black_point white_point midtone vibrance saturation grade_midtones_hue grade_midtones_saturation grade_shadows_hue grade_shadows_saturation grade_highlights_hue grade_highlights_saturation grade_blending grade_balance"
    sliders = {n: getattr(window, "slider_" + fields.get(n, n)) for n in names.split()}
    header = next(
        b
        for b in page.findChildren(QtWidgets.QToolButton)
        if b.text() == "Gradacion de color"
    )
    reset = next(
        b
        for b in page.findChildren(QtWidgets.QPushButton)
        if b.text() == "Restablecer gradacion"
    )
    scroll = page.verticalScrollBar()
    for label, action, arg in plan:
        if action == "file":
            i = next(
                i
                for i in range(files.count())
                if Path(files.item(i).data(QtCore.Qt.UserRole)).name == arg
            )
            files.setCurrentRow(i, QtCore.QItemSelectionModel.ClearAndSelect)
        if action == "expand" and not header.isChecked():
            header.click()
        if action == "values":
            for key, number in arg:
                sliders[key].setValue(number)
        if action == "key":
            focus = sliders[arg]
            focus.setFocus(QtCore.Qt.OtherFocusReason)
            for kind in (QtCore.QEvent.KeyPress, QtCore.QEvent.KeyRelease):
                app.sendEvent(
                    focus,
                    QtGui.QKeyEvent(kind, QtCore.Qt.Key_Right, QtCore.Qt.NoModifier),
                )
        if action == "clear":
            reset.click()
        if action == "tone":
            click("Restablecer tono")
        if action == "undo":
            window.action_edit_undo.trigger()
        if action == "redo":
            window.action_edit_redo.trigger()
        if action == "export":
            apply.trigger()
        wait(
            arg if action == "wait" else (2700 if action in ("file", "export") else 680)
        )
        if action == "expand":
            scroll.setValue(scroll.maximum())
        if action == "show":
            scroll.setValue(arg)
        if replay:
            observed = (target.parent / f"rust-{label}-ms.txt").read_text(
                encoding="utf-8"
            )
            value = observed.split()[-2]
            if value.isdecimal() and window._interactive_preview_last_ms is not None:
                window._interactive_preview_last_ms = float(value)
                window._update_interactive_preview_time_label()
        snapshot(label)
        (target / f"python-{label}-ms.txt").write_text(
            window._interactive_preview_time_label.text(), encoding="utf-8"
        )
        assert page.viewport().grab().save(str(target / f"python-panel-{label}.png"))
        data[label] = {
            "frame": hashlib.sha256(
                window._current_result_display_u8.tobytes()
            ).hexdigest(),
            "ranges": {
                k: [s.value(), s.minimum(), s.maximum(), s.isEnabled()]
                for k, s in sliders.items()
            },
            "button": bool(reset),
            "expanded": header.isChecked(),
            "scroll": [scroll.value(), scroll.maximum()],
            "current": window._selected_file.name,
            "size": list(window._current_result_display_u8.shape[:2][::-1]),
            "zoom": window.viewer_zoom_label.text(),
            "prompts": data[label]["prompts"],
        }
        if action in ("undo", "redo"):
            data[label]["message"] = window.statusBar().currentMessage()
        if action == "export":
            data[label]["report"] = window.batch_output.toPlainText()
        shutil.copyfile(
            root / "01_ORG/01_Muestra.dng.probraw.json",
            target / f"python-{label}-edit.json",
        )
    if replay:
        assert next(issued, None) is None


if __name__ == "__main__":
    run(Path(sys.argv[1]), actions)
