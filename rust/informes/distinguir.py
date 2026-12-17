"""Locate byte differences without modifying either the reports or the reference."""

import argparse
import hashlib
import json
from pathlib import Path


def delta(a, b, path=""):
    if type(a) is not type(b):
        yield path
    elif isinstance(a, dict):
        if a.keys() == b.keys() and list(a) != list(b):
            yield path + "/@order"
        for k in dict.fromkeys([*a, *b]):
            key = "<manifest>" if path.endswith("/manifests") else k
            child = path + "/" + key
            if k in a and k in b:
                yield from delta(a[k], b[k], child)
            else:
                yield child
    elif isinstance(a, list):
        if len(a) != len(b):
            yield path + "/@length"
        for i, (x, y) in enumerate(zip(a, b)):
            yield from delta(x, y, path + "/" + str(i))
    elif a != b:
        yield path


def inspect(a, b):
    if a == b:
        return []
    if a.startswith(b"CTI3") and b.startswith(b"CTI3"):
        lines = list(
            zip(a.splitlines(keepends=True), b.splitlines(keepends=True), strict=True)
        )
        changes = [(x, y) for x, y in lines if x != y]
        assert len(changes) == 1 and all(
            line.startswith(b'CREATED "') for line in changes[0]
        )
        return ["CREATED"]
    return list(delta(json.loads(a), json.loads(b))) or ["/@serialization"]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def measure(folder, direct, repeated):
    cases = json.loads(direct.read_bytes())
    measures = {}
    series = {}
    for side in ("python", "actual", "anterior"):
        src = repeated / ("m2" + side)
        index = json.loads((src / "record.json").read_bytes())["cases"]
        seq = []
        reports = []
        for i, entry in enumerate(index["ext-meta-signed"]):
            root = src / "ext-meta-signed" / str(i)
            raw = (root / "meta.json").read_bytes()
            out = (root / "stdout").read_bytes()
            assert sha(raw) == entry["report"] and sha(out) == entry["stdout"]
            assert not list(delta(json.loads(out), json.loads(raw)))
            reports.append(raw)
            seq.append(inspect(reports[0], raw))
        series[side] = seq
    for case in index:
        row = cases[case]
        changed = measures[case] = {}
        assert row["python"]["outputs"].keys() == row["rust"]["outputs"].keys()
        for key in ["stdout", *row["python"]["outputs"]]:
            pair = []
            for side in ("python", "rust"):
                path = side + ".stdout" if key == "stdout" else side + "/" + key
                data = (folder / case / path).read_bytes()
                expected = (
                    row[side]["stdout"]
                    if key == "stdout"
                    else row[side]["outputs"][key]
                )
                assert sha(data) == expected, (case, side, key)
                pair.append(data)
            changed[key] = inspect(*pair)
    return {"direct": measures, "repeats": series}


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O.")
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("folder", "direct", "repeated", "out"):
        p.add_argument(name, type=Path)
    args = p.parse_args()
    result = measure(args.folder, args.direct, args.repeated)
    with args.out.open("x", encoding="utf8", newline="\n") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
