"""Compare Lab screens before and after the correction at the same scale."""

import hashlib
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from barra.zonas import pixels


def compare(folder, system):
    source = folder / system
    screens = json.loads((source / "visual.json").read_bytes())
    result = {}
    for size, screen in screens.items():
        result[size] = {}
        for page in ("table", "cards"):
            record = screen["windows"][page]
            a, b = (
                pixels(source / size / (k + "-" + page + ".png"), record[k + "_sha256"])
                for k in ("python", "rust")
            )
            diff = np.any(a != b, axis=2)
            row = {"total": int(diff.sum())}
            for side in ("left_tabs", "right_workflow_tabs"):
                x, y, w, h = screen["native"][side]
                row[side] = int(diff[y : y + h, x : x + w].sum())
                diff[y : y + h, x : x + w] = False
            row["outside"] = int(diff.sum())
            sha = hashlib.sha256(np.packbits(diff).tobytes())
            for image in (a, b):
                sha.update(image[diff].tobytes())
            row["signature"] = sha.hexdigest()
            result[size][page] = row
    return result


def measure(old, current, system):
    return {
        period: compare(base, system)
        for period, base in (("previous", old), ("current", current))
    }


if __name__ == "__main__":
    old, current, system = sys.argv[1:]
    report = measure(Path(old), Path(current), system)
    (Path(current) / "panels.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf8", newline="\n"
    )
