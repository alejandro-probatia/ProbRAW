"""Ejecutar la barra de caché en Qt fuera de pantalla dentro de una sesión desechable."""

import json
import os
import shutil
import sys
import tempfile
from argparse import ArgumentParser
from dataclasses import replace
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from aplicar import acciones
from monitor import ejecutar as launch

FIRST = [
    {"id": "sin_seleccion", "dir": "solo", "one": True},
    {"id": "tiff", "photo": "Azul.tiff", "one": True},
    {"id": "sin_raw"},
    {"id": "rechazar", "dir": "mixta", "yes": False},
    {"id": "cancelar", "width": 1280, "stop": "boton"},
    {"id": "continuar", "width": 1440, "capture": True},
    {"id": "repetir", "capture": True},
    {"id": "actual", "dir": "individual", "photo": "Prueba.dng", "one": True},
    {"id": "reusar", "one": True},
    {"id": "sustituir", "one": True, "replace": "mixta/02_Segunda.dng"},
]
NEXT = [
    {"id": "cambio", "dir": "mixta"},
    {"id": "confirmar", "yes": False, "clean": True},
    {"id": "intacta"},
    {"id": "limpiar", "clean": True},
    {"id": "escape", "width": 1800, "stop": "escape"},
    {"id": "reanudar"},
    {"id": "cacheada"},
]


def inventory(home):
    root = home / "ProbRAW/preview-v1"
    cells = {}
    for p in sorted(root.glob("*/image.tiff")):
        assert not p.is_symlink() and len(p.parent.name) == 64
        key = p.parent.name
        assert (p.parent / "sha256").read_text() == launch.sha(p)
        cells[key] = launch.sha(p)
    return cells


def prepare(root):
    acciones.fixture(root, True)
    raw = root / "01_ORG/01_Muestra.dng"
    for sub in ("mixta", "solo", "individual"):
        (root / sub).mkdir()
    for name in ("solo/Azul.tiff", "mixta/05_Azul.tiff"):
        shutil.copyfile(root / "01_ORG/02_Azul.TIF", root / name)
    for name in (
        "mixta/01_Primera.dng",
        "mixta/03_Tercera.dng",
        "individual/Prueba.dng",
    ):
        shutil.copyfile(raw, root / name)
    acciones.make_dng(root / "mixta/02_Segunda.dng", clipped=True)
    (root / "mixta/04_Dañada.dng").write_bytes(b"no dng")
    (root / "mixta/nota.txt").write_bytes(b"no imagen")
    for i, name in enumerate(("01_Primera.dng", "02_Segunda.dng", "03_Tercera.dng")):
        photo = root / "mixta" / name
        r = replace(
            acciones.recipe("prophoto_rgb", -0.25),
            libraw_bright=0.625 if i == 2 else 1.0,
        )
        acciones.write_raw_sidecar(
            photo, recipe=r, session_name="Aplicación directa", session_root=root
        )
    return root / "mixta/03_Tercera.dng.probraw.json"


def run(dest, probe):
    dest.mkdir(parents=True)
    launch.PROBE = probe / launch.PROBE.name
    os.environ["PATH"] = str(launch.CLI.parent) + os.pathsep + os.environ["PATH"]
    with tempfile.TemporaryDirectory(
        dir="tmp" if os.name == "nt" else "/dev/shm", prefix="qa-cv-"
    ) as tmp:
        work = Path(tmp).resolve()
        root = work / "Prueba"
        sidecar = prepare(root)
        home = work / "rust/.probraw"
        rec = {
            "desktop": launch.sha(Path(os.environ["PROBRAW_NATIVE_GUI"])),
            "probe": launch.sha(launch.PROBE),
            "cli": launch.sha(launch.CLI),
        }
        for phase, steps in enumerate([FIRST, NEXT]):
            if phase:
                d = json.loads(sidecar.read_bytes())
                assert d["recipe"]["libraw_bright"] == 0.625
                d["recipe"]["libraw_bright"] = 0.85
                acciones.write_json(sidecar, d)
                keep = [
                    home / "ProbRAW/thumbnails/fa/otro.png",
                    home / "ProbRAW/mtf-roi/fa" / ("fa" * 32 + ".npz"),
                    home / "ProbRAW/preview-v1/propio/notas.txt",
                ]
                remove = home / "ProbRAW/thumbnails/fa" / ("fa" * 32 + ".png")
                for p in keep + [remove]:
                    p.parent.mkdir(parents=True, exist_ok=True)
                    p.write_bytes(b"private synthetic")
            originals = {
                f: launch.sha(f)
                for sub in ("mixta", "solo", "01_ORG", "02_DRV")
                for f in (root / sub).rglob("*")
                if f.is_file()
            }
            part = dest / str(phase)
            part.mkdir()
            (root / ".cache-plan").write_text(json.dumps(steps), encoding="utf8")
            data = launch.launch(work, root, part, "rust", resume=bool(phase))
            assert all(launch.sha(f) == h for f, h in originals.items()), [
                f.name for f, h in originals.items() if launch.sha(f) != h
            ]
            rec[str(phase)] = {
                "inputs": {
                    p.relative_to(root).as_posix(): h for p, h in originals.items()
                },
                "states": launch.clean(data, work),
                "entries": inventory(home),
            }
            if phase:
                rec["cleanup"] = {
                    "keep": [f.read_bytes() == b"private synthetic" for f in keep],
                    "removed": not remove.exists(),
                }
            print(
                phase,
                [(row["id"], data[row["id"]]["after"]["status"]) for row in steps],
                flush=True,
            )
            (dest / "resultado.json").write_text(
                json.dumps(rec, ensure_ascii=False, indent=2) + "\n",
                encoding="utf8",
                newline="\n",
            )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O.")
    args = ArgumentParser()
    args.add_argument("dest", type=Path)
    args.add_argument("probe", type=Path)
    opts = args.parse_args()
    run(opts.dest.resolve(), opts.probe.resolve(strict=True))
