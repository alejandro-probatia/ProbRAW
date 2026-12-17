"""Check the MTF measurements and exports on synthetic targets. Isolated Qt only."""

import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from mandos import probar as mandos
from monitor import ejecutar
from panel_mtf import probar as mtf


def run_mtf(out, kind, steps):
    ejecutar.HERE = mtf.HERE
    out.mkdir()
    result = {
        "plan": steps,
        "cli": ejecutar.sha(ejecutar.CLI),
        "desktop": ejecutar.sha(Path(os.environ["PROBRAW_NATIVE_GUI"])),
        "probe": ejecutar.sha(ejecutar.PROBE),
    }
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        work = Path(tmp).resolve()
        for side in ["python", "rust"]:
            root = work / "Ensayo"
            original = mtf.fixture(root, kind in ("mapeo", "panel"))
            (root / ".qa-mtf").write_text(
                json.dumps(steps, ensure_ascii=False), encoding="utf8"
            )
            states = ejecutar.launch(work, root, out, side)
            assert states.keys() == {s["label"] for s in steps}
            result[side] = {
                "states": ejecutar.clean(states, work),
                "originals": {p.name: d for p, d in original.items()},
                "changed": [
                    p.name
                    for p, d in original.items()
                    if not p.is_file() or ejecutar.sha(p) != d
                ],
                "outputs": {
                    f.name: ejecutar.sha(f)
                    for f in sorted((root / "02_DRV").iterdir())
                    if f.is_file()
                },
            }
            print(
                kind,
                side,
                result[side]["changed"],
                list(result[side]["outputs"]),
                flush=True,
            )
            root.rename(work / ("run-" + side))
    (out / "ensayo.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n",
        encoding="utf8",
        newline="\n",
    )
    assert (
        result["rust"]["originals"] == result["python"]["originals"]
        and not result["rust"]["changed"]
    )
    if kind == "medida":
        for step, filename in (("exportar", "ensayo.csv"), ("datos", "edición ñ.csv")):
            for side in ("python", "rust"):
                assert result[side]["outputs"][filename] == ejecutar.sha(
                    out / (side + "-" + step + ".bin")
                )


if __name__ == "__main__":
    if (
        len(sys.argv) != 3
        or not __debug__
        or os.getenv("QT_QPA_PLATFORM") != "offscreen"
    ):
        raise SystemExit("SALIDA SONDA (offscreen)")
    path, probe = (Path(p).resolve() for p in sys.argv[1:])
    path.mkdir(parents=True)
    controller = probe / ejecutar.PROBE.name
    assert controller.is_file()
    source = ejecutar.CLI.parent / "native"
    if not (probe / "native").exists():
        shutil.copytree(source, probe / "native")

    def native(folder):
        return {
            f.relative_to(folder).as_posix(): ejecutar.sha(f)
            for f in folder.rglob("*")
            if f.is_file()
        }

    libraries = native(source)
    assert libraries and native(probe / "native") == libraries
    (path / "libraries.json").write_text(
        json.dumps(libraries, indent=2) + "\n", encoding="utf8", newline="\n"
    )
    previous = ejecutar.launch

    def launch(*args, **kwargs):
        ejecutar.PROBE = controller
        return previous(*args, **kwargs)

    ejecutar.launch = launch
    for side in ("python", "rust"):
        mandos.run(path / side, side)
    for kind, steps in mtf.cases().items():
        run_mtf(path / kind, kind, steps)
