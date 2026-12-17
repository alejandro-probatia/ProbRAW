"""Run the same pointer wheel actions and measure the original RAW panel in the beta."""

import sys
import time
from pathlib import Path

from PySide6 import QtCore, QtGui, QtWidgets
from PySide6.QtTest import QTest

RUST = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RUST / "desktop/tests"), str(RUST)]
from layout import WaitForWorker
from panel_mtf import referencia as beta


def area(widget):
    while widget and not isinstance(widget, QtWidgets.QScrollArea):
        widget = widget.parentWidget()
    return widget


def actions(window, root, app, report):
    assert app.platformName() == "offscreen" and (root / ".qa-mandos").exists()
    workers = WaitForWorker(app)
    app.installEventFilter(workers)
    QtWidgets.QApplication.setActiveWindow(window)
    window.main_tabs.setCurrentIndex(1)
    right = window.right_workflow_tabs
    window._set_current_directory(root / "Originales")
    assert window.file_list.count() == 1
    window.file_list.setCurrentRow(0)

    def wait():
        limit = time.monotonic() + 45
        QTest.qWait(220)
        while (
            window._threads
            or window._selection_load_timer.isActive()
            or window._current_result_display_u8 is None
        ):
            assert time.monotonic() < limit
            app.processEvents()
            time.sleep(0.03)
        QTest.qWait(150)

    wait()
    right.setCurrentIndex(3)
    win = window.raw_splitter
    raw = area(window.spin_demosaic_edge_quality)
    assert raw
    window.resize(1800, 900)
    QTest.qWait(220)
    data = {}
    for requested in (370, 280, 320, 360, 380, 420, 520, 680, 930, 371):
        win.setSizes(
            [260, win.width() - 260 - requested - 2 * win.handleWidth(), requested]
        )
        QTest.qWait(200)
        vp = raw.viewport()
        page = raw.widget()
        h, v = raw.horizontalScrollBar(), raw.verticalScrollBar()
        h.setValue(0)
        v.setValue(0)
        data[str(requested)] = {
            "dim": [
                right.width(),
                vp.width(),
                page.width(),
                page.height(),
                h.maximum(),
                v.maximum(),
            ]
        }
        if requested in (370, 280, 930):
            for tag, y in (("start", 0), ("end", v.maximum())):
                v.setValue(y)
                assert raw.grab().save(
                    str(Path(sys.argv[1]) / f"python-{requested}-{tag}.png")
                )
    report["raw"] = data
    window.resize(1440, 768)
    QTest.qWait(190)
    win.setSizes([260, win.width() - 630 - 2 * win.handleWidth(), 370])
    wheels = {}
    for index, name, field in (
        (2, "sharp", window.slider_sharpen),
        (2, "radius", window.slider_radius),
        (2, "pitch", window.spin_mtf_pixel_pitch_um),
        (1, "tint", window.spin_render_tint),
        (1, "light", window.combo_illuminant_render),
        (1, "vibrance", window.slider_vibrance),
        (3, "edge", window.spin_demosaic_edge_quality),
    ):
        right.setCurrentIndex(index)
        QTest.qWait(220)
        panel = area(field)
        spin = isinstance(field, QtWidgets.QAbstractSpinBox)
        value = (
            field.currentIndex
            if isinstance(field, QtWidgets.QComboBox)
            else field.value
        )
        for focused in (False, True):
            (field if focused else right.tabBar()).setFocus(QtCore.Qt.TabFocusReason)
            if panel:
                panel.ensureWidgetVisible(field)
                if spin:
                    pos = field.mapTo(
                        panel.widget(),
                        QtCore.QPoint(field.width() - 8, field.rect().center().y()),
                    )
                    panel.ensureVisible(pos.x(), pos.y(), 14, 24)
                scroll = panel.verticalScrollBar()
            QTest.qWait(180)
            local = (
                QtCore.QPoint(field.width() - 8, 8) if spin else field.rect().center()
            )
            point = field.mapTo(window, local)
            hit = window.childAt(point)
            original = value()
            before = scroll.value() if panel else 0
            delta = 120 if name in ("sharp", "pitch", "edge") else -120
            e = QtGui.QWheelEvent(
                QtCore.QPointF(point),
                QtCore.QPointF(field.mapToGlobal(local)),
                QtCore.QPoint(),
                QtCore.QPoint(0, delta),
                QtCore.Qt.NoButton,
                QtCore.Qt.NoModifier,
                QtCore.Qt.NoScrollPhase,
                False,
            )
            app.sendEvent(window.windowHandle(), e)
            wait()
            wheels[name + ("-focus" if focused else "-hover")] = {
                "values": [original, value()],
                "scroll": [before, scroll.value(), scroll.maximum()]
                if panel
                else [0, 0, 0],
                "enabled": field.isEnabled(),
                "hit": hit.metaObject().className() if hit else "",
                "focus": field.hasFocus(),
                "delta": delta,
            }
    report["wheel"] = wheels
    assert not workers.timed_out


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Sin -O")
    beta.actions = actions
    beta.run(Path(sys.argv[1]))
