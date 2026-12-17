"""Expand the original CLI comparison with single arguments containing spaces.
Only help or argparse diagnostics are run in the subprocesses.
"""

import sys
import unicodedata
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "lotes"), str(HERE.parents[1] / "src")]
import arguments

standard = arguments.matrix


def extra(root):
    for name, p in root._subparsers._group_actions[0].choices.items():
        fields = [a for a in p._actions if a.option_strings and a.dest != "help"]
        for field in fields:
            option = field.option_strings[0]
            text = "Un dato = dos con ñ/á"
            yield [name, option + "=" + text, "--help"]
            yield [name, option + "=" + text, "--desconocido"]
            if field.nargs == 0:
                continue
            yield [name, option, "--help=texto con espacios"]
            if field.type in (int, float):
                yield [name, option + "=  ３_４ ", "--help"]
                yield [name, option + "= 1⅗ ", "--help"]
            for size in range(3, len(option)):
                prefix = option[:size]
                matches = [a for a in fields if a.option_strings[0].startswith(prefix)]
                if len(matches) == 1:
                    yield [name, prefix + "=" + text, "--help"]
                    break
        yield [name, "--unknown=dos palabras", "--help"]
        yield [name, "--help=con espacios"]
    for token in (
        "-1e9",
        "-.2",
        "-1.",
        "١٢٣",
        "  -٥_٦ ",
        "⅓",
        "Ⅳ",
        "＋９",
        "５ｅ１",
        "᠑.᠒e-๓",
        "¹²",
        "一",
        "٢__٣",
        "١_0",
        "１２_３.４_５",
        "１２.３",
        "1e١_٢",
        "-٠.٠",
        "-٣",
        "-٠_٢",
        "١e +٢",
        " 3 4 ",
    ):
        for style in ([token], ["=" + token]):
            for command, option in (
                ("auto-profile-batch", "--min-confidence"),
                ("batch-develop", "--workers"),
            ):
                args = (
                    [option + style[0]]
                    if style[0].startswith("=")
                    else [option, *style]
                )
                yield [command, *args, "--help"]
        yield [
            "detect-chart",
            "--manual-corners",
            token + ",0",
            "10,0",
            "10,10",
            "0,10",
            "--help",
        ]
    for cp in range(sys.maxunicode + 1):
        if unicodedata.decimal(chr(cp), None) != 0:
            continue
        seq = "".join(chr(cp + i) for i in range(10))
        yield ["batch-develop", "--tiff-workers", seq, "--help"]
        yield [
            "auto-profile-batch",
            "--min-confidence",
            "-" + seq[0] + "." + seq[1:],
            "--help",
        ]
    yield from (
        ["build-profile", "--camera=Test de cámara", "--lens=50 mm f/2.8"],
        ["build-profile", "--le=50 mm f/2.8", "--help"],
        ["build-profile", "--lens", "--cam=Cámara principal", "--help"],
        ["build-profile", "--camera", "--abc=nombre con espacios", "--help"],
        [
            "proof-keygen",
            "--public-key=sub carpeta/prueba.pem",
            "--passphrase=dos palabras",
        ],
        ["proof-keygen", "--private-key", "--public-key=prueba con espacios", "--help"],
        ["proof-keygen", "--private-key", "--p=opción ambigua", "--help"],
        ["raw-info", "--", "--fichero con espacios", "extra"],
        ["develop", "--recipe", "-archivo con espacios", "--help"],
        ["--help=una palabra"],
        ["--ver=texto no permitido"],
        ["-h=dos palabras"],
    )


def matrix(root):
    yield from standard(root)
    for args in extra(root):
        yield 80, args


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O")
    with patch.object(arguments, "matrix", matrix):
        sys.exit(arguments.main(Path(sys.argv[1]).resolve()))
