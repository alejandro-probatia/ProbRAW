"""Build the folder navigation and menu probes in a disposable copy."""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from camara.compilar import build

if __name__ == "__main__":
    build(
        (HERE / "dialog.inc").read_text(encoding="utf-8")
        + (HERE.parent / "carpetas/dialog.inc").read_text(encoding="utf-8")
    )
