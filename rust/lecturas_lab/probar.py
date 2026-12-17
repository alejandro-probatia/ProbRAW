"""Exercise two independently launched offscreen interfaces using synthetic 16-bit chips."""

import json
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import tifffile

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
sys.path.insert(0, str(RUST))
from monitor import ejecutar as launch
from panel_mtf.probar import fixture


def run(out, side):
    launch.HERE = HERE
    launch.PROBE = RUST / "target/functional-detalle/release" / launch.PROBE.name
    out = out.resolve()
    out.mkdir(parents=True)
    with TemporaryDirectory(dir=out.parent) as tmp:
        work = Path(tmp).resolve()
        root = work / "Ensayo"
        inputs = fixture(root, True)
        (root / ".muestras").touch()
        photo = root / "01_ORG/Borde.tiff"
        rgb = np.full((480, 720, 3), 12345, dtype=np.uint16)
        for i, triplet in enumerate(
            (
                (23000, 8000, 4100),
                (49201, 22355, 53118),
                (4321, 11935, 39318),
                (8500, 41951, 15124),
                (54149, 33316, 2250),
                (13314, 17427, 54321),
            )
        ):
            x, y = 50 + 70 * i, 30 + 25 * i
            rgb[y - 18 : y + 19, x - 18 : x + 19] = triplet
        tifffile.imwrite(photo, rgb, photometric="rgb", metadata=None)
        inputs[photo] = launch.sha(photo)
        states = launch.launch(work, root, out, side)
        assert all(launch.sha(path) == digest for path, digest in inputs.items())
        report = {
            "originals": {p.name: v for p, v in inputs.items()},
            "states": states,
            "side": side,
        }
        if side == "rust":
            report.update(
                probe=launch.sha(launch.PROBE),
                cli=launch.sha(launch.CLI),
                desktop=launch.sha(Path(os.environ["PROBRAW_NATIVE_GUI"])),
            )
        for key, state in states.items():
            print(
                key,
                len(state["labs"]),
                state["selected"],
                state["marker"],
                state["reference"],
                state["table"][0][-3:] if state["table"] else "-",
                state["caption"][:14],
                flush=True,
            )
        with (out / "prueba.json").open("x", encoding="utf-8", newline="\n") as file:
            json.dump(report, file, ensure_ascii=False, indent=2)
            file.write("\n")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Sin -O")
    run(Path(sys.argv[1]), sys.argv[2])
