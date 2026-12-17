"""Run file navigation and direct development in an isolated reference session."""

import sys
import time
from pathlib import Path

from PySide6 import QtCore, QtGui
from PySide6.QtTest import QTest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from probraw import session, sidecar
from rust.grupos.referencia import run

_wall_clock = sidecar._utc_now_iso


def actions(window, root, app, snapshot, click, data):
    assert (root / ".qa-folders").is_file()
    render_clock = sidecar._utc_now_iso
    sidecar._utc_now_iso = lambda: (
        _wall_clock()
        if QtCore.QThread.currentThread() == app.thread()
        else render_clock()
    )
    reverse = (root / ".qa-inversa").exists()
    files = window.file_list

    def name(item):
        return Path(item.data(QtCore.Qt.UserRole)).name

    def capture(label):
        out = Path(sys.argv[1])
        # Only the independent control run reuses a measured duration.
        # Both real clocks and both original frames are preserved.
        if out.name == "control":
            observed = (out.parent / f"rust-{label}-ms.txt").read_text(encoding="utf-8")
            value = observed.removesuffix(" ms").rsplit(" ", 1)[-1]
            if value.isdecimal() and window._interactive_preview_last_ms is not None:
                window._interactive_preview_last_ms = float(value)
                window._update_interactive_preview_time_label()
        snapshot(label)
        (out / f"python-{label}-ms.txt").write_text(
            window._interactive_preview_time_label.text(), encoding="utf-8"
        )
        data[label].update(
            folder=window.current_dir_label.text(),
            active=window.main_tabs.currentIndex(),
            input=window.batch_input_dir.text(),
            target=window.batch_out_dir.text(),
            report=window.batch_output.toPlainText(),
            files=[name(files.item(i)) for i in range(files.count())],
            group=[name(item) for item in files.selectedItems()],
            row=files.currentRow(),
            selected=window.selected_file_label.text(),
            current=str(window._selected_file or ""),
        )

    def idle():
        since = None
        start = time.monotonic()
        while time.monotonic() - start < 65:
            app.processEvents()
            time.sleep(0.015)
            if (
                window._threads
                or window._selection_load_timer.isActive()
                or getattr(window, "_preview_prefetch_pending_request", None)
                or getattr(window, "_preview_prefetch_task_active", False)
            ):
                since = None
            elif since is None:
                since = time.monotonic()
            elif time.monotonic() - since >= 2.4:
                return
        raise RuntimeError("Queda una tarea en curso")

    def enter(path):
        idx = window._dir_model.index(str(root / path))
        assert idx.isValid()
        window.dir_tree.setCurrentIndex(idx)
        window.dir_tree.clicked.emit(idx)
        QTest.qWait(960)

    apply = next(
        v
        for v in window.findChildren(QtGui.QAction)
        if v.text() == "Aplicar ajustes a selección"
    )
    assert apply.shortcut() == QtGui.QKeySequence("Ctrl+R")
    window._activate_session(root, session.load_session(root))
    window._set_current_directory(root / "01_ORG")
    window.batch_c2pa_timestamp_url.setText("http://127.0.0.1:1/stamp")
    window.main_tabs.setCurrentIndex(1)
    window.right_workflow_tabs.setCurrentIndex(3)
    QTest.qWait(960)
    files.setCurrentRow(0)
    idle()
    capture("abierta")
    click("Actualizar")
    QTest.qWait(960)
    capture("unidades")
    click("Recargar")
    QTest.qWait(960)
    capture("recarga")
    enter("vacia")
    capture("vacia")
    apply.trigger()
    idle()
    capture("sinseleccion")
    enter("01_ORG/otras")
    capture("subcarpeta")
    if reverse:
        original = root / "01_ORG/otras/04.png"
        moved = original.with_suffix(".temporal")
        assert original.is_file() and not moved.exists() and files.count() == 1
        original.rename(moved)
        try:
            files.setCurrentRow(0)
            idle()
            capture("retirada")
        finally:
            moved.rename(original)
        click("Recargar")
        QTest.qWait(1200)
        capture("repuesta")
    enter(".")
    idle()
    capture("raiz")
    enter("01_ORG")
    idle()
    capture("retorno")
    files.setCurrentRow(0)
    idle()
    capture("reabierta")
    enter("01_ORG")
    capture("misma")
    files.setCurrentRow(2 if reverse else 0)
    idle()
    files.setCurrentRow(0 if reverse else 2, QtCore.QItemSelectionModel.Select)
    idle()
    capture("grupo")
    apply.trigger()
    idle()
    capture("revelada")
    window.main_tabs.setCurrentIndex(2)
    capture("cola")


if __name__ == "__main__":
    run(Path(sys.argv[1]), actions)
