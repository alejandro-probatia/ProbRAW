"""Exercise Ctrl+S, Save As, geometry, colour and destination safety in a private session."""

import argparse
import hashlib
import json
import os
import sys
import tempfile
from pathlib import Path

import numpy as np
import tifffile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from monitor import ejecutar as launch
from visor.abrir import fixture

A = "01_Muestra.dng"
B = "02_Azul.TIF"
C = "01_Muestra.png"
PRE = b"existing user's file\x00\x01"


def save(label, via, filename, **options):
    name = "02_DRV/" + filename if filename else ""
    actual = (
        str(Path(name).with_suffix(".png").as_posix())
        if name and not name.lower().endswith(".png")
        else name
    )
    return dict(label=label, via=via, path=name, png=actual, **options)


def cases(group):
    initial = [
        save("vacia", "menu", ""),
        {"label": "abrir", "photo": B},
        save("cancelar", "menu", ""),
        save("menu", "menu", "resultado.png"),
        save("atajo", "key", "tecla.png"),
        save("extension", "key", "sin extension"),
        save("mayusculas", "menu", "Cámara ñ.PNG"),
        save("sustituir", "key", "copia.original.jpeg"),
    ]
    edited = [
        {"label": "recorte", "photo": A},
        save("previa", "menu", "recortada.png"),
        save(
            "ajustar",
            "key",
            "color.png",
            edit={"brightness_ev": 28, "contrast": 21, "saturation": 33},
        ),
        save("real", "menu", "grande.png", button="Zoom 1:1"),
        save("ampliada", "key", "lupa.png", button="Ampliar"),
        save("girar", "menu", "giro.png", button="Girar derecha"),
        save("seleccion", "key", "pendiente.png", photo=B, immediate=True),
        save("completa", "menu", "cargada.png"),
        {"label": "volver", "photo": A},
        save("reabrir", "key", "otra.png", button="Zoom 1:1"),
    ]
    conflict = [
        {"label": "abrir", "photo": B},
        save("rechazar", "key", "existe.png"),
        save("aceptar", "menu", "existe.png", confirm=True),
        save("cambio", "key", "protegido.dat"),
        save("error", "menu", "directorio.jpg"),
        {"label": "png", "photo": C},
        {
            **save("original", "menu", ""),
            "path": "01_ORG/" + C,
            "png": "01_ORG/" + C,
            "confirm": True,
        },
    ]
    proxy = [
        {"label": "grande", "photo": "04_Grande.TIF"},
        save(
            "reducida",
            "key",
            "pequena.png",
            edit={"brightness_ev": 28, "contrast": 21, "saturation": 33},
        ),
        save("detalle", "menu", "completa.png", button="Zoom 1:1"),
        save("interrumpir", "key", "omitida.png", photo=B, immediate=True, switch=C),
        save("elegida", "key", "vigente.png"),
        {"label": "comparar", "button": "Zoom 1:1"},
        {"label": "regresar", "photo": "04_Grande.TIF"},
        {"label": "comprobar", "button": "Zoom 1:1"},
    ]
    return {
        "dialogo": initial,
        "edicion": edited,
        "destino": conflict,
        "rapida": proxy,
    }[group]


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def run(out, group, sides):
    launch.HERE = HERE
    launch.PROBE = HERE.parent / "target/functional-desktop/release" / launch.PROBE.name
    out = out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    spec = cases(group)
    record = {
        "plan": spec,
        "cli": sha(launch.CLI),
        "desktop": sha(Path(os.environ["PROBRAW_NATIVE_GUI"])),
        "probe": sha(launch.PROBE),
    }
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        work = Path(tmp).resolve()
        for side in sides:
            root = work / "Ensayo"
            original = fixture(root, True)
            if group == "rapida":
                path = root / "01_ORG/04_Grande.TIF"
                rgb = np.arange(960 * 1440 * 3, dtype=np.uint16).reshape((960, 1440, 3))
                tifffile.imwrite(path, rgb, photometric="rgb")
                original[path] = sha(path)
            for name in ("existe.png", "protegido.png"):
                (root / "02_DRV" / name).write_bytes(PRE)
            (root / "02_DRV/directorio.png").mkdir()
            (root / ".qa-png").write_text(
                json.dumps(spec, ensure_ascii=False), encoding="utf-8"
            )
            states = launch.launch(work, root, out, side)
            assert all(item["label"] in states for item in spec)
            changed = [
                str(f.relative_to(root).as_posix())
                for f, digest in original.items()
                if not f.exists() or sha(f) != digest
            ]
            record[side] = {
                "states": launch.clean(states, work),
                "changed": changed,
                "originals": {
                    f.relative_to(root).as_posix(): digest
                    for f, digest in original.items()
                },
                "outputs": {
                    f.name: sha(f) for f in (root / "02_DRV").iterdir() if f.is_file()
                },
            }
            for item in spec:
                if "via" in item:
                    state = record[side]["states"][item["label"]]
                    print(
                        side,
                        item["label"],
                        state["hits"],
                        state["dialogs"].get("proposed"),
                        len(state["messages"]),
                        state["status"][:75],
                        flush=True,
                    )
            print("changed", side, changed, flush=True)
            root.rename(work / ("run-" + side))
            (out / "ensayo.json").write_text(
                json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8"
            )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar Python sin -O")
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("out", type=Path)
    args.add_argument("group", choices=("dialogo", "edicion", "destino", "rapida"))
    args.add_argument("--side", choices=("python", "rust"))
    opts = args.parse_args()
    run(opts.out, opts.group, [opts.side] if opts.side else ["python", "rust"])
