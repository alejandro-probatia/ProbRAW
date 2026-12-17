"""Control the reference desktop with one actual RAW selection and persisted geometry."""

import sys
import time
from pathlib import Path

from PySide6 import QtCore, QtGui
from PySide6.QtTest import QTest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from probraw import session, sidecar
from rust.grupos.referencia import run

_wall_clock = sidecar._utc_now_iso


def actions(window, root, app, snapshot, click, data, *, inspect_camera=None):
    assert (root / ".qa-visor").is_file()
    # Only the export worker should consume the sidecar replay timestamps.
    # Initial GUI autosaves have a separate, real clock.
    render_clock = sidecar._utc_now_iso
    sidecar._utc_now_iso = lambda: (
        _wall_clock()
        if QtCore.QThread.currentThread() == app.thread()
        else render_clock()
    )

    def capture(label):
        snapshot(label)
        render = window._render_adjustment_state()
        state = data[label]
        state.update(
            space=window.combo_output_space.currentText().strip(),
            exposure=window.spin_exposure.value(),
            brightness=render["brightness_ev"],
            radius=window._detail_adjustment_state()["radius"],
            geometry=window._output_geometry_adjustment_state(),
            current=window._selected_file.name,
            active=window.main_tabs.currentIndex(),
            report=window.batch_output.toPlainText(),
            path=window.batch_out_dir.text(),
        )

    def ready():
        until = time.monotonic() + 65
        idle_since = None
        while time.monotonic() < until:
            app.processEvents()
            time.sleep(0.015)
            if (
                window._threads
                or window._original_linear is None
                or window._selection_load_timer.isActive()
                or getattr(window, "_preview_prefetch_pending_request", None)
                or getattr(window, "_preview_prefetch_task_active", False)
            ):
                idle_since = None
            elif idle_since is None:
                idle_since = time.monotonic()
            elif time.monotonic() - idle_since >= 2.34:
                return
        raise RuntimeError("La previsualización no terminó en 65 s")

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
    QTest.qWait(960)
    files.setCurrentRow(row)
    ready()
    capture("abierta")
    if inspect_camera:
        inspect_camera("calibracion", ready)
    window.batch_c2pa_timestamp_url.setText("http://127.0.0.1:1/stamp")
    item = next(
        v
        for v in window.findChildren(QtGui.QAction)
        if v.text() == "Aplicar ajustes a selección"
    )
    assert item.shortcut() == QtGui.QKeySequence("Ctrl+R")
    item.trigger()
    ready()
    capture("revelada")
    window.right_workflow_tabs.setCurrentIndex(2)
    capture("nitidez")
    window.main_tabs.setCurrentIndex(2)
    capture("cola")
    window.main_tabs.setCurrentIndex(1)
    window.right_workflow_tabs.setCurrentIndex(3)
    files.itemDoubleClicked.emit(files.item(row))
    ready()
    capture("reabrir")
    if inspect_camera:
        inspect_camera("recuperada", ready)


if __name__ == "__main__":
    run(Path(sys.argv[1]), actions)
