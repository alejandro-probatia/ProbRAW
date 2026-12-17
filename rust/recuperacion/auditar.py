"""Record session, sidecar, controls, full-window pixels and outputs separately."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def changes(a, b, path=""):
    if type(a) is type(b) is dict:
        return [
            s
            for k in sorted(a.keys() | b.keys())
            for s in (
                changes(a[k], b[k], path + "." + k)
                if k in a and k in b
                else [path + "." + k]
            )
        ]
    if type(a) is type(b) is list and len(a) == len(b):
        return [
            s
            for i, (l, r) in enumerate(zip(a, b, strict=True))
            for s in changes(l, r, f"{path}[{i}]")
        ]
    return [] if type(a) is type(b) and a == b else [path]


def compare(folder, name):
    a, b = [folder / (s + "-" + name) for s in ("python", "rust")]
    pair = {"python": sha(a), "rust": sha(b)}
    if a.suffix == ".json":
        left, right = (json.loads(p.read_bytes()) for p in (a, b))
        pair["fields"] = changes(left, right)
        return pair
    with Image.open(a) as ref, Image.open(b) as other:
        pair["sizes"] = [ref.size, other.size]
        if ref.size == other.size:
            mask = np.any(
                np.array(ref.convert("RGB")) != np.array(other.convert("RGB")), axis=2
            )
            pair["different"] = int(mask.sum())
            if mask.any():
                y, x = np.nonzero(mask)
                pair["bounds"] = [
                    int(x.min()),
                    int(y.min()),
                    int(x.max() + 1),
                    int(y.max() + 1),
                ]
    return pair


def audit(folder):
    record = json.loads((folder / "resumen.json").read_bytes())
    ref, candidate = record["python"], record["rust"]
    assert ref["sources"] == candidate["sources"]
    result = {"run": record, "steps": {}, "edits": {}}
    for i, plan in enumerate(record["plan"]):
        phase = folder / str(i)
        for label, _, _ in plan:
            a, b = [r["states"][label] for r in (ref, candidate)]
            assert set(a["controls"]) == set(b["controls"]) and len(a["controls"]) == 26
            assert a["source"] == b["source"] and a["count"] == b["count"]
            item = result["steps"][label] = {
                "controls": sorted(
                    k for k in a["controls"] if a["controls"][k] != b["controls"][k]
                ),
                "window": compare(phase, label + ".png"),
                "session": compare(phase, label + "-saved.json"),
            }
            assert (
                item["session"]["python"] == a["session"]
                and item["session"]["rust"] == b["session"]
            )
            if "report" in a:
                assert a["report"] == b["report"]

        def files(side, phase=phase):
            return {p.name[len(side) + 1 :] for p in phase.glob(side + "-*.dng.json")}

        assert files("python") == files("rust")
        for key in sorted(files("python") | {"exit.json"}):
            result["edits"][f"{i}/{key}"] = compare(phase, key)
    for label, view in result["steps"].items():
        if view["controls"]:
            print(label, view["controls"])
    for label, output in ref["outputs"].items():
        native = candidate["outputs"][label]
        assert output["verify"] == native["verify"] == 0
        assert output["bits"] == native["bits"] == 16
        assert output["pixels"] == native["pixels"] and output["sha"] == native["sha"]
    print(
        "Pasos",
        len(result["steps"]),
        "Ventanas iguales",
        sum(p["window"].get("different") == 0 for p in result["steps"].values()),
        "Documentos de sesión con cambios fuera de fechas",
        sum(
            any(not f.startswith(".metadata.") for f in p["session"]["fields"])
            for p in result["steps"].values()
        ),
    )
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.write_text(
        json.dumps(audit(args.folder), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
