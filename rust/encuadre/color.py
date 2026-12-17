"""Exercise the actual DNG editor at native scale and in the two-panel viewer."""

import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from detalle import color as suite
from detalle.color import CA, FOCUS, NOISE, A, T

STEPS = [
    ("inicio", "file", A),
    ("enfoque", "values", FOCUS),
    ("real", "button", "Zoom 1:1"),
    ("encuadre", "pan", None),
    ("primero", "drag", 55),
    ("segundo", "drag", 185),
    ("soltar", "release", None),
    ("reposo", "wait", 2450),
    ("precision", "precision", None),
    ("tercero", "drag", 86),
    ("cuarto", "drag", 149),
    ("liberar", "release", None),
    ("exacto", "wait", 2450),
    ("rueda", "wheel", 120),
    ("ruido", "values", NOISE),
    ("cromatica", "values", CA),
    ("deshacer", "undo", None),
    ("rehacer", "redo", None),
    ("guardar", "export", None),
    ("cambiar", "file", T),
    ("volver", "file", A),
    ("final", "export", None),
]
DUAL = [
    ("inicio", "file", A),
    ("comparar", "compare", None),
    ("real", "button", "Zoom 1:1"),
    ("izquierda", "leftpan", None),
    ("derecha", "pan", None),
    ("lupa", "leftwheel", 120),
    ("enfoque", "values", FOCUS),
    ("arrastre", "drag", 160),
    ("soltar", "release", None),
    ("reposo", "wait", 2450),
    ("encajar", "button", "Encajar"),
    ("arrastrefit", "drag", 172),
    ("soltarfit", "release", None),
    ("reposofit", "wait", 2450),
    ("guardar", "export", None),
    ("cerrar", "compare", None),
    ("resultado", "button", "Zoom 1:1"),
    ("final", "export", None),
]


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("out", type=Path)
    args.add_argument("--control", action="store_true")
    args.add_argument("--dual", action="store_true")
    args.add_argument(
        "--settled",
        action="store_true",
        help="Include the first high resolution reload and status timeout",
    )
    opts = args.parse_args()
    suite.HERE = suite.launch.HERE = HERE
    suite.launch.PROBE = (
        HERE.parent / "target/functional-encuadre/release" / suite.launch.PROBE.name
    )
    suite.LARGE = DUAL if opts.dual else STEPS
    if opts.settled:
        steps = suite.LARGE
        suite.LARGE = []
        for label, action, arg in steps:
            if label == "real":
                action = "full"
            if label == "reposo":
                arg = 4500
            suite.LARGE.append((label, action, arg))
            if label == "rueda":
                suite.LARGE.append(("aviso", "wait", 2400))
    return suite.compare(opts.out.resolve(), opts.control, True)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar Python sin -O")
    sys.exit(main())
