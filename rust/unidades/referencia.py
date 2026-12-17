"""Real beta tree, refresh button and root selector in a temporary directory."""

import os
import sys
import time
from pathlib import Path

from PySide6 import QtCore, QtWidgets
from PySide6.QtTest import QTest

RUST = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RUST / "desktop/tests"), str(RUST)]
from layout import WaitForWorker
from panel_mtf import referencia as beta


def actions(window, root, app, report):
    assert app.platformName() == "offscreen" and (root / ".qa-unidades").exists()
    workers = WaitForWorker(app)
    app.installEventFilter(workers)
    QtWidgets.QApplication.setActiveWindow(window)
    window.main_tabs.setCurrentIndex(1)
    left = window.left_tabs
    left.setCurrentIndex(0)
    page = left.widget(0)
    tree, drives, folder = (
        window.dir_tree,
        window.storage_root_combo,
        window.current_dir_label,
    )
    fs = window._dir_model
    refresh = next(
        b for b in page.findChildren(QtWidgets.QPushButton) if b.text() == "Actualizar"
    )
    clicks = []
    refresh.clicked.connect(lambda: clicks.append(1))
    origin = root / "Originales"
    window._set_current_directory(origin)
    window.file_list.setCurrentRow(0)
    deadline = time.monotonic() + 45
    QTest.qWait(250)
    while (
        window._threads
        or window._selection_load_timer.isActive()
        or window._current_result_display_u8 is None
    ):
        assert time.monotonic() < deadline
        QTest.qWait(30)
    selected = window.file_list.currentItem()
    assert selected

    def child(parent, name):
        for i in range(fs.rowCount(parent)):
            idx = fs.index(i, 0, parent)
            if fs.fileName(idx) == name:
                return idx
        return QtCore.QModelIndex()

    def names(parent):
        return sorted(
            fs.fileName(fs.index(i, 0, parent))
            for i in range(fs.rowCount(parent))
            if fs.fileName(fs.index(i, 0, parent))
            in {
                "Antes",
                "Retirar",
                "Después",
                "Nueva ñ",
                "Originales",
                "Otra",
                "Anterior",
            }
        )

    def capture():
        index = tree.rootIndex()
        current = child(index, "Originales")
        other = child(index, "Otra")
        assert index.isValid() and current.isValid() and other.isValid()
        return {
            "root": names(index),
            "child": names(current),
            "other": names(other),
            "expanded": tree.isExpanded(current),
            "otherExpanded": tree.isExpanded(other),
            "selection": tree.currentIndex() == current
            and tree.selectionModel().isSelected(current),
            "photo": window.file_list.currentItem() == selected
            and window._current_result_display_u8 is not None,
            "folder": window._current_dir == origin,
            "drives": drives.count(),
        }

    for name in ("Originales", "Otra"):
        tree.expand(child(tree.rootIndex(), name))
    QTest.qWait(400)
    states = {"initial": capture()}
    for base in (root, origin):
        (base / "Nueva ñ").mkdir()
        (base / "Antes").rename(base / "Después")
        (base / "Retirar").rmdir()
    QTest.qWait(180)
    states["pending"] = capture()
    QTest.mouseClick(refresh, QtCore.Qt.LeftButton)
    QTest.qWait(540)
    states["mouse"] = capture()
    for base in (root, origin):
        (base / "Después").rename(base / "Antes")
        (base / "Nueva ñ").rmdir()
    drives.setFocus(QtCore.Qt.TabFocusReason)
    QTest.keyClick(drives, QtCore.Qt.Key_Tab)
    assert refresh.hasFocus()
    QTest.keyClick(refresh, QtCore.Qt.Key_Space)
    QTest.qWait(540)
    states["keyboard"] = capture()
    for _ in range(8):
        QTest.mouseClick(refresh, QtCore.Qt.LeftButton)
    QTest.qWait(540)
    states["repeat"] = capture()
    report.update(tree=states, clicks=len(clicks), sizes=[])

    def rect(w):
        p = w.mapTo(window, QtCore.QPoint())
        return [p.x(), p.y(), w.width(), w.height()]

    def measure(n):
        QTest.qWait(180)
        points = 0
        for widget in (drives, refresh):
            for x in (3, widget.width() // 2, widget.width() - 4):
                for y in (3, widget.height() // 2, widget.height() - 4):
                    at = window.childAt(widget.mapTo(window, QtCore.QPoint(x, y)))
                    if at == widget or widget.isAncestorOf(at):
                        points += 1
        report["sizes"].append(
            {
                "window": window.width(),
                "page": rect(page),
                "tree": rect(tree),
                "drives": rect(drives),
                "refresh": rect(refresh),
                "folder": rect(folder),
                "needed": refresh.sizeHint().width(),
                "rootTip": drives.toolTip() == drives.currentText(),
                "heading": page.title(),
                "headingWidth": page.fontMetrics().horizontalAdvance(page.title()),
                "fullName": page.accessibleName() == "Explorador de unidades y carpetas"
                and page.toolTip() == page.accessibleName(),
                "hits": points,
                "index": n,
            }
        )

    for n in (1800, 1440, 1366, 1280, 1100, 1024):
        window.resize(n, 900)
        measure(n)
    window.resize(1800, 900)
    split = window.raw_splitter
    for n in (215, 235, 260, 280, 300, 320, 340, 450, 620, 280):
        split.setSizes([n, split.width() - n - 370, 370])
        measure(n)
    with QtCore.QSignalBlocker(drives):
        drives.setItemText(drives.currentIndex(), "Unidad de prueba")
        folder.setText(
            QtCore.QDir.toNativeSeparators(
                "Unidad de prueba/Proyecto de fotografía/Originales"
            )
        )
    for n in (215, 280, 450):
        split.setSizes([n, split.width() - n - 370, 370])
        QTest.qWait(180)
        assert page.grab().save(str(Path(sys.argv[1]) / f"panel-{n}.png"))
    assert not window._threads and not workers.timed_out


if __name__ == "__main__":
    if not __debug__ or os.environ.get("QT_QPA_PLATFORM") != "offscreen":
        raise SystemExit("Requiere pantalla virtual y aserciones")
    beta.actions = actions
    beta.run(Path(sys.argv[1]))
