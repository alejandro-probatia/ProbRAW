"""Exercise the reference window with an isolated home."""

import os
import sys
from pathlib import Path

from PySide6 import QtCore, QtGui, QtWidgets

from probraw import gui
from probraw.i18n import install_translator, resolve_language


def run(out):
    root = Path.home()
    assert (root / ".probraw/.qa-private").is_file() and Path(
        os.environ["PROBRAW_HOME"]
    ) == root / ".probraw"
    assert os.environ["QT_QPA_PLATFORM"] == "offscreen"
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
    import json

    from PySide6.QtTest import QTest

    from probraw import session

    root = Path(sys.argv[2])
    assert (root / ".qa-monitor").is_file()
    os.environ["PROBRAW_BATCH_WORKERS"] = "1"
    data = {}
    if "QA_PROOF_TIMES" in os.environ:
        from datetime import datetime

        from probraw.provenance import probraw_proof

        instants = iter(json.loads(os.environ["QA_PROOF_TIMES"]))

        class ReferenceClock:
            @staticmethod
            def now(tz):
                return datetime.fromisoformat(next(instants)).astimezone(tz)

        probraw_proof.datetime = ReferenceClock
        if "QA_SIDECAR_TIME" in os.environ:
            from probraw import sidecar

            saved_times = iter([os.environ["QA_SIDECAR_TIME"]])
            sidecar._utc_now_iso = lambda: next(saved_times)

    assert (root / ".qa-monitor").exists()
    window.setAttribute(QtCore.Qt.WA_DontShowOnScreen)
    window.resize(1440, 900)
    window.show()
    QTest.qWait(170)
    q = window.queue_table
    prompts = []
    steps = []

    def dismiss():
        box = app.activeModalWidget()
        if isinstance(box, QtWidgets.QMessageBox):
            prompts.append([box.windowTitle(), box.text()])
            box.accept()

    timer = QtCore.QTimer()
    timer.timeout.connect(dismiss)
    timer.start(50)

    def click(text):
        button = next(
            b for b in window.findChildren(QtWidgets.QPushButton) if b.text() == text
        )
        button.click()

    def values(table):
        def cell(i, j):
            item = table.cellWidget(i, j)
            if item is not None:
                return [item.value(), item.text()]
            return table.item(i, j).text()

        return [
            [cell(i, j) for j in range(table.columnCount())]
            for i in range(table.rowCount())
        ]

    def snapshot(label):
        QTest.qWait(160)
        saved = json.loads(session.session_file_path(root).read_bytes())
        m = window.monitor_progress
        g = window.global_progress
        data[label] = {
            "queue": values(q),
            "tasks": values(window.monitor_tasks),
            "activity": window.monitor_status_label.text(),
            "status": window.statusBar().currentMessage(),
            "summary": window.queue_status_label.text(),
            "log": window.monitor_log.toPlainText(),
            "monitor": [m.maximum(), m.value()],
            "global": [
                window.global_status_label.text(),
                window.global_progress_time_label.text(),
                window.global_progress_phase_label.text(),
                g.maximum(),
                g.value(),
            ],
            "session": saved["queue"],
            "count": window.session_stats_labels["queue_items"].text(),
            "prompts": prompts.copy(),
        }
        assert window.grab().save(str(out / ("python-" + label + ".png")))
        prompts.clear()

    on_progress = window._apply_queue_render_progress

    def observe(payload):
        on_progress(payload)
        row = window._queue_row_for_source(payload["source"])
        bar = q.cellWidget(row, 3)
        steps.append(
            [
                row,
                q.item(row, 2).text(),
                bar.value(),
                bar.text(),
                q.item(row, 5).text(),
                window.monitor_progress.value(),
                window.global_progress_phase_label.text(),
                window.monitor_status_label.text(),
            ]
        )

    window._apply_queue_render_progress = observe

    def run_queue(label):
        steps.clear()
        window.batch_c2pa_timestamp_url.setText("http://127.0.0.1:1/stamp")
        click("Revelar cola")
        t = QtCore.QElapsedTimer()
        t.start()
        while window._threads and t.elapsed() < 100000:
            import time

            app.processEvents()
            time.sleep(0.01)
        assert not window._threads
        data[label + "-progress"] = steps.copy()
        snapshot(label)

    def activate():
        window._activate_session(root, session.load_session(root))
        window.main_tabs.setCurrentIndex(2)

    activate()
    snapshot("inicio")
    run_queue("mixta")
    QTest.qWait(2050)
    snapshot("reposo")
    activate()
    snapshot("recuperada")
    row = next(
        i for i in range(q.rowCount()) if q.item(i, 0).text().endswith("02-rota.jpg")
    )
    q.selectRow(row)
    click("Quitar seleccionados")
    with (root / "01_ORG/03-nueva.png").open("xb") as f:
        f.write((root / "copia.png").read_bytes())
    run_queue("reintento")
    QTest.qWait(2050)
    run_queue("invalida")
    click("Limpiar cola")
    snapshot("limpia")
    run_queue("vacia")
    if "QA_PROOF_TIMES" in os.environ:
        assert next(instants, None) is None
        if "QA_SIDECAR_TIME" in os.environ:
            assert next(saved_times, None) is None
    timer.stop()
    (out / "python.json").write_text(
        json.dumps(data, ensure_ascii=False), encoding="utf-8"
    )
    window.hide()


if __name__ == "__main__":
    run(Path(sys.argv[1]))
