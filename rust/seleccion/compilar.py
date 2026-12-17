"""Build the offscreen controller in a disposable copy of the desktop."""

import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "configuracion"))
import sonda

if __name__ == "__main__":
    top = (
        (HERE.parent / "monitor/dialog.inc")
        .read_text(encoding="utf-8")
        .split("    auto run=[&](QString label){")[0]
    )
    with tempfile.TemporaryDirectory() as work:
        sonda.OUT = HERE.parent / "target/functional-seleccion"
        sonda.HERE = Path(work)
        (sonda.HERE / "dialog.inc").write_text(
            top + (HERE / "dialog.inc").read_text(encoding="utf-8") + "\n}\n",
            encoding="utf-8",
        )
        sonda.build()
