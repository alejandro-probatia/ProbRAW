"""Compare the five directory menu actions without invoking any external application."""

import argparse
import json
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from aplicar import acciones
from camara.recoger import images

MENU = ("elegida", "cancelar", "fallida", "retirada", "ausente")


def compare(out):
    out.mkdir(parents=True)
    run = acciones.ejecutar
    run.HERE = HERE
    result = {"cli": run.sha(run.CLI), "probe": run.sha(run.PROBE)}
    with tempfile.TemporaryDirectory(dir=out.parent, prefix="acciones-") as tmp:
        work = Path(tmp).resolve()
        root = work / "Ensayo"
        for side in ("python", "rust"):
            originals = acciones.fixture(root, False)
            (root / "Directorio ñ").mkdir()
            (root / ".qa-browser-menu").touch()
            states = run.launch(work, root, out, side)
            assert all(run.sha(p) == digest for p, digest in originals.items())
            result[side] = run.clean(states, work)
            root.rename(work / ("run-" + side))
    result["screens"] = {
        key: images(out, key, "python")
        for key in ["larga", "originales", *["menu-" + name for name in MENU]]
    }
    (out / "menu.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    for key in result["python"]:
        if result["python"][key] != result["rust"][key]:
            print("Distinto", key)
    differences = {k: v["pixels"] for k, v in result["screens"].items() if v["pixels"]}
    print("Ventanas y menús", len(result["screens"]), "Diferencias", differences)
    return int(bool(differences) or result["python"] != result["rust"])


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O")
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("out", type=Path)
    raise SystemExit(compare(args.parse_args().out.resolve()))
