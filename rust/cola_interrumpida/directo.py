"""Replay direct selection and folder development outside the persistent queue."""

import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
sys.path.insert(0, str(RUST))


def build(dest):
    # Import the instrumenter in its own process. The historical dataset also
    # has a module called sensor.
    from cola_interrumpida import sonda
    from sensor import compilar

    def controller(old):
        base = (RUST / "monitor/dialog.inc").read_text("utf8")
        at = base.index('    if(root.exists(".qa-cancel"))')
        return base[:at] + (RUST / "aplicar/dialog.inc").read_text("utf8") + base[at:]

    compilar.controller = controller
    compilar.RUST = sonda.RUST
    compilar.build(dest)


def run(dest, out, manual):
    from aplicar import acciones

    test = acciones.ejecutar
    test.PROBE = dest / test.PROBE.name
    for name in ("c2pa", "native"):
        if not (dest / name).exists():
            shutil.copytree(test.CLI.parent / name, dest / name)
    os.environ["PATH"] = str(test.CLI.parent) + os.pathsep + os.environ["PATH"]
    out.mkdir(parents=True)
    base = Path("tmp") if os.name == "nt" else Path("/dev/shm")
    base.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=base, prefix="qa-dir-") as d:
        folder = Path(d).resolve() / "out"
        code = acciones.compare(folder, manual, acciones)
        data = json.loads((folder / "report.json").read_bytes())
        data["strict_exit"] = code
        data["desktop"] = test.sha(Path(os.environ["PROBRAW_NATIVE_GUI"]))
        for side in ("python", "rust"):
            source = folder / f"{side}-monitor.png"
            shutil.copyfile(source, out / source.name)
        (out / "resultado.json").write_text(
            json.dumps(data, indent=2, ensure_ascii=False) + "\n",
            encoding="utf8",
            newline="\n",
        )
        print(data["rust"]["states"]["monitor"]["tasks"], code, flush=True)
        return code


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) not in (2, 4):
        raise SystemExit("SONDA [SALIDA perfil|manual]")
    dest = Path(sys.argv[1]).resolve()
    if len(sys.argv) == 2:
        build(dest)
    else:
        assert sys.argv[3] in ("manual", "perfil")
        raise SystemExit(
            run(dest, Path(sys.argv[2]).resolve(), sys.argv[3] == "manual")
        )
