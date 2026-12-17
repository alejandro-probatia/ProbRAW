"""Check both backends on a disposable copy of the repository's specific NEF.
Only sizes, hashes and measurements leave the temporary workspace.
"""

import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

from probar import RUST, launch

from probraw.session import create_session

PLAN = [
    {"label": "abrir", "photo": "Camara.NEF"},
    {"label": "real", "button": 4},
    {"label": "estrecha", "width": 602},
    {"label": "amplia", "button": 1},
    {"label": "restaurar", "button": 1},
    {"label": "doble", "button": 0},
    {"label": "doble_real", "button": 4},
    {"label": "volver", "button": 0},
    {"label": "encaje", "button": 5},
]
SOURCE = "6fcf5d4079368f7a2ac1c4c9b7638b524bcfe83c8209a2a91d3afed5d12e8cc7"


def run(dest, side, ascii_only=False):
    source = RUST.parent / "testdata/raw/batch/AMG_20190709_TRASIEGO_0004.NEF"
    assert launch.sha(source) == SOURCE
    dest.mkdir(exist_ok=True, parents=True)
    result = dest / (side + ".json")
    assert side in ("python", "rust") and not result.exists()
    launch.PROBE = RUST / "target/escala-nef/release" / launch.PROBE.name
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        work = Path(tmp).resolve()
        output = work / "out"
        output.mkdir()
        root = work / ("Sesion" if ascii_only else "Sesión")
        if ascii_only and not str(root).isascii():
            raise ValueError("Use un directorio temporal ASCII para este control.")
        folder = root / "01_ORG"
        folder.mkdir(parents=True)
        (root / ".qa-monitor").touch()
        (root / ".qa-nef").touch()
        create_session(root, name="Escala", queue=[], state={})
        image = folder / "Camara.NEF"
        shutil.copyfile(source, image)
        (root / ".escala").write_text(json.dumps(PLAN), encoding="utf8")
        data = launch.launch(work, root, output, side)
        for path in output.glob("*.log"):
            # Keep diagnostics with local test output, separate from the receipts.
            shutil.copyfile(path, dest / (side + "-" + path.name))
        assert len(data) == len(PLAN)
        assert not list(output.glob("*.png"))
        assert launch.sha(image) == launch.sha(source) == SOURCE
        proof = {"source": SOURCE, "plan": PLAN, "states": data}
        if ascii_only:
            proof["control"] = "Sesion"
        if side == "rust":
            proof.update(
                probe=launch.sha(launch.PROBE),
                desktop=launch.sha(Path(os.environ["PROBRAW_NATIVE_GUI"])),
                cli=launch.sha(launch.CLI),
            )
        result.write_text(
            json.dumps(proof, ensure_ascii=False, indent=2) + "\n",
            encoding="utf8",
            newline="\n",
        )
        for name, s in data.items():
            v = s["result"]
            print(name, v["image"], round(v["scale"], 5), s["zoom"], v.get("different"))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Sin -O")
    if len(sys.argv) != 3 and (len(sys.argv) != 4 or sys.argv[3] != "--ascii"):
        raise SystemExit("camara.py DESTINO python|rust [--ascii]")
    run(Path(sys.argv[1]).resolve(), sys.argv[2], len(sys.argv) == 4)
