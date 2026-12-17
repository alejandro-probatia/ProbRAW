"""Compare folder changes, clearing and reapplying a photo selection in both desktops."""

import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from aplicar import acciones
from visor import abrir

STATES = [
    "abierta",
    "unidades",
    "recarga",
    "vacia",
    "sinseleccion",
    "subcarpeta",
    "raiz",
    "retorno",
    "reabierta",
    "misma",
    "grupo",
    "revelada",
    "cola",
]
BATCHES = abrir.BATCHES
REVERSE = False


def fixture(root, manual):
    sources = abrir.fixture(root, manual)
    (root / ".qa-folders").touch()
    if REVERSE:
        (root / ".qa-inversa").touch()
    return sources


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O")
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("out", type=Path)
    args.add_argument("--inversa", action="store_true")
    options = args.parse_args()
    if options.inversa:
        REVERSE = True
        i = STATES.index("raiz")
        STATES[i:i] = ["retirada", "repuesta"]
    acciones.ejecutar.HERE = HERE
    from recoger import write

    out = options.out.resolve()
    result = acciones.compare(out, False, sys.modules[__name__])
    data = write(out)
    raise SystemExit(
        int(bool(result or any(row["pixels"] for row in data["aligned"].values())))
    )
