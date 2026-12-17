"""Genera las pruebas de RAW únicamente en una ventana de Qt fuera de pantalla."""

import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
sys.path.insert(0, str(RUST))
from monitor import ejecutar as launch


def run(out, probe=None):
    launch.HERE = HERE
    side = "rust" if probe else "python"
    if probe:
        launch.PROBE = probe / launch.PROBE.name
        os.environ["PATH"] = str(launch.CLI.parent) + os.pathsep + os.environ["PATH"]
    out.mkdir(parents=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        work = Path(tmp)
        root = work / "Ensayo"
        (root / "Originales").mkdir(parents=True)
        (root / ".qa-monitor").touch()
        (root / ".qa-mandos").touch()
        chart = RUST.parent / "testdata/charts/synthetic_colorchecker.tiff"
        source = root / "Originales/Carta.tiff"
        shutil.copyfile(chart, source)
        before = launch.sha(chart)
        result = launch.launch(work, root, out, side)
        assert launch.sha(source) == before == launch.sha(chart)
        data = dict(side=side, chart=before, **result)
        if probe:
            data.update(
                cli=launch.sha(launch.CLI),
                desktop=launch.sha(Path(os.environ["PROBRAW_NATIVE_GUI"])),
                probe=launch.sha(launch.PROBE),
            )
        for r in data["series"]:
            r["sha256"] = launch.sha(out / r["file"])
        (out / "prueba.json").write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + "\n",
            encoding="utf8",
            newline="\n",
        )
        print(
            side,
            [(r["width"], r["scroll"], r["method"][:2]) for r in data["series"]],
            flush=True,
        )


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) not in (2, 3):
        raise SystemExit("SALIDA [SONDA]")
    run(*(Path(p).resolve() for p in sys.argv[1:]))
