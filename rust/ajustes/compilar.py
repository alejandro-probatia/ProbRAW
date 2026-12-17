"""Exercise the loaded preview, folder, selection and queue controls in the private Qt QA build."""

import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "configuracion"))
import sonda


def build():
    common = (HERE.parent / "monitor/dialog.inc").read_text(encoding="utf-8")
    top = common[: common.index('    if(root.exists(".qa-cancel"))')]
    steps = (HERE.parent / "grupos/dialog.inc").read_text(encoding="utf-8")
    actions = (
        (HERE / "dialog.inc").read_text(encoding="utf-8")
        + (HERE.parent / "visor" / "dialog.inc").read_text(encoding="utf-8")
        + (HERE.parent / "aplicar" / "dialog.inc").read_text(encoding="utf-8")
    )
    steps = '    if(root.exists(".qa-groups")){\n' + steps + common[len(top) :]
    with tempfile.TemporaryDirectory() as tmp:
        sonda.OUT = HERE.parent / "target/functional-visor"
        sonda.HERE = Path(tmp)
        (sonda.HERE / "dialog.inc").write_text(top + actions + steps, encoding="utf-8")
        sonda.build()


if __name__ == "__main__":
    build()
