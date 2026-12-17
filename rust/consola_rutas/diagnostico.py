"""Diagnóstico posterior a la comparación estricta. Nunca modifica las huellas."""

import hashlib
import json
import sys
from pathlib import Path


def fields(a, b, path=""):
    if type(a) is not type(b):
        yield path
    elif isinstance(a, dict):
        if list(a) != list(b) and a.keys() == b.keys():
            yield path + ".<orden>"
        for key in sorted(a.keys() | b.keys()):
            name = f"{path}.{key}" if path else key
            if key in a and key in b:
                yield from fields(a[key], b[key], name)
            else:
                yield name
    elif isinstance(a, list) and len(a) == len(b):
        for i, (x, y) in enumerate(zip(a, b, strict=True)):
            yield from fields(x, y, f"{path}[{i}]")
    elif a != b:
        yield path


def inspect(paths, hashes, chart=False):
    raw = [p.read_bytes() for p in paths]
    assert [hashlib.sha256(item).hexdigest() for item in raw] == hashes
    if raw[0] == raw[1]:
        return []
    if chart:
        rows = [r.splitlines(keepends=True) for r in raw]
        diff = [(x, y) for x, y in zip(*rows, strict=True) if x != y]
        assert len(diff) == 1 and all(row.startswith(b'CREATED "') for row in diff[0])
        return ["CREATED"]
    return list(fields(*map(json.loads, raw))) or ["<formato>"]


def analyse(probes, direct):
    sides = ("python", "rust")
    result = {}
    for name, pair in json.loads((probes / "pruebas.json").read_bytes())[
        "cases"
    ].items():
        if not name.startswith(("meta-", "check-c2pa-")):
            continue
        paths = [probes / name / (s + ".stdout") for s in sides]
        r = inspect(paths, [pair[s]["stdout"] for s in sides])
        if name.startswith("meta-"):
            files = [probes / name / (s + "-metadata.json") for s in sides]
            out = inspect(
                files, [next(iter(pair[s]["outputs"].values())) for s in sides]
            )
            assert r == out
        result[name] = r
    for name, pair in json.loads((direct / "direct.json").read_bytes()).items():
        a, b = [pair[side]["outputs"] for side in sides]
        assert a.keys() == b.keys()
        for file in a:
            if a[file] != b[file]:
                paths = [direct / name / s / file for s in sides]
                result[name + "/" + file] = inspect(
                    paths, [a[file], b[file]], file.endswith(".ti3")
                )
    return result


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 4:
        raise SystemExit("PRUEBAS DIRECTA INFORME")
    probes, direct, out = map(Path, sys.argv[1:])
    out.write_text(
        json.dumps(analyse(probes, direct), ensure_ascii=False, indent=2) + "\n",
        encoding="utf8",
        newline="\n",
    )
