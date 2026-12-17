"""Run each edition in a private home with known image names and pixels."""

import hashlib
import io
import json
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import tifffile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from monitor import ejecutar as launch

COUNTS = (0, 499, 500, 501, 533)


def raster(color):
    stream = io.BytesIO()
    pixels = np.empty((36, 54, 3), np.uint8)
    pixels[:] = color
    tifffile.imwrite(stream, pixels, photometric="rgb", metadata=None)
    return stream.getvalue()


def run(out, side, stress=False):
    out = out.resolve()
    out.mkdir(parents=True)
    launch.HERE = HERE
    launch.PROBE = HERE.parent / "target/functional-detalle/release" / launch.PROBE.name
    with TemporaryDirectory(dir=out.parent) as name:
        work = Path(name).resolve()
        root = work / "Ensayo"
        root.mkdir()
        for f in (".qa-monitor", ".qa-tira"):
            (root / f).touch()
        colors = {}
        series = [
            (i, (19 + i % 229, 17 + (i // 229) * 21, 237 - i % 213)) for i in range(533)
        ]
        originals = {}

        def write(path, values):
            originals[path] = hashlib.sha256(values).hexdigest()
            path.write_bytes(values)

        for n in COUNTS:
            dest = root / str(n)
            dest.mkdir()
            (dest / "archivo-falso.tiff").mkdir()
            (dest / "ajustes.probraw.json").write_text("{}", encoding="ascii")
            (dest / "notas.txt").touch()
            for i, triplet in reversed(series[:n]):
                file = f"Toma ñ {i:04}." + ("TIFF" if i % 2 else "tiff")
                colors[file] = "#{:02x}{:02x}{:02x}".format(*triplet)
                write(dest / file, raster(triplet))
        for folder in ("Otra", "Cambio"):
            (root / folder).mkdir()
        for file, rgb in (
            ("A", (244, 5, 6)),
            ("B", (8, 238, 13)),
            ("C", (10, 11, 225)),
        ):
            write(root / "Cambio" / (file + ".tiff"), raster(rgb))
        write(root / "Otra" / "B.tiff", raster((244, 228, 19)))
        removed = set()
        if side == "rust":
            removed.add(root / "Cambio/A.tiff")
        if stress:
            from PIL import Image

            assert side == "rust"
            (root / ".qa-stress").touch()
            dest = root / "Ampliada"
            dest.mkdir()
            for i in range(5001):
                rgb = (19 + i % 229, 17 + (i // 229) * 9, 237 - i % 213)
                write(dest / f"Serie {i:04}.tiff", raster(rgb))
            raw = HERE.parents[1] / "testdata/raw/batch/AMG_20190709_TRASIEGO_0004.NEF"
            write(dest / "Z.NEF", raw.read_bytes())
            write(
                dest / "Z.NEF.probraw.json",
                b'{"adjustment_profiles":{"icc":{"id":"1"},"detail":{"id":"2"},'
                b'"color_contrast":{"id":"3"},"raw_export":{"id":"4"}}}',
            )
            (root / "Qt").mkdir()
            for i, name in enumerate("ABC"):
                rgb = [(242, 6, 9), (8, 244, 31), (8, 35, 240)][i]
                stream = io.BytesIO()
                Image.new("RGB", (54, 36), rgb).save(stream, format="BMP")
                write(root / "Qt" / (name + ".tiff"), stream.getvalue())
            removed.add(root / "Qt/A.tiff")
        test = launch.launch(work, root, out, side)
        assert all(not p.exists() for p in removed)
        for path, h in originals.items():
            if path in removed:
                continue
            assert launch.sha(path) == h
        report = {
            "side": side,
            "states": test,
            "originals": len(originals),
            "inputs": hashlib.sha256(
                json.dumps(
                    {p.relative_to(root).as_posix(): v for p, v in originals.items()},
                    ensure_ascii=False,
                    sort_keys=True,
                ).encode()
            ).hexdigest(),
            "index": hashlib.sha256(
                json.dumps(colors, sort_keys=True).encode()
            ).hexdigest(),
        }
        if stress:
            report["camera"] = originals[dest / "Z.NEF"]
        if side == "rust":
            report.update(
                cli=launch.sha(launch.CLI),
                desktop=launch.sha(Path(os.environ["PROBRAW_NATIVE_GUI"])),
                probe=launch.sha(launch.PROBE),
            )
            print(test["colors"], test["other"])
            for event in ("first", "end", "wide", "narrow", "selected_end"):
                if event not in test:
                    continue
                scene = test[event]
                print(
                    event,
                    scene["residents"],
                    len(scene["visible"]),
                    [f for f, c in scene["visible"].items() if colors[f] != c],
                )
        print([(n, len(test[str(n)]["items"]), test[str(n)]["ms"]) for n in COUNTS])
        with (out / "prueba.json").open("x", encoding="utf8", newline="\n") as stream:
            json.dump(report, stream, ensure_ascii=False, indent=2)
            stream.write("\n")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Sin -O")
    if sys.argv[3:] not in ([], ["--stress"]) or sys.argv[2] not in ("python", "rust"):
        raise SystemExit("DESTINO (python | rust) [--stress]")
    run(Path(sys.argv[1]), sys.argv[2], bool(sys.argv[3:]))
