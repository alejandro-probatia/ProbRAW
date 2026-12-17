"""Stop after the active TIFF and resume the remaining row in another process."""

import argparse
import json
import tempfile
from pathlib import Path

import ejecutar
import numpy as np
import tifffile

from probraw.session import create_session


def run(out):
    out.mkdir(parents=True)
    with tempfile.TemporaryDirectory(dir=out.parent, prefix="reanudar-") as tmp:
        work = Path(tmp).resolve()
        root = work / "Ensayo"
        src = root / "01_ORG"
        dest = root / "02_DRV"
        src.mkdir(parents=True)
        dest.mkdir()
        (root / ".qa-monitor").touch()
        (root / ".qa-cancel").touch()
        originals = {}
        for i in [1, 2]:
            source = src / f"Toma {i}.tiff"
            pixels = np.random.default_rng(i).integers(
                0, 65536, (71, 135, 3), dtype=np.uint16
            )
            tifffile.imwrite(source, pixels, metadata=None, photometric="rgb")
            originals[source] = ejecutar.sha(source)
        create_session(
            root,
            name="Reanudar",
            queue=[{"source": str(p)} for p in originals],
            state={
                "batch_input_dir": str(src),
                "batch_output_dir": str(dest),
                "tiff_compression": "zip",
                "tiff_maxworkers": 2,
            },
        )
        first = ejecutar.launch(work, root, out, "rust")
        saved = first["cancelar"]["session"]
        assert (
            len(saved) == 1
            and saved[0]["status"] == "pending"
            and saved[0]["source"].endswith("Toma 2.tiff")
        )
        assert first["cancelar"]["tasks"][0][2] == "Cancelado"
        assert sorted(p.name for p in dest.glob("*.tiff")) == ["Toma 1.tiff"]

        def files():
            return {p.name: ejecutar.sha(p) for p in dest.iterdir() if p.is_file()}

        before = files()
        (root / ".qa-resume").touch()
        again = out / "reabrir"
        again.mkdir()
        second = ejecutar.launch(work, root, again, "rust", resume=True)
        assert second["reabrir"]["session"] == saved
        assert (
            second["terminar"]["session"] == []
            and second["terminar"]["tasks"][0][2] == "Completado"
        )
        after = files()
        assert len(before) == 2 and len(after) == 4
        assert all(after[k] == v for k, v in before.items())
        assert all(ejecutar.sha(k) == v for k, v in originals.items())
        for p in originals:
            with tifffile.TiffFile(dest / p.name) as im:
                assert im.pages[0].compression.name == "ADOBE_DEFLATE"
                assert np.array_equal(im.asarray(), tifffile.imread(p))
        report = ejecutar.clean(
            {
                "cli": ejecutar.sha(ejecutar.CLI),
                "probe": ejecutar.sha(ejecutar.PROBE),
                "first": first,
                "next": second,
                "before": before,
                "after": after,
                "sources_intact": True,
                "pixels_equal": True,
            },
            work,
        )
    with (out / "report.json").open("x", encoding="utf-8", newline="\n") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
        f.write("\n")
    print("cancelled after 1, reopened 1 pending, 2/2 TIFFs preserved")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O")
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("out", type=Path)
    run(args.parse_args().out.resolve())
