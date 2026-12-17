"""Test the explorer and real refresh actions in an isolated application process."""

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


def run(out, side):
    launch.HERE = HERE
    launch.PROBE = RUST / "target/functional-detalle/release" / launch.PROBE.name
    out = out.resolve()
    out.mkdir(parents=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        work = Path(tmp)
        root = work / "Ensayo"
        series = root / "Originales"
        series.mkdir(parents=True)
        for name in (
            "Antes",
            "Retirar",
            "Originales/Antes",
            "Originales/Retirar",
            "Otra/Anterior",
        ):
            (root / name).mkdir(parents=True)
        (root / ".qa-monitor").touch()
        (root / ".qa-unidades").touch()
        chart = RUST.parent / "testdata/charts/synthetic_colorchecker.tiff"
        source = series / "Carta.tiff"
        shutil.copyfile(chart, source)
        before = launch.sha(chart)
        result = launch.launch(work, root, out, side)
        assert launch.sha(source) == before == launch.sha(chart)
        data = dict(side=side, chart=before, **result)
        if side == "rust":
            data.update(
                cli=launch.sha(launch.CLI),
                desktop=launch.sha(Path(os.environ["PROBRAW_NATIVE_GUI"])),
                probe=launch.sha(launch.PROBE),
            )
        (out / "prueba.json").write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
            newline="\n",
        )
        print(
            side,
            "actualizaciones",
            [(k, v["root"], v["child"]) for k, v in data["tree"].items()],
            flush=True,
        )
        print(
            "Anchos de Actualizar",
            [
                (row["page"][2], row["refresh"][2], row["needed"])
                for row in data["sizes"]
            ],
        )


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 3 or sys.argv[2] not in ("rust", "python"):
        raise SystemExit("Sin -O. DESTINO (python | rust)")
    run(Path(sys.argv[1]), sys.argv[2])
