"""Use the reference widgets and their actual controller callbacks."""

import json
import sys
import time
from dataclasses import asdict
from pathlib import Path

from PySide6 import QtCore, QtGui

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from probraw import session
from rust.grupos.referencia import run


def actions(window, root, app, snapshot, click, data):
    target = Path(sys.argv[1])
    app.setCursorFlashTime(0)
    log = []
    capture = window._log_preview

    def log_preview(text, *args, **kwargs):
        log.append(str(text))
        return capture(text, *args, **kwargs)

    window._log_preview = log_preview
    plan = json.loads((root / ".qa-restauracion").read_bytes())
    window._activate_session(root, session.load_session(root))
    window._set_current_directory(root / "01_ORG")
    window.main_tabs.setCurrentIndex(1)
    window.batch_c2pa_timestamp_url.setText("http://127.0.0.1:1/stamp")
    window.right_workflow_tabs.setCurrentIndex(1)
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
    for step in plan:
        label, action = step[:2]
        if action == "select":
            n = next(
                i
                for i in range(files.count())
                if Path(files.item(i).data(QtCore.Qt.UserRole)).name == step[2]
            )
            files.setCurrentRow(n, QtCore.QItemSelectionModel.ClearAndSelect)
        elif action == "export":
            apply.trigger()
        else:
            raise ValueError(action)
        wait(2700 if action == "export" else 1250)
        snapshot(label)
        pixel = window.image_result_single._base_pixmap
        (target / "preview.log").write_text("\n".join(log), encoding="utf-8")
        if pixel is not None:
            assert pixel.save(str(target / (label + ".png")))
        data[label] = {
            "current": Path(window._selected_file).name
            if window._selected_file
            else "",
            "recipe": asdict(window._build_effective_recipe()),
            "prompts": data[label]["prompts"],
            "hint": window.combo_wb_mode.currentText(),
        }


if __name__ == "__main__":
    run(Path(sys.argv[1]), actions)
