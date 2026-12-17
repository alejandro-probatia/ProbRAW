"""Add two ICC views and intermediate images to the existing offscreen QA probe."""

import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "configuracion"))
import sonda


def build(extra=""):
    common = (HERE.parent / "monitor/dialog.inc").read_text(encoding="utf-8")
    top = common[: common.index('    if(root.exists(".qa-cancel"))')]
    steps = (HERE.parent / "grupos/dialog.inc").read_text(encoding="utf-8")
    src = (HERE.parent / "visor/dialog.inc").read_text(encoding="utf-8")
    for marker, insert in (
        (
            "        activate(root.absolutePath(),false);",
            (HERE / "dialog.inc").read_text(encoding="utf-8"),
        ),
        ('        capture("abierta");', '        camera("calibracion");\n'),
        ('        capture("reabrir");', '        camera("recuperada");\n'),
    ):
        if src.count(marker) != 1:
            raise RuntimeError("Entrada de prueba del visor desconocida")
        src = src.replace(
            marker,
            (insert + marker) if "activate" in marker else marker + "\n" + insert,
        )
    actions = (
        (HERE.parent / "ajustes/dialog.inc").read_text(encoding="utf-8")
        + src
        + (HERE.parent / "aplicar/dialog.inc").read_text(encoding="utf-8")
    )
    steps = '    if(root.exists(".qa-groups")){\n' + steps + common[len(top) :]
    with tempfile.TemporaryDirectory() as tmp:
        sonda.OUT = HERE.parent / "target/functional-visor"
        sonda.HERE = Path(tmp)
        (sonda.HERE / "dialog.inc").write_text(
            top + extra + actions + steps, encoding="utf-8"
        )
        sonda.build()


if __name__ == "__main__":
    build()
