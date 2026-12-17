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
    replay = (root / ".qa-seleccion-time").is_file()
    if replay:
        from datetime import datetime

        from probraw.provenance import probraw_proof

        issued = iter(json.loads((root / ".qa-seleccion-time").read_bytes()))

        class ReferenceClock:
            @staticmethod
            def now(tz):
                return datetime.fromisoformat(next(issued)).astimezone(tz)

        probraw_proof.datetime = ReferenceClock
    plan = json.loads((root / ".qa-seleccion").read_bytes())
    window._activate_session(root, session.load_session(root))
    window._set_current_directory(root / "01_ORG")
    window.main_tabs.setCurrentIndex(1)
    window.batch_c2pa_timestamp_url.setText("http://127.0.0.1:1/stamp")
    window.right_workflow_tabs.setCurrentIndex(2)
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
    names = "sharpen radius noise_luma noise_color ca_red ca_blue"
    sliders = {n: getattr(window, "slider_" + n) for n in names.split()}
    page = next(
        s
        for s in window.right_workflow_tabs.widget(2).findChildren(
            QtWidgets.QScrollArea
        )
        if s.isAncestorOf(sliders["sharpen"])
    )

    def button(text):
        for b in window.findChildren(QtWidgets.QToolButton):
            if b.defaultAction() and b.defaultAction().text() == text:
                b.click()
                return
        raise RuntimeError("Falta " + text)

    def selected():
        return {
            "current": window._selected_file.name if window._selected_file else "",
            "selected": [
                Path(it.data(QtCore.Qt.UserRole)).name for it in files.selectedItems()
            ],
            "values": {k: s.value() for k, s in sliders.items()},
            "dragging": sliders["sharpen"].isSliderDown(),
            "switching": window._selection_load_timer.isActive(),
            "message": window.statusBar().currentMessage(),
        }

    def row(name):
        return next(
            i
            for i in range(files.count())
            if Path(files.item(i).data(QtCore.Qt.UserRole)).name == name
        )

    for label, sequence, minimum in plan:
        events = []
        exported = False
        for action, arg in sequence:
            if action == "file":
                files.setCurrentRow(row(arg), QtCore.QItemSelectionModel.ClearAndSelect)
            elif action == "add":
                files.item(row(arg)).setSelected(True)
            elif action == "drag":
                sliders["sharpen"].setSliderDown(True)
                sliders["sharpen"].setValue(arg)
            elif action == "release":
                sliders["sharpen"].setSliderDown(False)
            elif action == "values":
                for k, v in arg:
                    sliders[k].setValue(v)
            elif action == "pause":
                start = time.monotonic()
                while (time.monotonic() - start) * 1000 < arg:
                    app.processEvents()
                    time.sleep(0.001)
            elif action == "zoom":
                button(arg)
            elif action == "undo":
                window.action_edit_undo.trigger()
            elif action == "redo":
                window.action_edit_redo.trigger()
            elif action == "export":
                exported = True
                apply.trigger()
            else:
                raise ValueError(action)
            events.append(selected())
        wait(minimum)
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

        state = selected()
        state.update(
            {key: data[label][key] for key in ["queue", "session", "count", "prompts"]}
        )
        state["events"] = events
        state["frame"] = hashlib.sha256(
            window._current_result_display_u8.tobytes()
        ).hexdigest()
        state["size"] = list(window._current_result_display_u8.shape[:2][::-1])
        state["zoom"] = window.viewer_zoom_label.text()
        assert window.image_result_single.grab().save(
            str(target / f"python-{label}-solo.png")
        )
        data[label] = state
        if exported:
            data[label]["report"] = window.batch_output.toPlainText()
        shutil.copyfile(
            root / "01_ORG/01_Muestra.dng.probraw.json",
            target / f"python-{label}-edit.json",
        )
    if replay:
        assert next(issued, None) is None


if __name__ == "__main__":
    run(Path(sys.argv[1]), actions)
