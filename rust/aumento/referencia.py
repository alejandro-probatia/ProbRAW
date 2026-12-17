"""Reference startup and clean shutdown in a private Qt home."""

import json
import os
from pathlib import Path

from PySide6 import QtCore, QtGui, QtWidgets

from probraw import gui
from probraw.i18n import install_translator, resolve_language


def main():
    home = Path.home()
    out = Path(os.environ["QA_OUT"])
    assert (home / ".qa-reinicio").is_file() and os.environ["PROBRAW_SETTINGS_DIR"]
    gui.ProbRawMainWindow._detect_storage_roots = lambda self: [home]
    gui.ProbRawMainWindow._filesystem_model_root = lambda self, folder: str(home)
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

    assert Path(window._settings.fileName()).is_relative_to(
        Path(os.environ["PROBRAW_SETTINGS_DIR"])
    )

    import numpy as np
    from PIL import Image

    steps = json.loads((out / "pasos.json").read_bytes())
    data = np.array(Image.open(out / "entrada.png").convert("RGB"))
    Qt = QtCore.Qt
    Event = QtCore.QEvent
    tabs = window.main_tabs
    files = window.file_list
    single = window.image_result_single
    before = window.image_original_compare
    after = window.image_result_compare
    panels = [single, before, after]
    entry = window.session_name_edit

    def settle():
        for _ in range(5):
            app.processEvents()

    def button(text):
        for b in window.findChildren(QtWidgets.QToolButton):
            if b.defaultAction() and b.defaultAction().text() == text:
                b.click()
                return
        raise RuntimeError("Falta " + text)

    def key(target, k, pressed, mods=Qt.NoModifier):
        e = QtGui.QKeyEvent(
            Event.KeyPress if pressed else Event.KeyRelease,
            k,
            mods,
            " " if k == Qt.Key_Space else "",
        )
        app.sendEvent(target, e)

    def mouse(v, t, p):
        e = QtGui.QMouseEvent(
            t,
            p,
            v.mapToGlobal(p),
            Qt.NoButton if t == Event.MouseMove else Qt.LeftButton,
            Qt.NoButton if t == Event.MouseButtonRelease else Qt.LeftButton,
            Qt.NoModifier,
        )
        app.sendEvent(v, e)

    def drag(v, delta, release=True):
        p = QtCore.QPoint(v.width() // 2, v.height() // 2)
        mouse(v, Event.MouseButtonPress, p)
        mouse(v, Event.MouseMove, p + QtCore.QPoint(*delta))
        if release:
            mouse(v, Event.MouseButtonRelease, p + QtCore.QPoint(*delta))

    def wheel(panel, delta):
        p = QtCore.QPoint(96, 102)
        e = QtGui.QWheelEvent(
            p,
            panel.mapToGlobal(p),
            QtCore.QPoint(),
            QtCore.QPoint(0, delta),
            Qt.NoButton,
            Qt.NoModifier,
            Qt.NoScrollPhase,
            False,
        )
        app.sendEvent(panel, e)

    window.resize(1440, 900)
    tabs.setCurrentIndex(1)
    window.show()
    window.activateWindow()
    settle()
    files.setFocus()
    for v in panels:
        v.set_rgb_u8_image(data)
    marks = []
    single.roiSelected.disconnect()
    single.roiSelected.connect(lambda *args: marks.append(args))
    settle()
    assert window.isActiveWindow()
    trace = {}
    for name, act, *times in steps:
        for _ in range(times[0] if times else 1):
            v = after if window.chk_compare.isChecked() else single
            if act in ("in", "out", "fit", "actual"):
                button(
                    {
                        "in": "Ampliar",
                        "out": "Reducir",
                        "fit": "Encajar",
                        "actual": "Zoom 1:1",
                    }[act]
                )
            elif act == "compare":
                window.chk_compare.trigger()
            elif act in ("wheel", "back", "leftwheel"):
                wheel(
                    before if act == "leftwheel" else v, -120 if act == "back" else 120
                )
            elif act in ("plus", "minus", "equal"):
                k = {"plus": Qt.Key_Plus, "minus": Qt.Key_Minus, "equal": Qt.Key_Equal}[
                    act
                ]
                key(files, k, True, Qt.ControlModifier)
                key(files, k, False, Qt.ControlModifier)
            elif act in ("drag", "leftdrag"):
                drag(before if act == "leftdrag" else v, (-63, 37))
            elif act == "edge":
                drag(v, (970, 870))
            elif act == "space":
                files.setFocus()
                single.set_roi_selection_enabled(True)
                key(files, Qt.Key_Space, True)
            elif act == "hold":
                drag(v, (-81, -67), False)
            elif act == "release":
                mouse(
                    v,
                    Event.MouseButtonRelease,
                    QtCore.QPoint(v.width() // 2 - 81, v.height() // 2 - 67),
                )
            elif act == "unspace":
                key(files, Qt.Key_Space, False)
            elif act == "text":
                v.set_roi_selection_enabled(False)
                tabs.setCurrentIndex(0)
                entry.setText("AB")
                entry.setCursorPosition(1)
                entry.setFocus()
                settle()
                key(entry, Qt.Key_Space, True)
                key(entry, Qt.Key_Space, False)
                tabs.setCurrentIndex(1)
                files.setFocus()
            elif act == "rotate":
                window._viewer_rotation = 90
                window._sync_viewer_transform()
            else:
                raise ValueError(act)
            settle()
        state = {
            "label": window.viewer_zoom_label.text(),
            "selected": len(marks),
            "tool": single._roi_selection_enabled,
            "text": entry.text() if name == "texto" else "",
        }

        def record(side, panel, name=name, state=state):
            _, rect, scale, _, _ = panel._display_geometry()

            def micro(f):
                return (
                    int(np.floor(f * 1e6 + 0.5))
                    if f >= 0
                    else int(np.ceil(f * 1e6 - 0.5))
                )

            state[side] = {
                "size": [panel.width(), panel.height()],
                "scale": micro(scale),
                "cursor": panel.cursor().shape().value,
                "rect": [
                    micro(n) for n in (rect.x(), rect.y(), rect.width(), rect.height())
                ],
            }
            assert panel.grab().save(str(out / f"python-{name}-{side}.png"))

        if window.chk_compare.isChecked():
            record("antes", before)
            record("despues", after)
        else:
            record("solo", single)
        trace[name] = state
    (out / "python.json").write_text(
        json.dumps(trace, ensure_ascii=False), encoding="utf-8"
    )
    assert window.close()


if __name__ == "__main__":
    main()
