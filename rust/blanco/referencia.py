"""Use the reference widgets and their actual controller callbacks."""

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
    keyboard = (root / ".qa-white-keys").exists()
    replay = keyboard and (root / ".qa-white-time").is_file()
    if replay:
        from datetime import datetime

        from probraw.provenance import probraw_proof

        issued = (root / ".qa-white-time").read_text(encoding="utf-8")

        class ReferenceClock:
            @staticmethod
            def now(tz):
                return datetime.fromisoformat(issued).astimezone(tz)

        probraw_proof.datetime = ReferenceClock
    plan = json.loads((root / ".qa-white").read_bytes())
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
    light = window.combo_illuminant_render
    temp = window.spin_render_temperature
    tint = window.spin_render_tint
    picker = window.btn_neutral_picker
    for label, action, arg in plan:
        if label == "manual":
            # Use the actual 8 s timeout, even when execution speeds differ.
            end = time.monotonic() + 9
            while window.statusBar().currentMessage() and time.monotonic() < end:
                app.processEvents()
                time.sleep(0.01)
        if action == "file":
            n = next(
                i
                for i in range(files.count())
                if Path(files.item(i).data(QtCore.Qt.UserRole)).name == arg
            )
            files.setCurrentRow(n, QtCore.QItemSelectionModel.ClearAndSelect)
        if action == "light":
            light.setCurrentIndex(arg)
        if action == "step":
            if keyboard:
                temp.setFocus(QtCore.Qt.OtherFocusReason)
                for kind in (QtCore.QEvent.KeyPress, QtCore.QEvent.KeyRelease):
                    app.sendEvent(
                        temp,
                        QtGui.QKeyEvent(kind, QtCore.Qt.Key_Up, QtCore.Qt.NoModifier),
                    )
            else:
                temp.stepUp()
        if action == "tint":
            if keyboard:
                tint.setFocus(QtCore.Qt.OtherFocusReason)
            tint.setValue(float(arg))
        if action == "edit":
            window.slider_brightness.setValue(-65)
            window.slider_contrast.setValue(17)
            window.slider_vibrance.setValue(25)
            window.slider_saturation.setValue(-15)
        if action == "reset":
            click("Restablecer color")
        if action == "toggle":
            picker.click()
        if action == "pick":
            if not window._neutral_picker_active:
                picker.click()
            if label in ("gris", "calido"):
                panel = window.image_result_single
                _, rect, scale, _, _ = panel._display_geometry()
                pos = (rect.topLeft() + QtCore.QPointF(*arg) * scale).toPoint()
                for kind in (
                    QtCore.QEvent.MouseButtonPress,
                    QtCore.QEvent.MouseButtonRelease,
                ):
                    event = QtGui.QMouseEvent(
                        kind,
                        pos,
                        panel.mapToGlobal(pos),
                        QtCore.Qt.LeftButton,
                        QtCore.Qt.LeftButton
                        if kind == QtCore.QEvent.MouseButtonPress
                        else QtCore.Qt.NoButton,
                        QtCore.Qt.NoModifier,
                    )
                    app.sendEvent(panel, event)
            else:
                window._on_result_image_click(*arg)
        if action == "export":
            apply.trigger()
        message = window.statusBar().currentMessage()
        wait(
            2700 if action in ("file", "export") else 180 if action == "toggle" else 685
        )
        assert window._original_linear is not None
        if replay:
            observed = (target.parent / f"rust-{label}-ms.txt").read_text(
                encoding="utf-8"
            )
            value = observed.split()[-2]
            if value.isdecimal() and window._interactive_preview_last_ms is not None:
                window._interactive_preview_last_ms = float(value)
                window._update_interactive_preview_time_label()
        snapshot(label)
        if keyboard:
            (target / f"python-{label}-ms.txt").write_text(
                window._interactive_preview_time_label.text(), encoding="utf-8"
            )
        assert isinstance(page, QtWidgets.QScrollArea)
        assert page.viewport().grab().save(str(target / f"python-panel-{label}.png"))
        data[label] = {
            "options": [light.itemText(i) for i in range(light.count())],
            "light": light.currentText(),
            "kelvin": temp.value(),
            "tint": tint.value(),
            "step": temp.singleStep(),
            "enabled": picker.isEnabled(),
            "checked": picker.isChecked(),
            "toggle": picker.isCheckable(),
            "tool": window._neutral_picker_active,
            "label": window.label_neutral_picker.text(),
            "vibrance": window.slider_vibrance.value(),
            "saturation": window.slider_saturation.value(),
            "exposure": window.slider_brightness.value(),
            "contrast": window.slider_contrast.value(),
            "prompts": data[label]["prompts"],
            "current": window._selected_file.name,
            "size": list(window._current_result_display_u8.shape[:2][::-1]),
            "zoom": window.viewer_zoom_label.text(),
            "status": window.statusBar().currentMessage(),
        }
        edit = temp.findChild(QtWidgets.QLineEdit)
        data[label]["temperature_edit"] = [
            edit.hasFocus(),
            edit.cursorPosition(),
            edit.selectionStart(),
            edit.selectionEnd(),
            edit.isReadOnly(),
        ]
        if action in ("toggle", "pick"):
            data[label]["message"] = message
        if action == "export":
            data[label]["report"] = window.batch_output.toPlainText()
        shutil.copyfile(
            root / "01_ORG/01_Muestra.dng.probraw.json",
            target / f"python-{label}-edit.json",
        )


if __name__ == "__main__":
    run(Path(sys.argv[1]), actions)
