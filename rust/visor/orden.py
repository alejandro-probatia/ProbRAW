"""Record the first differing byte of the sidecar replay without publishing paths or keys."""

import argparse
import hashlib
import json
from pathlib import Path

SIDE = "01_Muestra.dng.probraw.json"


def audit(root):
    data = json.loads((root / "report.json").read_bytes())
    summary = {}
    files = []
    for case, folder in (("control", root / "control"), ("rust", root)):
        body = (folder / f"{case}-{SIDE}").read_bytes()
        files.append(body)
        digest = hashlib.sha256(body).hexdigest()
        assert digest == data[case]["files"]["01_ORG/" + SIDE]
        geometry = json.loads(body)["render_adjustments"]["geometry"]
        summary[case] = {
            "sha256": digest,
            "length": len(body),
            "fields": list(geometry),
            "angle": geometry["rotation_degrees"],
        }
    a, b = files
    assert data["control"]["issued"] == data["rust"]["issued"]
    assert data["control"]["rendered"] == data["rust"]["rendered"]
    assert json.loads(a) == json.loads(b)
    summary["first_difference"] = next(
        (i for i, (l, r) in enumerate(zip(a, b, strict=False)) if l != r),
        None if len(a) == len(b) else min(len(a), len(b)),
    )
    summary["probe"] = data["probe"]
    return summary


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O")
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("folder", type=Path)
    args.add_argument("out", type=Path)
    options = args.parse_args()
    evidence = {k: audit(options.folder / k) for k in ("visor", "propios")}
    with options.out.open("x", encoding="utf-8", newline="\n") as f:
        json.dump(evidence, f, indent=2)
        f.write("\n")
