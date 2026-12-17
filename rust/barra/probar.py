"""Exercise the production toolbar and the unmodified beta at the same widths."""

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
from panel_mtf.probar import fixture

launch.HERE = HERE
launch.PROBE = RUST / "target/functional-desktop/release" / launch.PROBE.name


def plan():
    path = "Sesión de prueba con espacios y eñe/01_ORG/Carta de referencia para el visor · medición de color.tiff"
    for w in (
        420,
        440,
        480,
        520,
        540,
        550,
        560,
        570,
        580,
        590,
        599,
        600,
        601,
        602,
        603,
        610,
        618,
        619,
        620,
        625,
        626,
        627,
        630,
        637,
        638,
        639,
        640,
        650,
        656,
        657,
        658,
        660,
        676,
        677,
        678,
        688,
        720,
        800,
        940,
        1122,
    ):
        yield {
            "label": "w" + str(w),
            "width": w,
            "text": path,
            "scale": "100%",
            "capture": w in (420, 520, 602, 626, 688, 1122),
        }
    for i, w in enumerate((602, 420, 688, 1122, 625, 420, 602, 1122)):
        yield {
            "label": "z" + str(i),
            "width": w,
            "text": path if i % 2 == 0 else "Sin archivo seleccionado",
            "scale": "6400%" if i < 4 else "5%",
            "capture": i in (1, 6),
        }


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
            original = fixture(root, False)
            for name in ("Carta.dng", "Otra.dng"):
                image = root / "01_ORG" / name
                make_dng(image, clipped=name.startswith("Otra"))
                os.utime(image, ns=(1797336000000000000,) * 2)
                original[image] = launch.sha(image)
            mixed = root / "Mixta"
            mixed.mkdir()
            (mixed / "Incompleta.dng").write_bytes(b"II*\x00")
            (mixed / "Correcta.dng").write_bytes(
                (root / "01_ORG" / "Carta.dng").read_bytes() + b"\0\0"
            )
            original.update({path: launch.sha(path) for path in mixed.iterdir()})
            result.setdefault(
                "originals",
                {p.relative_to(root).as_posix(): h for p, h in original.items()},
            )
            assert result["originals"] == {
                p.relative_to(root).as_posix(): h for p, h in original.items()
            }
            (root / ".barra").write_text(
                json.dumps(steps, ensure_ascii=False), encoding="utf-8"
            )
            observations = launch.launch(work, root, out, side)
            assert all(launch.sha(path) == digest for path, digest in original.items())
            result[side] = launch.clean(observations, work)
            assert len(observations["states"]) == len(steps)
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

    from barra.revision import check_actions, check_sizes, read

    prior = HERE / "results" / ("windows" if os.name == "nt" else "linux")
    check_sizes(result, read(prior / "anterior.json"))
    check_actions(result, read(prior / "bloqueo.json"))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Sin -O")
    run(Path(sys.argv[1]))
