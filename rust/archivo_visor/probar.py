"""Exercise the active file, thumbnail, visible label and rendered pixels."""

import hashlib
import json
import os
import shutil
import sys
from pathlib import Path

import numpy as np
import tifffile
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from monitor import ejecutar as launch

FILES = [
    "A-error.tiff",
    "B ñ.tiff",
    "C toma de control y referencia 02.tiff",
    "D & 03.tiff",
]
PLAN = [
    ["inicio_amplia", "width", 1800],
    ["inicio_estrecha", "width", 1280],
    ["inicio_corta", "width", 1366],
    ["inicio", "width", 1440],
    ["primera_mala", "select", 0],
    ["primera", "select", 1],
    ["fallo", "select", 0],
    ["recuperada", "select", 2],
    ["doble", "add", 1],
    ["restante", "remove", 2],
    ["ninguna", "clear", 0],
    ["otra", "select", 3],
    ["anular", "cancel", 1],
    ["rapida", "switch", 1],
    ["durante", "reading", 1],
    ["detener", "stop", 3],
    ["volver", "select", 1],
    ["estrecha", "width", 1280],
    ["corta", "width", 1366],
    ["normal", "width", 1440],
    ["amplia", "width", 1800],
    ["larga", "select", 2],
    ["larga_normal", "width", 1440],
    ["larga_estrecha", "width", 1280],
    ["larga_volver", "width", 1800],
    ["larga_fallo", "select", 0],
    ["distinta", "select", 3],
    ["final", "width", 1440],
]


def generate(root):
    root.mkdir(parents=True)
    (root / ".qa-monitor").touch()
    (root / ".plan").write_text(json.dumps(PLAN), encoding="utf8")
    folder = root / "Tomas"
    folder.mkdir()
    (folder / FILES[0]).write_bytes(b"II*\x00\x08\x00\x00\x00")
    y, x = np.indices((240, 360))
    for i, name in enumerate(FILES[1:]):
        ramp = np.stack((x % 256, y % 256, (x + y) % 256), axis=-1)
        tifffile.imwrite(
            folder / name,
            np.roll(ramp, i, axis=-1).astype(np.uint8),
            photometric="rgb",
            metadata=None,
        )


def picture(path):
    with Image.open(path) as im:
        return {
            "size": im.size,
            "rgb": hashlib.sha256(im.convert("RGB").tobytes()).hexdigest(),
        }


def main(base, out, probe=None):
    launch.HERE = HERE
    root = base / "Sesión"
    if not root.exists():
        generate(root)
    assert json.loads((root / ".plan").read_bytes()) == PLAN
    side = "rust" if probe else "python"
    if probe:
        launch.PROBE = probe / launch.PROBE.name
        if not (probe / "native").exists():
            shutil.copytree(launch.CLI.parent / "native", probe / "native")
        os.environ["PATH"] = str(launch.CLI.parent) + os.pathsep + os.environ["PATH"]
    work = out / "privado"
    work.mkdir(parents=True)

    def originals():
        return {
            p.name: launch.sha(p)
            for p in sorted((root / "Tomas").iterdir())
            if p.is_file()
        }

    source = originals()
    assert list(source) == FILES
    if probe:
        from functional.closure.sensor import make_dng

        raw = out / "Cartas"
        raw.mkdir()
        for id_, name in enumerate(("A.dng", "B.dng")):
            make_dng(raw / name, clipped=bool(id_))
        original = {p.name: launch.sha(p) for p in raw.iterdir()}
    result = launch.launch(work, root, out, side)
    assert originals() == source
    assert set(result) == {s[0] for s in PLAN}
    meta = {"originals": source, "states": result}
    if probe:
        meta.update(
            probe=launch.sha(launch.PROBE),
            cli=launch.sha(launch.CLI),
            desktop=launch.sha(Path(os.environ["PROBRAW_NATIVE_GUI"])),
        )
    if probe:
        edit = json.loads((out / "revelado.json").read_bytes())
        assert original == {p.name: launch.sha(p) for p in raw.glob("*.dng")}
        edit["originals"] = original
        edit["files"] = {}
        for p in raw.glob("*.probraw.json"):
            info = json.loads(p.read_bytes())
            edit["files"][p.name] = {
                "document": launch.sha(p),
                "source": info["source"].get("sha256"),
                "sharpen": info["detail_adjustments"]["sharpen"],
            }
        edit["image"] = launch.sha(out / "edicion.png")
        meta["edit"] = edit
    for key, state in result.items():
        f = out / (key + ".png")
        state["pixels"] = picture(f) if f.exists() else None
        state["screenshot"] = launch.sha(out / (key + "-barra.png"))
        for k in ("label", "accessible", "tip", "copy"):
            if k not in state:
                continue
            s = state[k]
            for value in (str(root), root.as_posix()):
                if s.startswith(value):
                    s = "$ROOT" + s[len(value) :]
            state[k] = s
        state["status"] = (
            state["status"]
            .replace(str(root), "$ROOT")
            .replace(root.as_posix(), "$ROOT")
        )
        state["dialog"] = [
            s.replace(str(root), "$ROOT").replace(root.as_posix(), "$ROOT")
            for s in state["dialog"]
        ]
    (out / "resultado.json").write_text(
        json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf8"
    )
    print(side, len(result))


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) not in (3, 4):
        raise SystemExit("DATOS SALIDA [SONDA]")
    main(*(Path(p).resolve() for p in sys.argv[1:]))
