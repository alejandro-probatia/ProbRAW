"""Exercise the reference's tree menu, intercepting all file manager calls."""

import sys
import time
from pathlib import Path
from unittest.mock import patch

from PySide6 import QtCore, QtGui, QtWidgets
from PySide6.QtTest import QTest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from probraw import session
from rust.grupos.referencia import run


def actions(window, root, app, snapshot, click, data):
    assert (root / ".qa-browser-menu").is_file()
    out = Path(sys.argv[1])
    tree = window.dir_tree
    model = window._dir_model
    assert tree.contextMenuPolicy() == QtCore.Qt.CustomContextMenu

    def settle():
        start = time.monotonic()
        quiet = start
        while time.monotonic() - start < 30:
            app.processEvents()
            time.sleep(0.015)
            if window._thumbnail_timer.isActive() or window._thumbnail_task_active:
                quiet = time.monotonic()
            elif time.monotonic() - quiet > 1.4:
                return
        raise RuntimeError("Quedan miniaturas pendientes")

    window._activate_session(root, session.load_session(root))
    window._set_current_directory(root / "01_ORG/otras")
    window.main_tabs.setCurrentIndex(1)
    window.right_workflow_tabs.setCurrentIndex(3)
    settle()
    snapshot("larga")

    def enter(name):
        index = model.index(str(root / name))
        assert index.isValid()
        tree.setCurrentIndex(index)
        tree.clicked.emit(index)
        settle()

    enter("01_ORG")
    snapshot("originales")

    def test(label, target, ok, trigger, remove=False):
        pos = QtCore.QPoint(-1, -1)
        if target:
            idx = model.index(str(root / target))
            tree.scrollTo(idx)
            QTest.qWait(165)
            pos = tree.visualRect(idx).center()
            assert idx.isValid() and tree.indexAt(pos) == idx
        calls = []
        observation = {}

        def intercepted(url):
            calls.append([url.isLocalFile(), str(Path(url.toLocalFile()))])
            return ok

        def inspect():
            menu = app.activePopupWidget()
            assert isinstance(menu, QtWidgets.QMenu)
            try:
                (action,) = menu.actions()
                menu.setActiveAction(action)
                observation.update(text=action.text(), enabled=action.isEnabled())
                assert menu.grab().save(str(out / f"python-menu-{label}.png"))
                if remove:
                    (root / "vacia").rmdir()
                if trigger and action.isEnabled():
                    action.trigger()
            finally:
                menu.close()

        window.statusBar().clearMessage()
        with patch.object(QtGui.QDesktopServices, "openUrl", intercepted):
            QtCore.QTimer.singleShot(150, inspect)
            tree.customContextMenuRequested.emit(pos)
        assert observation
        data[label] = dict(
            observation,
            calls=calls,
            status=window.statusBar().currentMessage(),
            selected=str(Path(model.filePath(tree.currentIndex())))
            if tree.currentIndex().isValid()
            else "",
            active=window.current_dir_label.text(),
        )

    test("elegida", "Directorio ñ", True, True)
    test("cancelar", "02_DRV", True, False)
    test("fallida", "", False, True)
    enter("vacia")
    test("retirada", "vacia", True, True, True)
    test("ausente", "", True, False)


if __name__ == "__main__":
    run(Path(sys.argv[1]), actions)
