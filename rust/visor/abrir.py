"""Compare the active preview, its controls and the resulting files after direct development."""

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from aplicar import acciones

STATES = ["abierta", "revelada", "nitidez", "cola", "reabrir"]
BATCHES = ["revelada"]


def fixture(root, manual):
    originals = acciones.fixture(root, False)
    (root / ".qa-visor").touch()
    edits = root / "01_ORG/01_Muestra.dng.probraw.json"
    side = json.loads(edits.read_bytes())
    side["render_adjustments"]["geometry"] = {
        "crop_rect": [90, 60, 540, 360],
        "crop_normalized": [0.125, 0.125, 0.75, 0.75],
        "rotation_degrees": 90.0,
    }
    if not manual:
        side["development_profile"].update(id="B", name="Ajuste B")
    acciones.write_json(edits, side)
    return originals


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O")
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("out", type=Path)
    args.add_argument("--manual", action="store_true")
    options = args.parse_args()
    acciones.ejecutar.HERE = HERE
    raise SystemExit(
        acciones.compare(options.out.resolve(), options.manual, sys.modules[__name__])
    )
