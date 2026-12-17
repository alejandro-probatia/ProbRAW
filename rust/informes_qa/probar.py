"""Ejecuta la beta o una sonda sin cambiar las rutas ni los informes de entrada."""

import json
import os
import shutil
import sys
from pathlib import Path

from casos import CASES, HERE, digest, launch, save


def run(base, out, probe=None):
    launch.HERE = HERE
    side = "rust" if probe else "python"
    if probe:
        launch.PROBE = probe / launch.PROBE.name
        if not (probe / "native").exists():
            shutil.copytree(launch.CLI.parent / "native", probe / "native")
        os.environ["PATH"] = str(launch.CLI.parent) + os.pathsep + os.environ["PATH"]
    out.mkdir(parents=True)
    root = base / "Ensayo"
    original = {p.name: launch.sha(p) for p in (root / "Comparación").iterdir()}
    work = out / "privado"
    work.mkdir()
    result = launch.launch(work, root, out, side)
    assert original == {p.name: launch.sha(p) for p in (root / "Comparación").iterdir()}
    extra = result.pop("diagnostico", None)
    assert result.keys() == CASES.keys()
    meta = {"originals": original, "cases": {}}
    if probe:
        meta.update(
            probe=launch.sha(launch.PROBE),
            cli=launch.sha(launch.CLI),
            desktop=launch.sha(Path(os.environ["PROBRAW_NATIVE_GUI"])),
        )
    if extra:
        for k in ("text", "panel"):
            value = extra[k].encode("utf-8")
            (out / ("diagnostico-" + k + ".txt")).write_bytes(value)
            extra[k] = digest(value)
        meta["diagnostico"] = extra
    for case, data in result.items():
        for field in ("detail", "output"):
            if field in data:
                path = out / (case + "-" + field + ".txt")
                path.write_bytes(data[field].encode("utf-8"))
                data[field] = launch.sha(path)
        data["current"] = Path(data["current"]).resolve() == root
        data["folder"] = Path(data["folder"]).resolve() == root
        meta["cases"][case] = data
    meta["images"] = {p.name: launch.sha(p) for p in sorted(out.glob("*.png"))}
    save(out / "resultado.json", meta)
    print(json.dumps(meta["cases"]["tres"], ensure_ascii=False))


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) not in (3, 4):
        raise SystemExit("DATOS SALIDA [SONDA]")
    run(*(Path(s).resolve() for s in sys.argv[1:]))
