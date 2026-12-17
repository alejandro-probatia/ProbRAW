"""Medir el panel original con las mismas rutas, anchos y escala."""

import sys
from pathlib import Path

from PySide6 import QtCore, QtWidgets
from PySide6.QtTest import QTest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from mandos import referencia as probe
from panel_mtf import referencia as beta


def actions(window, root, app, state):
    probe.actions(window, root, app, state)
    right = window.right_workflow_tabs
    right.setCurrentIndex(3)
    window.resize(1800, 900)
    window.spin_demosaic_edge_quality.setValue(0)
    QTest.qWait(250)
    path = window.path_recipe
    path.setText("Pruebas/Receta 01.yml")
    path.setCursorPosition(0)
    right.tabBar().setFocus()
    QTest.qWait(200)
    splitter = window.raw_splitter
    area = probe.area(path)
    method = window.combo_demosaic
    state["methods"] = [
        [method.itemData(i), method.itemText(i), method.model().item(i).isEnabled()]
        for i in range(method.count())
    ]
    page = area.widget()

    def rect(w):
        p = w.mapTo(page, QtCore.QPoint())
        return [p.x(), p.y(), w.width(), w.height()]

    buttons = {b.text(): b for b in page.findChildren(QtWidgets.QPushButton)}
    rows = state["series"] = []
    for width in (370, 280, 320, 360, 371, 380, 420, 465, 470, 520, 640, 680, 930, 370):
        splitter.setSizes(
            [260, splitter.width() - 260 - width - 2 * splitter.handleWidth(), width]
        )
        area.verticalScrollBar().setValue(0)
        area.horizontalScrollBar().setValue(0)
        QTest.qWait(215)
        file = f"panel-{len(rows)}.png"
        assert area.grab().save(str(Path(sys.argv[1]) / file))
        row = {
            "file": file,
            "width": right.width(),
            "viewport": area.viewport().width(),
            "page": page.width(),
            "height": page.height(),
            "scroll": area.horizontalScrollBar().maximum(),
            "recipe": rect(path),
            "method": rect(method),
            "border": rect(window.spin_demosaic_edge_quality),
            "color": rect(window.spin_false_color_suppression),
            "four": rect(window.check_four_color_rgb),
            "black": rect(window.combo_black_mode),
            "compression": rect(window.combo_tiff_compression),
            "workers": rect(window.spin_tiff_maxworkers),
        }
        row["buttons"] = []
        for name in ("Cargar receta", "Guardar receta", "Receta por defecto"):
            b = buttons[name]
            target = window.childAt(b.mapTo(window, b.rect().center()))
            row["buttons"].append(
                {
                    "label": name,
                    "hit": (target == b),
                    "box": rect(b),
                    "name": b.accessibleName(),
                    "active": b.isEnabled(),
                    "tooltip": b.toolTip(),
                    "min": b.minimumSizeHint().width(),
                    "full": b.sizeHint().width(),
                }
            )
        for tool in path.findChildren(QtWidgets.QToolButton):
            if tool.isVisible():
                v = tool.visibleRegion().boundingRect()
                row["clear"] = [
                    rect(tool),
                    v.width(),
                    v.height(),
                    window.childAt(tool.mapTo(window, tool.rect().center())) == tool,
                ]
        row["edgeValue"] = window.spin_demosaic_edge_quality.value()
        row["methodId"] = method.currentData()
        rows.append(row)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O")
    beta.actions = actions
    beta.run(Path(sys.argv[1]))
