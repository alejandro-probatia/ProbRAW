"""Instrument the original session probe without changing the shipped app."""

import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
sys.path.insert(0, str(RUST / "configuracion"))
import sonda


def controller():
    top = (
        (RUST / "monitor/dialog.inc")
        .read_text(encoding="utf-8")
        .split("    auto run=[&](QString label){")[0]
    )
    plan = (RUST / "recuperacion/dialog.inc").read_text(encoding="utf-8")
    mark = "        states[label]=state;"
    assert plan.count(mark) == 1
    capture = (HERE / "dialog.inc").read_text(encoding="utf8")
    # The previous release lacked the histogram counter. Keep its original
    # renderer for the before/after comparison. No count is inferred there.
    if "quint64 pixelCount() const" not in (RUST / "desktop/src/widgets.cpp").read_text(
        encoding="utf8"
    ):
        capture = "".join(
            line
            for line in capture.splitlines(keepends=True)
            if "hist->pixelCount()" not in line
        )
    action = '        wait(action!="open");'
    assert plan.count(action) == 1
    plan = plan.replace(
        action,
        """        if(action=="open" && cmd[2].isString()){
            QToolButton *button=nullptr;
            for(auto *b:findChildren<QToolButton*>())
                if(b->toolTip()==cmd[2].toString() && b->isVisible())button=b;
            require(button && button->isEnabled(),"Control de zoom no disponible");
            button->click();
        }
"""
        + action,
    )
    return top + plan.replace(mark, capture + mark) + "\n}\n"


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as work:
        sonda.OUT = RUST / "target/functional-desktop"
        sonda.HERE = Path(work)
        (sonda.HERE / "dialog.inc").write_text(controller(), encoding="utf-8")
        sonda.build()
