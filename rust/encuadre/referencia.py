"""Use the reference widgets and their actual controller callbacks."""

import hashlib
import json
import shutil
import sys
import time
from pathlib import Path

import numpy as np
from PySide6 import QtCore, QtGui, QtWidgets

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from probraw import session
from rust.grupos.referencia import run


def actions(window, root, app, snapshot, click, data):
    target = Path(sys.argv[1])
    app.setCursorFlashTime(0)
    replay = (root / ".qa-detail-time").is_file()
    if replay:
        from datetime import datetime

        from probraw.provenance import probraw_proof

        issued = iter(json.loads((root / ".qa-detail-time").read_bytes()))

        class ReferenceClock:
            @staticmethod
            def now(tz):
                return datetime.fromisoformat(next(issued)).astimezone(tz)

        probraw_proof.datetime = ReferenceClock
    plan = json.loads((root / ".qa-detail").read_bytes())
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
    precision = window.check_precision_detail_preview
    page = next(
        s
        for s in window.right_workflow_tabs.widget(2).findChildren(
            QtWidgets.QScrollArea
        )
        if s.isAncestorOf(sliders["sharpen"])
    )

    def combo(box):
        return [
            box.currentText(),
            box.isEnabled(),
            box.toolTip(),
            [box.itemText(i) for i in range(box.count())],
        ]

    info = next(
        b
        for b in page.findChildren(QtWidgets.QToolButton)
        if b.toolTip().startswith("Los filtros reales")
    )
    reset = next(
        b
        for b in page.findChildren(QtWidgets.QPushButton)
        if b.text() == "Restablecer nitidez"
    )
    scroll = page.verticalScrollBar()
    single = window.image_result_single
    before = window.image_original_compare
    after = window.image_result_compare

    def button(text):
        for b in window.findChildren(QtWidgets.QToolButton):
            if b.defaultAction() and b.defaultAction().text() == text:
                b.click()
                return
        raise RuntimeError("Falta " + text)

    def mouse(v, t, p):
        e = QtGui.QMouseEvent(
            t,
            p,
            v.mapToGlobal(p),
            Qt.NoButton if t == Event.MouseMove else Qt.LeftButton,
            Qt.NoButton if t == Event.MouseButtonRelease else Qt.LeftButton,
            Qt.NoModifier,
        )
        app.sendEvent(v, e)

    def drag(v, delta, release=True):
        p = QtCore.QPoint(v.width() // 2, v.height() // 2)
        mouse(v, Event.MouseButtonPress, p)
        mouse(v, Event.MouseMove, p + QtCore.QPoint(*delta))
        if release:
            mouse(v, Event.MouseButtonRelease, p + QtCore.QPoint(*delta))

    def wheel(panel, delta):
        p = QtCore.QPoint(96, 102)
        e = QtGui.QWheelEvent(
            p,
            panel.mapToGlobal(p),
            QtCore.QPoint(),
            QtCore.QPoint(0, delta),
            Qt.NoButton,
            Qt.NoModifier,
            Qt.NoScrollPhase,
            False,
        )
        app.sendEvent(panel, e)

    Qt = QtCore.Qt
    Event = QtCore.QEvent
    for label, action, arg in plan:
        panel = after if window.chk_compare.isChecked() else single
        if action in ("button", "full"):
            button(arg)
        if action in ("pan", "leftpan"):
            drag(before if action == "leftpan" else panel, (-63, 37))
        if action in ("wheel", "leftwheel"):
            wheel(before if action == "leftwheel" else panel, arg)
        if action == "compare":
            window.chk_compare.trigger()
        if action == "file":
            i = next(
                i
                for i in range(files.count())
                if Path(files.item(i).data(QtCore.Qt.UserRole)).name == arg
            )
            files.setCurrentRow(i, QtCore.QItemSelectionModel.ClearAndSelect)
        if action == "precision":
            precision.click()
        if action == "drag":
            sliders["sharpen"].setSliderDown(True)
            sliders["sharpen"].setValue(arg)
        if action == "release":
            sliders["sharpen"].setSliderDown(False)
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
        if action == "undo":
            window.action_edit_undo.trigger()
        if action == "redo":
            window.action_edit_redo.trigger()
        if action == "export":
            apply.trigger()
        wait(
            arg
            if action == "wait"
            else (
                2500
                if action == "full"
                else 2700
                if action in ("file", "export")
                else 680
            )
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
            "precision": [
                precision.isChecked(),
                precision.isEnabled(),
                precision.toolTip(),
                window._settings.value(
                    "preview/precision_detail_1to1", False, type=bool
                ),
            ],
            "dragging": sliders["sharpen"].isSliderDown(),
            "recipe": [
                combo(window.combo_recipe_denoise),
                combo(window.combo_recipe_sharpen),
                info.toolTip(),
            ],
            "scroll": [scroll.value(), scroll.maximum()],
            "current": window._selected_file.name,
            "size": list(window._current_result_display_u8.shape[:2][::-1]),
            "zoom": window.viewer_zoom_label.text(),
            "prompts": data[label]["prompts"],
        }

        def record(side, panel, name=label, state=data[label]):
            _, rect, scale, _, _ = panel._display_geometry()

            def micro(f):
                return (
                    int(np.floor(f * 1e6 + 0.5))
                    if f >= 0
                    else int(np.ceil(f * 1e6 - 0.5))
                )

            state[side] = {
                "size": [panel.width(), panel.height()],
                "scale": micro(scale),
                "cursor": panel.cursor().shape().value,
                "rect": [
                    micro(n) for n in (rect.x(), rect.y(), rect.width(), rect.height())
                ],
            }
            assert panel.grab().save(str(target / f"python-{name}-{side}.png"))

        if window.chk_compare.isChecked():
            record("antes", before)
            record("despues", after)
        else:
            record("solo", single)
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
