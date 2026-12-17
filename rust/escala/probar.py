"""Exercise the production viewer and the unmodified beta at the same widths."""

import hashlib
import json
import os
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
sys.path.insert(0, str(RUST))
from functional.closure.sensor import make_dng
from monitor import ejecutar as launch

launch.HERE = HERE
launch.PROBE = RUST / "target/functional-desktop/release" / launch.PROBE.name


def plan():
    yield {"label": "encaje", "photo": "Patrón.tiff"}
    yield {"label": "base", "width": 900}
    yield {"label": "real", "button": 4, "capture": True}
    yield {"label": "estrecha", "width": 602, "capture": True}
    yield {"label": "dosfilas", "width": 420}
    yield {"label": "enfocar", "button": 1, "capture": True}
    yield {"label": "restaurar", "button": 1}
    yield {"label": "impar", "width": 601}
    yield {"label": "comparar", "button": 0, "capture": True}
    yield {"label": "comparar_real", "button": 4, "capture": True}
    yield {"label": "comparar_ancha", "width": 899}
    yield {"label": "comparar_baja", "size": [1366, 900]}
    yield {"label": "volver", "button": 0}
    yield {"label": "grande", "size": [1800, 1020]}
    yield {"label": "girar", "button": 6, "capture": True}
    yield {"label": "desgirar", "button": 7}
    yield {"label": "reiniciar", "button": 4}
    yield {"label": "ampliar", "button": 3}
    yield {"label": "manual", "width": 602}
    yield {"label": "ajustar", "button": 5}
    yield {"label": "ajustar_ancha", "width": 900}
    yield {"label": "pequena", "photo": "Mini.tiff"}
    yield {"label": "pequena_real", "button": 4, "capture": True}
    yield {"label": "pequena_estrecha", "width": 420}
    yield {"label": "pequena_ancha", "width": 900}
    yield {"label": "otra", "photo": "Patrón.tiff", "capture": True}
    yield {"label": "otra_real", "button": 4}
    yield {"label": "otra_mini", "photo": "Mini.tiff"}
    yield {"label": "mini_real", "button": 4}
    yield {"label": "mini_reducir", "button": 2, "capture": True}
    yield {"label": "mini_ampliar", "button": 3}
    yield {"label": "mini_ajuste", "button": 5}
    yield {"label": "raw", "photo": "Carta.dng"}
    yield {"label": "raw_real", "button": 4, "capture": True}
    yield {"label": "raw_estrecha", "width": 602}
    yield {"label": "raw_par", "button": 0}
    yield {"label": "raw_par_real", "button": 4}
    yield {"label": "raw_sola", "button": 0}
    yield {"label": "raw_ajuste", "button": 5}
    yield {"label": "raw_encaje", "width": 899}


def fixture(root):
    import numpy as np
    import tifffile

    from probraw.session import create_session

    (root / "01_ORG").mkdir(parents=True)
    (root / ".qa-monitor").touch()
    create_session(root, name="Escala", queue=[], state={})
    for filename, h, w in (("Patrón.tiff", 960, 1440), ("Mini.tiff", 12, 16)):
        y, x = np.indices((h, w))
        rgb = (np.stack((x + 3 * y, x * 27 - y, x + 7 * y), axis=2) % 176 + 48).astype(
            np.uint8
        )
        tifffile.imwrite(
            root / "01_ORG" / filename, rgb, photometric="rgb", metadata=None
        )
    make_dng(root / "01_ORG/Carta.dng")
    for name in (root / "01_ORG").iterdir():
        os.utime(name, ns=(1797336000000000000,) * 2)
    return {p: launch.sha(p) for p in (root / "01_ORG").iterdir()}


def run(out):
    out = out.resolve()
    out.mkdir(parents=True)
    steps = list(plan())
    result = {
        "plan": steps,
        "desktop": launch.sha(Path(os.environ["PROBRAW_NATIVE_GUI"])),
        "cli": launch.sha(launch.CLI),
        "probe": launch.sha(launch.PROBE),
    }
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        work = Path(tmp).resolve()
        for side in ("python", "rust"):
            root = work / "Ensayo"
            original = fixture(root)
            result.setdefault(
                "originals",
                {p.relative_to(root).as_posix(): h for p, h in original.items()},
            )
            assert result["originals"] == {
                p.relative_to(root).as_posix(): h for p, h in original.items()
            }
            (root / ".escala").write_text(
                json.dumps(steps, ensure_ascii=False), encoding="utf-8"
            )
            observations = launch.launch(work, root, out, side)
            assert all(launch.sha(path) == digest for path, digest in original.items())
            result[side] = launch.clean(observations, work)
            assert len(observations) == len(steps)
            root.rename(work / ("run-" + side))
            print(side, len(steps), flush=True)
    result["images"] = {
        f.name: hashlib.sha256(f.read_bytes()).hexdigest()
        for f in sorted(out.glob("*.png"))
    }
    (out / "record.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n",
        encoding="utf8",
        newline="\n",
    )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Sin -O")
    run(Path(sys.argv[1]))
