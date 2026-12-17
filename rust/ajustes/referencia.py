"""Drive the reference panels using the actual buttons and the profile combo box."""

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
    plan = json.loads((root / ".qa-ajustes").read_bytes())
    target = Path(sys.argv[1])
    replay = root / ".qa-clock"
    if replay.is_file():
        from probraw import sidecar

        instants = json.loads(replay.read_bytes())
        session._utc_now_iso = lambda: instants["origen"]["session"]
        from probraw.ui.window import batch

        render_clock = sidecar._utc_now_iso
        batch_writer = batch.write_raw_sidecar

        def write_rendered(*args, **kwargs):
            # Two pending slider persists may run before batch development.
            # Only the two output sidecars consume export timestamps.
            assert kwargs.get("output_tiff") is not None
            before = sidecar._utc_now_iso
            sidecar._utc_now_iso = render_clock
            try:
                return batch_writer(*args, **kwargs)
            finally:
                sidecar._utc_now_iso = before

        batch.write_raw_sidecar = write_rendered
    window._activate_session(root, session.load_session(root))
    window._set_current_directory(root / "01_ORG")
    window.main_tabs.setCurrentIndex(1)
    window.batch_c2pa_timestamp_url.setText("http://127.0.0.1:1/stamp")
    files = window.file_list

    def row(name):
        return next(
            i
            for i in range(files.count())
            if Path(files.item(i).data(QtCore.Qt.UserRole)).name == name
        )

    def wait(ms):
        start = time.monotonic()
        idle_since = None
        while time.monotonic() - start < 65:
            app.processEvents()
            time.sleep(0.012)
            if (
                window._threads
                or window._selection_load_timer.isActive()
                or getattr(window, "_preview_prefetch_pending_request", None)
                or getattr(window, "_preview_prefetch_task_active", False)
            ):
                idle_since = None
                continue
            idle_since = idle_since or time.monotonic()
            if (time.monotonic() - start) * 1000 >= ms and (
                ms < 2600 or time.monotonic() - idle_since >= 2.34
            ):
                return
        raise RuntimeError("Queda una tarea en curso")

    apply_key = next(
        a
        for a in window.findChildren(QtGui.QAction)
        if a.text() == "Aplicar ajustes a selección"
    )
    assert apply_key.shortcut() == QtGui.QKeySequence("Ctrl+R")
    wait(690)
    for label, tab, action, arg in plan:
        if replay.is_file():
            step = instants[label]
            session._utc_now_iso = lambda stamp=step["session"]: stamp
            if "profile" in step:
                window._profile_timestamp = lambda stamp=step["profile"]: stamp
            if "edits" in step:
                times = iter(step["edits"])
                sidecar._utc_now_iso = lambda times=times, stamp=step["edits"][-1]: (
                    next(times, stamp)
                )
            else:
                sidecar._utc_now_iso = lambda stamp=step["session"]: stamp
        category = ["", "color_contrast", "detail", "raw_export"][tab]
        combo = getattr(window, category + "_profile_combo")
        name = getattr(window, category + "_profile_name_edit")
        summary = getattr(window, category + "_profile_status_label")
        window.right_workflow_tabs.setCurrentIndex(tab)
        wait(180)
        page = window.right_workflow_tabs.widget(tab)
        if isinstance(page, QtWidgets.QScrollArea):
            scroll = page.verticalScrollBar()
            scroll.setValue(scroll.maximum())
        if action == -1:
            files.setCurrentRow(row(arg))
        elif action == -2:
            assert combo.count() > int(arg)
            combo.setCurrentIndex(int(arg))
        elif action == -3:
            apply_key.trigger()
        elif action == -4:
            window.main_tabs.setCurrentIndex(2)
        else:
            assert 0 <= action < 5
            text = [
                "Guardar",
                "Aplicar a controles",
                "Aplicar a seleccion",
                "Copiar de imagen",
                "Pegar a imagen",
            ][action]
            if action == 0:
                name.setText(arg)
            if action == 2 and arg:
                files.item(row(arg)).setSelected(True)
            next(
                b
                for b in combo.parentWidget().findChildren(QtWidgets.QPushButton)
                if b.text() == text
            ).click()
        wait(2600 if action in [-1, -3] else 280 if action in [0, 3] else 1250)
        assert window._original_linear is not None
        snapshot(label)
        data[label].update(
            options=[
                [combo.itemData(i) or "", combo.itemText(i)]
                for i in range(combo.count())
            ],
            selected=combo.currentData() or "",
            title=name.text(),
            summaryProfile=summary.text(),
            current=window._selected_file.name,
            exposure=window.slider_brightness.value(),
            radius=window.slider_radius.value(),
            suppress=window._raw_export_recipe_from_current_controls().false_color_suppression_steps,
            report=window.batch_output.toPlainText(),
        )
        for path in [
            "00_configuraciones/session.json",
            "01_ORG/01_Muestra.dng.probraw.json",
            "01_ORG/01_Otra.dng.probraw.json",
        ]:
            shutil.copyfile(
                root / path, target / ("python-" + label + "-" + Path(path).name)
            )


if __name__ == "__main__":
    run(Path(sys.argv[1]), actions)
