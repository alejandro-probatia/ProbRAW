"""Record the effect of the bundled ExifTool with an empty system search path."""

import argparse
import json
from pathlib import Path

from recoger import changes, digest


def inspect(root):
    metrics = json.loads((root / "result.json").read_bytes())
    label = "lote-sin-exiftool"
    control = metrics["control"][label]
    assert metrics["commands"]["info-sin-exiftool"]["differences"] == ["stdout"]
    info = []
    for side in ("python", "rust"):
        body = (root / ("log-" + side) / "info-sin-exiftool.stdout").read_bytes()
        assert digest(body) == metrics["commands"]["info-sin-exiftool"][side]["stdout"]
        info.append(json.loads(body))
    assert list(changes(*info)) == [".dimensions"]
    fields = {}
    for key in control["differences"]:
        items = []
        for branch, kind in [("control", "python"), ("rust", "rust")]:
            if key == "stdout":
                payload = (root / ("log-" + branch) / (label + ".stdout")).read_bytes()
                assert digest(payload) == control[kind]["stdout"]
            else:
                assert Path(key).parent == Path(label)
                payload = (root / branch / key).read_bytes()
                assert digest(payload) == control[kind]["files"][key]
            items.append(json.loads(payload))
        fields[key] = list(changes(*items))
    pairs = metrics["commands"]["info-sin-exiftool"]
    return {
        "without": pairs["python"]["stdout"],
        "bundled": pairs["rust"]["stdout"],
        "differences": {"dimensions": [row["dimensions"] for row in info]},
        "fields": fields,
    }


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O")
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("cases", type=Path)
    args.add_argument("output", type=Path)
    opts = args.parse_args()
    evidence = inspect(opts.cases)
    with opts.output.open("x", encoding="utf-8", newline="\n") as out:
        json.dump(evidence, out, ensure_ascii=False, indent=2)
        out.write("\n")
