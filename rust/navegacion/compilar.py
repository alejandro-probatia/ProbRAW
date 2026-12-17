"""Compile a temporary instrumented copy, leaving the shipped desktop untouched."""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "configuracion"))
import sonda

if __name__ == "__main__":
    sonda.HERE = HERE
    sonda.OUT = HERE.parent / "target/qa-navegacion"
    sonda.build()
