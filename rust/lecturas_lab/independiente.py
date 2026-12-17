"""Compute the three per-reading comparisons without the ProbRAW color code."""

import ctypes as c
import hashlib
import json
import math
import sys
from pathlib import Path


class Lab(c.Structure):
    _fields_ = [(channel, c.c_double) for channel in ("L", "a", "b")]


# 16-bit input values indexed by the centre of each uniform TIFF patch.
RGB = {
    "50,30": (23000, 8000, 4100),
    "120,55": (49201, 22355, 53118),
    "190,80": (4321, 11935, 39318),
    "260,105": (8500, 41951, 15124),
    "330,130": (54149, 33316, 2250),
    "400,155": (13314, 17427, 54321),
}


def group_rows(state, de00):
    groups = {row[0]: [] for row in state["summary"]}
    for lab, row in zip(state["labs"], state["table"], strict=True):
        groups[row[1]].append((lab, RGB[row[4]]))
    target = state["reference"]
    other = [lab for lab, _ in groups[target]]
    result = []

    def average(points):
        return [math.fsum(axis) / len(points) for axis in zip(*points)]

    for name, readings in groups.items():
        same = name == target
        row = [name, str(len(readings)), *(["--"] * 13)]
        row[7] = "ref" if same else target
        if readings:
            points = [lab for lab, _ in readings]
            rgb = average([rgb for _, rgb in readings])
            center = average(points)
            l, a, b = center
            distances = [de00(p, center) for p in points]
            row[2:7] = [
                ", ".join(str(round(c / 257)) for c in rgb),
                f"{l:.2f}, {a:+.2f}, {b:+.2f}",
                f"{math.hypot(a, b):.2f}",
                f"{math.fsum(distances) / len(points):.2f}",
                f"{max(distances):.2f}",
            ]
            if same:
                row[8:] = ["100.0", "ref", "ref", "0.00", "0.00", "0.00", "ref"]
            elif other:
                pairwise = [[de00(p, q) for q in other] for p in points]
                # The UI defines similarity using nearest neighbours in both directions.
                distances = list(map(min, pairwise)) + list(map(min, zip(*pairwise)))
                percentage = 100 * sum(d <= 3 for d in distances) / len(distances)
                ref = average(other)
                row[8:] = [
                    f"{percentage:.1f}",
                    f"{math.dist(center, ref):.2f}",
                    f"{de00(center, ref):.2f}",
                    f"{min(distances):.2f}",
                    f"{math.fsum(distances) / len(distances):.2f}",
                    f"{max(distances):.2f}",
                    f"{math.hypot(a, b) - math.hypot(*ref[1:]):+.2f}",
                ]
        result.append(row)
    return result


def calculate(src, dest):
    # System LittleCMS API in /usr/include/lcms2.h, tested in Ubuntu 22.04.
    dll = c.CDLL("liblcms2.so.2")
    delta = dll.cmsCIE2000DeltaE
    delta.argtypes = [c.POINTER(Lab)] * 2 + [c.c_double] * 3
    delta.restype = c.c_double

    def de00(p, q):
        return delta(Lab(*p), Lab(*q), 1, 1, 1)

    assert round(de00([50, 2.6772, -79.7751], [50, 0, -82.7485]), 4) == 2.0425
    results = {}
    for filename in ("beta", "antes", "lecturas"):
        content = (src / (filename + ".json")).read_bytes()
        data = json.loads(content)
        states = {}
        for key, snapshot in data["states"].items():
            pairs = list(zip(snapshot["labs"], snapshot["table"], strict=True))
            group = [lab for lab, row in pairs if row[1] == snapshot["reference"]]
            mean = (
                [math.fsum(channel) / len(group) for channel in zip(*group)]
                if group
                else None
            )
            wanted = []
            for p, _ in pairs:
                if mean is None:
                    wanted.append(["--"] * 3)
                else:
                    dc = math.hypot(*p[1:]) - math.hypot(*mean[1:])
                    wanted.append(
                        [
                            f"{math.dist(p, mean):.2f}",
                            f"{de00(p, mean):.2f}",
                            f"{dc:+.2f}",
                        ]
                    )
            states[key] = {
                "target": mean,
                "expected": wanted,
                "groups": group_rows(snapshot, de00),
            }
        results[filename] = {
            "sha256": hashlib.sha256(content).hexdigest(),
            "states": states,
        }
    report = {
        "library": "liblcms2.so.2",
        "version": dll.cmsGetEncodedCMMversion(),
        "runs": results,
    }
    with dest.open("x", encoding="utf8", newline="\n") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")
    print(src.name, report["version"])


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Sin -O")
    calculate(Path(sys.argv[1]), Path(sys.argv[2]))
