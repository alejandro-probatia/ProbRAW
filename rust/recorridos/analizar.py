"""Locate differences without modifying or normalizing the evidence."""

import argparse
import json
import sys
from pathlib import Path

from comparar import files, sha


def paths(a, b, path=""):
    if type(a) is not type(b):
        return [path]
    if isinstance(a, list) and len(a) == len(b):
        return [
            key
            for i, (l, r) in enumerate(zip(a, b, strict=True))
            for key in paths(l, r, path + "." + str(i))
        ]
    if isinstance(a, dict) and set(a) == set(b):
        order = [path + ".order"] if list(a) != list(b) else []
        # Instance identifiers in the signed manifest are private to the trial.
        return order + [
            key
            for k in a
            for key in paths(
                a[k],
                b[k],
                path + (".<manifest>" if k.startswith("urn:c2pa:") else "." + k),
            )
        ]
    return [] if a == b else [path]


def details(before, after, prior_cli, current_cli):
    runs = json.loads((after / "direct.json").read_bytes())
    original = json.loads((before / "direct.json").read_bytes())
    assert runs.keys() == original.keys()
    inputs = files(after / "ext-raw/rust/data")
    assert inputs
    obj = {
        "charts": {},
        "differences": {},
        "previous_cli": sha(prior_cli),
        "cli": sha(current_cli),
        "inputs": inputs,
    }
    for run in (before, after):
        for name in runs:
            assert files(run / name / "rust/data") == inputs, name
    for name, pair in runs.items():
        a, b = pair["python"], pair["rust"]
        for side, v in pair.items():
            assert not v["changed"]
            for stream in ("stdout", "stderr"):
                assert sha(after / name / (side + "." + stream)) == v[stream]
            for file, digest in v["outputs"].items():
                assert sha(after / name / side / file) == digest
        if name.startswith("ext-chart-") and a["status"] == 0:
            dt = json.loads((after / name / "python/det.json").read_bytes())
            assert a == b and set(a["outputs"]) == {"overlay.png", "det.json"}
            obj["charts"][name] = {
                "mode": dt["detection_mode"],
                "patches": len(dt["patches"]),
                "rotation": any(
                    "rotacion corregida automaticamente" in w for w in dt["warnings"]
                ),
            }
        if a == b:
            continue
        assert a["status"] == b["status"] and a["outputs"].keys() == b["outputs"].keys()
        diffs = {}
        for file in ("stdout", "stderr", *a["outputs"]):
            stream = file in ("stdout", "stderr")
            if (
                a[file] == b[file]
                if stream
                else a["outputs"][file] == b["outputs"][file]
            ):
                continue
            left, right = [
                (
                    after / name / (side + "." + file if stream else side + "/" + file)
                ).read_bytes()
                for side in ("python", "rust")
            ]
            if file.endswith(".ti3"):
                different = [
                    i
                    for i, (u, v) in enumerate(
                        zip(
                            left.splitlines(keepends=True),
                            right.splitlines(keepends=True),
                            strict=True,
                        )
                    )
                    if u != v
                ]
                assert len(different) == 1 and all(
                    data.splitlines()[different[0]].startswith(b"CREATED ")
                    for data in (left, right)
                )
                diffs[file] = ["CREATED"]
            else:
                diffs[file] = paths(json.loads(left), json.loads(right)) or ["bytes"]
        obj["differences"][name] = diffs

    def metadata(run):
        return json.loads((run / "ext-meta-signed/python.stdout").read_bytes())["c2pa"]

    obj["python_c2pa_repeat"] = paths(metadata(before), metadata(after))
    return obj


if __name__ == "__main__":
    if not __debug__:
        sys.exit("Esta comprobación requiere aserciones")
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("before", "after", "summary", "prior_cli", "current_cli"):
        parser.add_argument(key, type=Path)
    parser.add_argument("--repeat", type=Path)
    args = parser.parse_args()
    output = details(args.before, args.after, args.prior_cli, args.current_cli)
    if args.repeat:
        runs = json.loads((args.repeat / "direct.json").read_bytes())
        inputs = files(args.repeat / "ext-raw/rust/data")
        assert (
            runs.keys() == json.loads((args.after / "direct.json").read_bytes()).keys()
        )
        assert all(files(args.repeat / name / "rust/data") == inputs for name in runs)
        with args.summary.with_name("repeticion.json").open(
            "x", encoding="utf-8", newline="\n"
        ) as f:
            print(json.dumps({"inputs": inputs, "cases": runs}, indent=2), file=f)
    with args.summary.open("x", encoding="utf-8", newline="\n") as f:
        print(json.dumps(output, indent=2), file=f)
    print(output["differences"])
