"""Reproduce en la beta las mismas coordenadas de origen para la comparación."""

import json
import sys
import time
from pathlib import Path

from PySide6 import QtCore, QtGui
from PySide6.QtTest import QTest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from probraw import session
from rust.grupos.referencia import run


def actions(window, root, app, snapshot, click, data):
    def ready(delay):
        start = time.monotonic()
        since = None
        while time.monotonic() - start < 70:
            app.processEvents()
            time.sleep(0.012)
            if (
                window._threads
                or window._original_linear is None
                or window._selection_load_timer.isActive()
                or getattr(window, "_preview_prefetch_pending_request", None)
                or getattr(window, "_preview_prefetch_task_active", False)
            ):
                since = None
            elif since is None:
                since = time.monotonic()
            elif time.monotonic() - since >= delay:
                return
        raise RuntimeError("Tiempo agotado")

    window._activate_session(root, session.load_session(root))
    window._set_current_directory(root / "01_ORG")
    window.main_tabs.setCurrentIndex(1)
    window.right_workflow_tabs.setCurrentIndex(3)
    files = window.file_list
    row = next(
        i
        for i in range(files.count())
        if Path(files.item(i).data(QtCore.Qt.UserRole)).name == "01_Muestra.dng"
    )
    QTest.qWait(950)
    files.setCurrentRow(row)
    ready(2.34)
    window.batch_c2pa_timestamp_url.setText("http://127.0.0.1:1/stamp")
    apply = next(
        v
        for v in window.findChildren(QtGui.QAction)
        if v.text() == "Aplicar ajustes a selección"
    )
    assert apply.shortcut() == QtGui.QKeySequence("Ctrl+R")
    for step in json.loads((root / ".recortes").read_bytes()):
        op = step["op"]
        if op == "click":
            {
                4: window._viewer_zoom_100,
                5: window._viewer_fit,
                7: window._viewer_rotate_right,
            }[step["id"]]()
        elif op == "crop":
            x, y, u, v = step["points"]
            window._on_image_crop_selected(min(x, u), min(y, v), abs(x - u), abs(y - v))
        elif op == "undo":
            window._edit_undo()
        elif op == "redo":
            window._edit_redo()
        else:
            assert op == "export"
            apply.trigger()
        ready(2.35 if op == "export" else 1.0)
        state = {
            "geometry": window._output_geometry_adjustment_state(),
            "image": list(window._image_crop_reference_size() or []),
            "file": window._selected_file.name,
        }
        if op == "export":
            state["report"] = window.batch_output.toPlainText()
        data[step["key"]] = state


if __name__ == "__main__":
    run(Path(sys.argv[1]), actions)
