"""Cotejar los archivos físicos de una ejecución antes de archivar las medidas."""
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image
import tifffile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from cambio_foto.contrastar import delta, measure, read, sha


def compare(previous, current, beta):
    result = {}
    for key, base in zip(("antes", "actual", "python"), (previous, current, beta)):
        result[key] = {}
        for file in sorted(base.glob("*/resultado.json")):
            root = file.parent
            report = read(file)
            for name, saved in report["png"].items():
                png = root / "Entregas" / (name + ".png")
                assert sha(png.read_bytes()) == saved["sha256"]
                with Image.open(png) as image:
                    assert sha(image.convert("RGB").tobytes()) == saved["rgb"]
            tests = {}
            for name, info in report["outputs"].items():
                meta = measure(root, report, name, info)
                meta.pop("view", None)  # The display-independent comparison uses the sRGB frame.
                tests[name] = meta
            result[key][root.name] = tests
    expected = result["aritmetica"] = {}
    for case, name, ev in (("historial", "uno", 1), ("historial", "otra_vez", 1),
                           ("con", "editada", -1), ("con", "lote", -1), ("sin", "lote", 0)):
        folder = current / case
        with Image.open(folder / "Caso/Fotos/A normal.tiff") as src:
            linear = np.asarray(src.convert("RGB")).astype(np.float64) * 257
        target = (folder / "Lote/Entregas/A normal.tiff" if name == "lote"
                  else folder / "Entregas" / (name + ".tiff"))
        pixels = tifffile.imread(target)
        reference = np.rint(np.minimum(65535, linear * (2.0 ** ev))).astype(np.uint16)
        expected[case + "/" + name] = {
            "ev": ev, "expected": sha(reference.tobytes()), "actual": sha(pixels.tobytes()),
            "delta": delta(pixels, reference),
        }
        assert np.array_equal(reference, pixels)
    return result


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 5:
        raise SystemExit("ANTES ACTUAL BETA DESTINO.json")
    data = compare(*(Path(p).resolve(strict=True) for p in sys.argv[1:4]))
    Path(sys.argv[4]).write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n",
                                 encoding="utf8", newline="\n")
