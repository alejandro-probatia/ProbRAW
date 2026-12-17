"""Replay in the offscreen Python reference. Move only synthetic, newly created directories."""

import json
import sys
import time
from pathlib import Path

from PySide6 import QtCore, QtGui
from PySide6.QtTest import QTest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from probraw import session
from rust.grupos.referencia import run


def actions(window, root, app, snapshot, _click, data):
    assert app.platformName() == "offscreen"
    window.hide()
    window.setAttribute(QtCore.Qt.WA_DontShowOnScreen, False)
    window.show()
    window.activateWindow()
    app.processEvents()
    target = Path(sys.argv[1])
    plan = json.loads((root / ".qa-rutas").read_bytes())
    window._activate_session(root, session.load_session(root))
    window.main_tabs.setCurrentIndex(1)
    window.batch_c2pa_timestamp_url.setText("http://127.0.0.1:1/stamp")
    files = window.file_list
    apply = next(
        a
        for a in window.findChildren(QtGui.QAction)
        if a.text() == "Aplicar ajustes a selección"
    )
    assert apply.shortcut() == QtGui.QKeySequence("Ctrl+R")
    observed = []
    apply.triggered.connect(lambda: observed.append(True))

    def idle():
        start = time.monotonic()
        while time.monotonic() - start < 80:
            app.processEvents()
            time.sleep(0.012)
            if time.monotonic() - start > 0.65 and not (
                window._threads
                or window._selection_load_timer.isActive()
                or getattr(window, "_preview_prefetch_pending_request", None)
                or getattr(window, "_preview_prefetch_task_active", False)
            ):
                return
        raise RuntimeError("Lectura pendiente")

    def relative(value):
        return Path(value).relative_to(root).as_posix() if value else ""

    idle()
    for s in plan:
        label, action = s["name"], s["action"]
        source = root / s["old"]
        window._set_current_directory(source)
        window.activateWindow()
        files.setFocus()
        idle()
        count = files.count()
        assert count > 0, (s, source)
        if action == "multi":
            files.setCurrentRow(0, QtCore.QItemSelectionModel.ClearAndSelect)
            files.item(1).setSelected(True)
            idle()
        if s["move"]:
            dest = root / s["dest"]
            assert (
                not dest.exists()
                and source.resolve().is_relative_to(root)
                and dest.resolve().is_relative_to(root)
            )
            source.rename(dest)
        old = len(observed)
        if action == "reload":
            window._set_current_directory(source)
        elif action not in ("multi", "none"):
            files.setCurrentRow(0, QtCore.QItemSelectionModel.ClearAndSelect)
        waiting = window._selection_load_timer.isActive()
        if action == "reading":
            window._selection_load_timer.stop()
            window._on_load_selected()
        during = action == "reading" and bool(window._threads)
        keyboard = 0
        if action in ("multi", "quick", "none", "again", "reading"):
            if action == "again":
                idle()
            QTest.keyClick(files, QtCore.Qt.Key_R, QtCore.Qt.ControlModifier)
            keyboard = len(observed) - old
            if not keyboard and action != "reading":
                apply.trigger()
        idle()
        snapshot(label)
        item = files.currentItem()
        out = {
            "active": relative(window._selected_file),
            "selected": relative(item.data(QtCore.Qt.UserRole))
            if item and item.isSelected()
            else "",
            "paths": [
                relative(files.item(i).data(QtCore.Qt.UserRole))
                for i in range(files.count())
            ],
            "folder": relative(window._current_dir),
            "count": count,
            "key": keyboard,
            "triggered": len(observed) - old,
            "read": during,
            "waiting": waiting,
            "queue": window.queue_table.rowCount(),
            "prompts": data[label]["prompts"],
        }
        out["report"] = window.batch_output.toPlainText()
        out["focused"] = window.isActiveWindow()
        data[label] = out
        pixel = window.image_result_single._base_pixmap
        if pixel is not None and window._selected_file:
            assert pixel.save(str(target / (label + ".png")))


if __name__ == "__main__":
    run(Path(sys.argv[1]), actions)
