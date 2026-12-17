"""Measure the displayed percentage and transform during the existing Lab comparison."""

import sys
import tempfile
from pathlib import Path

RUST = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RUST))
from muestras import sonda

MEASURE = """
            auto zoom=[&](QString tag){
                const auto port=viewer->viewport();
                const auto geom=viewer->viewportTransform().mapRect(viewer->sceneRect());
                const auto pos=viewer->scaleText->mapTo(this,QPoint());
                write("scale_"+tag,QJsonDocument(QJsonObject{
                    {"source",QJsonArray{viewer->result().width(),viewer->result().height()}},
                    {"port",QJsonArray{port->width(),port->height()}},
                    {"draw",QJsonArray{geom.width(),geom.height()}},
                    {"scale",viewer->scaleFactor()},
                    {"split",QJsonArray{before->isVisible()?before->width():0,pair->handleWidth(),viewer->width()}},
                    {"label",viewer->scaleText->text()},
                    {"rect",QJsonArray{pos.x(),pos.y(),viewer->scaleText->width(),viewer->scaleText->height()}}
                }));
            };
            zoom("3");
"""


def build():
    if not __debug__:
        raise SystemExit("Sin -O")
    original = sonda.probe.HERE
    code = (original / "controls.inc").read_text(encoding="utf-8")
    token = "            compare->click();finish();settle();"
    assert code.count(token) == 1
    code = code.replace(token, MEASURE + token)
    for tag in ("ab", "curve", "empty", "table", "cards"):
        snapshot = f'snapshot("samples_{tag}");'
        assert code.count(snapshot) == 1
        code = code.replace(snapshot, snapshot + f'zoom("{tag}");')
    with tempfile.TemporaryDirectory() as folder:
        try:
            sonda.probe.HERE = Path(folder)
            (sonda.probe.HERE / "controls.inc").write_text(code, encoding="utf-8")
            sonda.build()
        finally:
            sonda.probe.HERE = original


if __name__ == "__main__":
    build()
