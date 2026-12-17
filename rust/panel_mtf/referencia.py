"""Exercise the reference's real sharpness controls with isolated Qt events."""

import json
import os
import shutil
import sys
import time
from pathlib import Path

import numpy as np
from PySide6 import QtCore, QtGui, QtWidgets
from PySide6.QtTest import QTest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from probraw import gui, session
from probraw.i18n import install_translator, resolve_language


def actions(window, root, app, data):
    target = Path(sys.argv[1])
    import probraw.ui.window.mtf as reference

    original = reference.analyze_slanted_edge_mtf
    analysis = {}

    def observed(image, *a, **kw):
        analysis.update(
            shape=list(image.shape),
            low=float(np.min(image)),
            high=float(np.max(image)),
            left=float(np.mean(image[:, 0])),
            right=float(np.mean(image[:, -1])),
        )
        return original(image, *a, **kw)

    reference.analyze_slanted_edge_mtf = observed
    if (root / ".qa-sync").is_file():
        os.environ["PROBRAW_SYNC_MTF"] = "1"
    app.setCursorFlashTime(0)
    window.resize(1440, 960)
    window._activate_session(root, session.load_session(root))
    window._set_current_directory(root / "01_ORG")
    window.main_tabs.setCurrentIndex(1)
    window.right_workflow_tabs.setCurrentIndex(2)
    files = window.file_list

    def wait(delay=0.56):
        start = time.monotonic()
        while time.monotonic() - start < 65:
            app.processEvents()
            time.sleep(0.008)
            if (
                time.monotonic() - start > delay
                and not window._threads
                and not window._selection_load_timer.isActive()
                and not getattr(window, "_preview_prefetch_pending_request", None)
                and not getattr(window, "_preview_prefetch_task_active", False)
            ):
                return
        raise TimeoutError("Vista pendiente")

    graph = window.mtf_graph_tabs
    split = window.raw_splitter
    right = window.right_workflow_tabs
    table = window.mtf_metrics_table
    titles = [
        "Seleccionar borde",
        "Actualizar",
        "Nitidez automática",
        "Ampliar",
        "Copiar datos",
        "Exportar CSV",
        "Limpiar",
    ]
    buttons = [
        next(
            b
            for b in right.currentWidget().findChildren(QtWidgets.QPushButton)
            if b.text() == name
        )
        for name in titles
    ]
    hits = []
    for b in buttons:
        b.clicked.connect(lambda: hits.append(True))

    def rect(w):
        p = w.mapTo(window, QtCore.QPoint())
        return [p.x(), p.y(), w.width(), w.height()]

    def click(cmd):
        path = cmd.get("path", "")
        dialog = {}
        messages = []
        failed = []
        start = time.monotonic()

        def answer():
            widget = app.activeModalWidget()
            if widget is None:
                return
            if time.monotonic() - start > 12.5:
                failed.append("timeout")
                widget.close()
            elif isinstance(widget, QtWidgets.QMessageBox):
                messages.append([widget.windowTitle(), widget.text()])
                btn = widget.button(
                    QtWidgets.QMessageBox.Yes
                    if cmd.get("confirm")
                    else QtWidgets.QMessageBox.No
                )
                if btn is None:
                    widget.accept()
                else:
                    btn.click()
            elif isinstance(widget, QtWidgets.QFileDialog) and dialog:
                if messages and not cmd.get("confirm"):
                    widget.reject()
            elif isinstance(widget, QtWidgets.QFileDialog) and not dialog:
                dialog.update(
                    title=widget.windowTitle(),
                    proposed=widget.selectedFiles()[0],
                    filter=widget.selectedNameFilter(),
                )
                if not path:
                    widget.reject()
                    return
                assert not Path(path).is_absolute() and ".." not in path
                line = widget.findChild(QtWidgets.QLineEdit, "fileNameEdit")
                if line is None:
                    failed.append("dialog")
                    widget.reject()
                    return
                line.setText((root / path).as_posix())
                QtCore.QTimer.singleShot(0, widget.accept)

            else:
                tabs = widget.findChild(QtWidgets.QTabWidget)
                dialog.update(
                    title=widget.windowTitle(),
                    tabs=[]
                    if tabs is None
                    else [tabs.tabText(i) for i in range(tabs.count())],
                )
                widget.close()

        timer = QtCore.QTimer()
        timer.timeout.connect(answer)
        timer.start(4)
        before = len(hits)
        button = buttons[cmd["button"]]
        QTest.mouseClick(button, QtCore.Qt.LeftButton)
        wait(1.25 if cmd.get("immediate") else 0.32)
        timer.stop()
        assert not failed, (failed, cmd)
        if cmd["button"] == 4:
            (target / ("python-" + cmd["label"] + ".txt")).write_bytes(
                app.clipboard().text().encode()
            )
        if path and (root / path).is_file():
            shutil.copyfile(root / path, target / ("python-" + cmd["label"] + ".bin"))
        return len(hits) - before, dialog, messages

    def choose(name):
        row = next(
            i
            for i in range(files.count())
            if Path(files.item(i).data(QtCore.Qt.UserRole)).name == name
        )
        files.setCurrentRow(row, QtCore.QItemSelectionModel.ClearAndSelect)

    wait()
    for cmd in json.loads((root / ".qa-mtf").read_bytes()):
        label = cmd["label"]
        if "photo" in cmd:
            choose(cmd["photo"])
        if "width" in cmd:
            window.resize(1800, 1020)
            app.processEvents()
            w = cmd["width"]
            split.setSizes([260, split.width() - 260 - w - 2 * split.handleWidth(), w])
        if "tab" in cmd:
            graph.setCurrentIndex(cmd["tab"])
        if "pitch" in cmd:
            window.spin_mtf_pixel_pitch_um.setValue(cmd["pitch"])
        for k, v in sorted(cmd.get("edit", {}).items()):
            getattr(window, "slider_" + k).setValue(v)
        if cmd.get("actual"):
            window._viewer_zoom_100()
        if not cmd.get("immediate"):
            wait(1 if "photo" in cmd else 0.24)
        if cmd.get("drag"):
            panel = window.image_result_single
            mid = QtCore.QPoint(panel.width() // 2, panel.height() // 2)
            a = mid - QtCore.QPoint(50, 50)
            b = mid + QtCore.QPoint(49, 49)
            QTest.mousePress(panel, QtCore.Qt.LeftButton, pos=a)
            QTest.mouseMove(panel, b)
            QTest.mouseRelease(panel, QtCore.Qt.LeftButton, pos=b)
            wait(1.2)
        count, dialog, messages = click(cmd) if "button" in cmd else (0, {}, [])
        levels = [
            [
                w.width(),
                w.height(),
                w.minimumSizeHint().width(),
                w.minimumSizeHint().height(),
            ]
            for w in (
                window,
                window.main_tabs,
                split,
                right,
                right.currentWidget(),
                graph,
            )
        ]
        data[label] = {
            "buttons": [
                {
                    "text": b.text(),
                    "rect": rect(b),
                    "hint": b.sizeHint().width(),
                    "ink": b.fontMetrics().horizontalAdvance(b.text())
                    + (0 if b.icon().isNull() else b.iconSize().width() + 4),
                    "visible": b.isVisible(),
                    "enabled": b.isEnabled(),
                    "checked": b.isChecked(),
                    "full": b.visibleRegion().contains(b.rect()),
                }
                for b in buttons
            ],
            "graph": rect(graph),
            "pitch": rect(window.spin_mtf_pixel_pitch_um),
            "slider": rect(window.slider_sharpen),
            "hits": count,
            "levels": levels,
            "dialogs": dialog,
            "messages": messages,
            "zoom": window.viewer_zoom_label.text(),
            "status": window.statusBar().currentMessage(),
            "roi": getattr(window, "_mtf_roi", None),
            "display": window._mtf_current_image_dimensions(),
            "full": window._mtf_analysis_image_dimensions(),
            "analysis": analysis.copy(),
            "params": window._mtf_detail_adjustment_kwargs(),
            "source": window._selected_file.name if window._selected_file else "",
            "root": window._dir_model.filePath(window.dir_tree.rootIndex()),
            "selected": window._dir_model.filePath(window.dir_tree.currentIndex()),
            "metrics": [
                [table.item(i, j).text() for j in range(2)]
                for i in range(table.rowCount())
            ],
            "hint": window.mtf_metrics_label.text(),
        }
        assert window.grab().save(str(target / f"python-{label}.png"))


def run(out):
    home = Path.home()
    assert (home / ".probraw/.qa-private").is_file() and Path(
        os.environ["PROBRAW_HOME"]
    ) == home / ".probraw"
    assert os.environ["QT_QPA_PLATFORM"] == "offscreen"
    root = Path(sys.argv[2])
    gui.ProbRawMainWindow._default_work_directory = lambda self: root
    gui.ProbRawMainWindow._detect_storage_roots = lambda self: [root]
    gui.ProbRawMainWindow._filesystem_model_root = lambda self, folder: str(root)
    app = QtWidgets.QApplication([])
    assert app.platformName() == "offscreen"
    app.setOrganizationName(gui.ORG_NAME)
    app.setApplicationName(gui.APP_NAME)
    install_translator(app, resolve_language("en"))
    if os.name == "nt":
        for name in ("segoeui", "segoeuib", "seguisb", "segoeuii", "consola"):
            QtGui.QFontDatabase.addApplicationFont(
                str(Path(os.environ["WINDIR"]) / "Fonts" / (name + ".ttf"))
            )
        app.setFont(QtGui.QFont("Segoe UI", 9))
    gui.apply_probraw_dark_theme(app)
    app.setQuitOnLastWindowClosed(False)
    window = gui.ProbRawMainWindow()
    window.setAttribute(QtCore.Qt.WA_DontShowOnScreen)
    window.resize(1440, 900)
    window.show()
    QTest.qWait(170)
    data = {}
    root = Path(sys.argv[2])
    assert (root / ".qa-monitor").is_file()
    actions(window, root, app, data)
    (out / "python.json").write_text(
        json.dumps(data, ensure_ascii=False), encoding="utf-8"
    )
    assert window.close()
    window.deleteLater()
    QtCore.QCoreApplication.sendPostedEvents(None, QtCore.QEvent.DeferredDelete)
    app.processEvents()


if __name__ == "__main__":
    QtCore.QCoreApplication.setAttribute(QtCore.Qt.AA_DontUseNativeDialogs)
    run(Path(sys.argv[1]))
