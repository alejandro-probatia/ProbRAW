"""Compile the Qt replay in a disposable copy, without changing the product."""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "configuracion"))
import sonda

if __name__ == "__main__":
    sonda.OUT = Path(sys.argv[1]).resolve()
    sonda.HERE = HERE
    sonda.build()
