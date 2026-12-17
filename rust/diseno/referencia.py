"""Repeat the same tab and explorer interactions in the Python beta."""

import os
import sys
from pathlib import Path

from PySide6 import QtCore, QtWidgets
from PySide6.QtTest import QTest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from unidades import referencia as tree


def actions(window, root, app, report):
    tree.actions(window, root, app, report)
    folder = Path(sys.argv[1])
    report["scale"] = window.windowHandle().devicePixelRatio()
    split = window.raw_splitter
    split.setSizes([282, split.width() - 652, 370])
    QTest.qWait(180)
    assert window.left_tabs.widget(0).grab().save(str(folder / "panel-282.png"))
    navigation = report["navigation"] = []
    Qt = QtCore.Qt

    def click(widget, local):
        assert window.childAt(widget.mapTo(window, local)) == widget
        QTest.mouseClick(widget, Qt.LeftButton, Qt.NoModifier, local)
        app.processEvents()

    def test(pages, name, width):
        work = name == "ajustes"
        window.left_tabs.setCurrentIndex(0 if work else 1)
        lhs, rhs = (280, width) if work else (width, 370)
        split = window.raw_splitter
        split.setSizes([lhs, split.width() - lhs - rhs, rhs])
        pages.setCurrentIndex(0)
        QTest.qWait(180)
        bar = pages.tabBar()
        assert bar.isVisible() and bar.count() == 4
        result = {
            "key": name,
            "requested": width,
            "width": bar.width(),
            "titles": [bar.tabText(i) for i in range(4)],
            "arrows": [],
            "active": [],
        }
        buttons = [b for b in bar.findChildren(QtWidgets.QToolButton) if b.isVisible()]
        for direction, label in [(Qt.RightArrow, "right"), (Qt.LeftArrow, "left")]:
            button = next((b for b in buttons if b.arrowType() == direction), None)
            if not button:
                continue
            key = f"{name}-{width}-{label}"
            point = {
                "button": key,
                "enabled": button.isEnabled(),
                "x": button.x(),
                "y": button.y(),
                "w": button.width(),
                "h": button.height(),
            }
            assert bar.grab().save(str(folder / f"{key}.png"))
            steps = point["steps"] = [bar.tabRect(0).x()]
            for _ in range(6):
                if not button.isEnabled():
                    break
                click(button, button.rect().center())
                steps.append(bar.tabRect(0).x())
            point["stopped"] = not button.isEnabled()
            result["arrows"].append(point)

        def hit(i):
            rect = bar.rect().intersected(bar.tabRect(i))
            for b in buttons:
                rect.setRight(min(rect.right(), b.x() - 1))
            return rect

        for i in (1, 2, 3, 2, 1, 0):
            rect = hit(i)
            if rect.width() < 5:
                direction = (
                    Qt.LeftArrow if bar.tabRect(i).left() <= 0 else Qt.RightArrow
                )
                for b in buttons:
                    if b.isEnabled() and b.arrowType() == direction:
                        click(b, b.rect().center())
                rect = hit(i)
            if rect.isValid():
                click(bar, rect.center())
            result["active"].append(pages.currentIndex())
        navigation.append(result)

    for width in (280, 370, 450, 620):
        test(window.right_workflow_tabs, "ajustes", width)
    for width in (215, 280, 330, 450):
        test(window.analysis_tabs, "diagnostico", width)


if __name__ == "__main__":
    if not __debug__ or os.environ.get("QT_QPA_PLATFORM") != "offscreen":
        raise SystemExit("Requiere pantalla virtual y aserciones")
    os.environ["QT_SCALE_FACTOR"] = os.environ["QA_DISPLAY_SCALE"]
    tree.beta.actions = actions
    tree.beta.run(Path(sys.argv[1]))
