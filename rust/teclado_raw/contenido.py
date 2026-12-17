"""Comparación completa de las mochilas sin publicar rutas de los equipos de ensayo."""

import hashlib
import json
import sys
from pathlib import Path

NAMES = ["MTF", "Color", "Conjunto"]


def differences(a, b, field=""):
    if type(a) is type(b):
        if isinstance(a, dict):
            assert a.keys() == b.keys(), field
            for key in sorted(a):
                yield from differences(
                    a[key], b[key], f"{field}.{key}" if field else key
                )
            return
        if isinstance(a, list):
            assert len(a) == len(b), field
            for first, second in zip(a, b, strict=True):
                yield from differences(first, second, field + "[]")
            return
        if a == b:
            return
    delta = abs(a - b) if type(a) is type(b) is float else None
    yield field, delta


def compare(left, right):
    pairs = {}
    for name in NAMES:
        a, b = [(folder / (name + ".json")).read_bytes() for folder in (left, right)]
        fields = {}
        for path, delta in differences(json.loads(a), json.loads(b)):
            record = fields.setdefault(path, {"count": 0})
            record["count"] += 1
            if delta is not None:
                record["max_abs"] = max(record.get("max_abs", 0), delta)
        pairs[name] = {
            "hashes": [hashlib.sha256(data).hexdigest() for data in (a, b)],
            "same_bytes": a == b,
            "differences": fields,
        }
    return pairs


def run(win_before, win_now, linux_before, linux_now, output):
    report = {
        "windows": compare(win_before, win_now),
        "linux": compare(linux_before, linux_now),
        "cross": compare(win_now, linux_now),
    }
    with output.open("x", encoding="utf8", newline="\n") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
        f.write("\n")


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 6:
        raise SystemExit(
            "WINDOWS_ANTES WINDOWS_ACTUAL LINUX_ANTES LINUX_ACTUAL SALIDA.json"
        )
    run(*(Path(s) for s in sys.argv[1:]))
