"""Run the original PySide window with the same isolated directories."""

import sys
import time
from pathlib import Path

from PySide6 import QtCore, QtWidgets
from PySide6.QtTest import QTest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from panel_mtf import referencia as beta

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "desktop/tests"))
from layout import WaitForWorker


def actions(window, root, app, report):
    # Use the same lifetime guard as the other direct comparisons. A
    # deferred delete can arrive while the beta worker is still returning.
    workers = WaitForWorker(app)
    app.installEventFilter(workers)
    window.main_tabs.setCurrentIndex(1)
    window.left_tabs.setCurrentIndex(0)
    window.activateWindow()
    QTest.qWait(180)
    for n in (0, 499, 500, 501, 533):
        start = time.monotonic()
        window._set_current_directory(root / str(n))
        ms = round((time.monotonic() - start) * 1000)
        files = window.file_list
        items = []
        for i in range(files.count()):
            tile = files.item(i)
            path = tile.data(QtCore.Qt.UserRole)
            items.append(Path(path).name if path else tile.text())
        report[str(n)] = {"items": items, "ms": ms}
    window.thumbnail_size_slider.setValue(132)
    window._set_current_directory(root / "499")
    QTest.qWait(750)
    bar = files.horizontalScrollBar()
    bar.setValue(bar.maximum() // 2)
    QTest.qWait(600)

    def middle():
        x = files.viewport().width() // 2
        for i in range(files.count()):
            if files.visualItemRect(files.item(i)).right() >= x:
                return i
        return -1

    pos = {"before": middle()}
    window.thumbnail_size_slider.setValue(220)
    QTest.qWait(850)
    pos.update(after=middle(), offset=bar.value())
    window._set_current_directory(root / "500")
    QTest.qWait(850)
    report["position"] = dict(pos, new=bar.value())
    window._set_current_directory(root / "Otra")
    window.thumbnail_size_slider.setValue(132)
    QTest.qWait(850)
    report["geometry"] = []
    page = window.left_tabs.widget(0)

    def rect(widget):
        pos = widget.mapTo(window, QtCore.QPoint())
        return [pos.x(), pos.y(), widget.width(), widget.height()]

    refresh = next(
        b for b in page.findChildren(QtWidgets.QPushButton) if b.text() == "Actualizar"
    )
    for size in (1800, 1440, 1366, 1280, 1100, 1024):
        window.resize(size, 900)
        QTest.qWait(180)
        report["geometry"].append(
            {
                "width": window.width(),
                "page": rect(page),
                "drives": rect(window.storage_root_combo),
                "tree": rect(window.dir_tree),
                "folder": rect(window.current_dir_label),
                "refresh": rect(refresh),
            }
        )
    stop = time.monotonic() + 60
    while window._threads and time.monotonic() < stop:
        QTest.qWait(50)
    assert not window._threads and not workers.timed_out


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Sin -O")
    beta.actions = actions
    beta.run(Path(sys.argv[1]))
