"""Independent observation of unedited and restored frames."""

import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from recuperacion import probar as recovery


def steps(mode):
    if mode == "sesion":
        return recovery.PLAN
    files = [
        ("primera", "file", recovery.B),
        ("pausa", "open", None),
        ("espera", "open", None),
        ("otra", "file", recovery.C),
        ("editada", "file", recovery.A),
        ("volver", "file", recovery.B),
        ("reposo", "open", None),
    ]
    if mode == "limpias":
        return [files]
    if mode == "ajustes":
        return [
            [
                ("base", "file", recovery.B),
                (
                    "color",
                    "edit",
                    {"contrast": 22, "brightness_ev": 35, "saturation": -26},
                ),
                *[(f"espera{i}", "open", None) for i in range(1, 13)],
                ("salida", "export", None),
                ("otra", "file", recovery.C),
                ("reposo", "open", None),
                ("estable", "open", None),
                ("volver", "file", recovery.B),
                ("guardar", "export", None),
            ]
        ]
    if mode in ("zoom", "grande"):
        return [
            [
                ("base", "file", recovery.B),
                (
                    "color",
                    "edit",
                    {"contrast": 22, "brightness_ev": 35, "saturation": -26},
                ),
                ("real", "open", "Zoom 1:1"),
                ("segunda", "open", "Zoom 1:1"),
                ("encajar", "open", "Encajar"),
                ("otra", "file", recovery.C),
                ("otraReal", "open", "Zoom 1:1"),
                ("volver", "file", recovery.B),
                ("realReapertura", "open", "Zoom 1:1"),
                ("guardar", "export", None),
            ]
        ]
    if mode in ("detalle", "raster"):
        src = recovery.B if mode == "detalle" else "02_Azul.TIF"
        return [
            [
                ("base", "file", src),
                (
                    "color",
                    "edit",
                    {"contrast": 22, "brightness_ev": 35, "saturation": -26},
                ),
                ("real", "open", "Zoom 1:1"),
                ("segunda", "open", "Zoom 1:1"),
                ("editar", "edit", {"contrast": -17, "saturation": 39}),
                ("revisar", "open", None),
                ("acercar", "open", "Ampliar"),
                ("otraReal", "open", "Zoom 1:1"),
                ("encajar", "open", "Encajar"),
                ("nuevo", "edit", {"contrast": 10}),
                ("final", "open", "Zoom 1:1"),
                ("guardar", "export", None),
            ]
        ]
    raise ValueError(mode)


def raster_fixture(path, manual):
    import os

    import numpy as np
    import tifffile
    from detalle.color import api

    original = api.fixture(path, manual)
    photo = path / "01_ORG" / "02_Azul.TIF"
    image = np.arange(773 * 1147 * 3, dtype=np.uint16).reshape((773, 1147, 3))
    tifffile.imwrite(photo, image, photometric="rgb")
    os.utime(photo, ns=(1797336000000000000,) * 2)
    original[photo] = recovery.sha(photo)
    return original


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument(
        "mode",
        choices=("sesion", "limpias", "ajustes", "zoom", "grande", "detalle", "raster"),
    )
    args = parser.parse_args()
    recovery.HERE = HERE
    recovery.PLAN = steps(args.mode)
    if args.mode in ("grande", "raster"):
        from types import SimpleNamespace

        from detalle.color import large_fixture

        recovery.api = SimpleNamespace(**vars(recovery.api))
        recovery.api.fixture = (
            raster_fixture
            if args.mode == "raster"
            else (lambda path, _: large_fixture(path))
        )
    recovery.run(args.out)
