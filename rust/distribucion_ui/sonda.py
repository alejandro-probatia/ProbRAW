"""Build a temporary Qt controller for keyboard, text width, and scroll tests."""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from sensor import compilar


def controls(previous):
    raw = (HERE / "detalle.inc").read_text(encoding="utf8")
    return raw.replace("// CANDIDATE", (HERE / "copiar.inc").read_text(encoding="utf8"))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("SALIDA")
    compilar.controller = controls
    compilar.build(Path(sys.argv[1]).resolve())
