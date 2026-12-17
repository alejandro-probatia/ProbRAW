"""Build a local contact sheet with the unchanged captures from the short viewports."""

import argparse
import base64
import hashlib
import json
import struct
from pathlib import Path

HERE = Path(__file__).resolve().parent
HTML = "ProbRAW-compacto.html"
TEMPLATE = HERE.parent / "altura/pantallas.html"
PAGES = {
    "0": "Sesión",
    "1": "Ajustar / Aplicar",
    "2": "Cola de revelado",
    "3": "Carta abierta",
    "5": "Color y contraste",
    "6": "Nitidez",
    "7": "RAW y exportación",
    "session": "Inicio del formulario",
    "paths": "Última ruta de la sesión",
    "detail": "Seleccionar un borde",
    "settings": "Último ajuste de nitidez",
    "samples": "Cuentagotas Lab",
    "samplesEnd": "Limpiar tomas",
    "queue": "Volver a la cola",
}


def sources():
    for os_name, base in (("windows", ""), ("linux", "ubuntu/")):
        data = HERE / "results" / os_name
        records = json.loads((data / "visual.json").read_bytes())
        tested = json.loads((data / "prueba.json").read_bytes())
        for size in ("1366x768", "1280x700"):
            actual = next(
                row["compact"]
                for row in records.values()
                if row.get("compact", {}).get("requested") == size
            )
            for page, sha in actual["images"].items():
                yield (
                    os_name,
                    size,
                    page,
                    sha,
                    base + os_name + "/" + size + "/rust-" + page + ".png",
                )
            for key in PAGES:
                if key.isdigit():
                    continue
                file = "rust-" + size.split("x")[1] + "-" + key + ".png"
                yield (
                    os_name,
                    size,
                    key,
                    tested["captures"][file],
                    base + "final/" + file,
                )


def render(out, source=None):
    marker = "/* CAPTURES */"
    template = TEMPLATE.read_text(encoding="utf-8")
    before, after = template.split(marker)
    cache = {}
    if source is None:
        document = out.read_text(encoding="utf-8")
        assert document.startswith(before) and document.endswith(after)
        cache = json.loads(document[len(before) : -len(after)])
    data = {}
    for os_name, size, page, sha, path in sources():
        code = f"{os_name}/{size}/{page}"
        if source is not None:
            content = (source / path).read_bytes()
        else:
            content = base64.b64decode(cache[code][1], validate=True)
        assert hashlib.sha256(content).hexdigest() == sha
        assert content[:8] == b"\x89PNG\r\n\x1a\n"
        assert struct.unpack(">II", content[16:24]) == tuple(map(int, size.split("x")))
        data[code] = [PAGES[page], base64.b64encode(content).decode("ascii")]
    assert len(data) == 56
    if source is None:
        assert cache == data
    else:
        with out.open("x", encoding="utf-8", newline="\n") as f:
            f.write(
                before
                + json.dumps(data, ensure_ascii=False, separators=(",", ":"))
                + after
            )
    print("56 capturas compactas verificadas en dos plataformas.")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Sin -O")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    opts = parser.parse_args()
    render(opts.output, opts.source)
    render(opts.output)
