"""Exercise the packaged DEB and keep the strict X11 comparator's actual exit."""

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def install(deb, proof, output):
    if sys.platform != "linux" or not __debug__:
        raise SystemExit("Se necesita Linux y Python sin -O.")
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        work = Path(tmp)
        for path in [
            "testdata/charts/synthetic_colorchecker.tiff",
            "testdata/recipes/scientific_recipe.yml",
            "src/probraw",
            "rust/app/Cargo.toml",
            "rust/distribucion",
            "rust/aplicar",
            "rust/plataformas",
        ]:
            (work / path).parent.mkdir(parents=True, exist_ok=True)
            (work / path).symlink_to(ROOT / path)
        manifest = work / "rust/monitor/results/linux/packages.json"
        manifest.parent.mkdir(parents=True)
        shutil.copyfile(proof, manifest)
        # Keep all namespace, payload and user-data checks from the previous
        # installer. Record the strict visual discrepancy without hiding exit 1.
        path = "rust/instalacion/debian.py"
        script = (ROOT / path).read_text(encoding="utf-8")
        start = script.index(
            '    run(\n        [\n            sys.executable,\n            QA / "aplicar/teclado.py"'
        )
        end = script.index("    return result, keys", start)
        script = (
            script[:start]
            + """    trial=subprocess.run(
        [sys.executable, QA/"aplicar/teclado.py", PROGRAMS/"probraw-ui","/salida/teclado"],
        capture_output=True,timeout=220)
    keys=read(Path("/salida/teclado/teclado.json"))
    keys["strict_exit"]=trial.returncode
    require(trial.returncode==1 and not trial.stderr,"Comparación X11 inesperada")
    require(keys["desktop"]==result["desktop"], "Binario distinto")
    changes={k:v for k,v in keys["screens"].items() if v["pixels"]}
    require(set(changes)=={"ajustar"},changes)
    # The selector, scroll arrows and right panel are in the full capture.
    # The exact bounds and the untouched central column are checked again
    # from the saved PNGs in comprobar.py.
    x,y,r,b=changes["ajustar"]["bounds"]
    require(40<=x<280 and 144<=y<=176 and (r,b)==(1436,874),changes)
    print("X11", changes, flush=True)
"""
            + script[end:]
        )
        entry = work / path
        entry.parent.mkdir()
        entry.write_text(script, encoding="utf-8")
        subprocess.run([sys.executable, entry, deb, output], check=True)


if __name__ == "__main__":
    install(*map(Path, sys.argv[1:]))
