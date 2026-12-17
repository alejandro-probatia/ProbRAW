"""Locate changes from the previous desktop at the original scale."""

import hashlib
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from barra.zonas import pixels


def read(path):
    return json.loads(path.read_bytes())


def outside_differences(region, native, beta):
    # Paths of the two temporary sessions can appear in both programs.
    # Keep the raw counts and compare positions and RGB on both sides
    # for every mismatch outside the right-hand editor.
    x, y, w, h = region
    diff = np.any(native != beta, axis=2)
    total = int(diff.sum())
    diff[y : y + h, x : x + w] = False
    count = int(diff.sum())
    digest = hashlib.sha256(np.packbits(diff).tobytes())
    for img in (native, beta):
        digest.update(img[diff].tobytes())
    return {"total": total, "outside": count, "signature": digest.hexdigest()}


def delta(folder, previous, system):
    old = read(previous / system / "visual.json")
    new = read(folder / system / "visual.json")
    assert new.keys() == old.keys()
    report = {}
    for size, screen in new.items():
        region = screen["native"]["right_workflow_tabs"]
        assert region == old[size]["native"]["right_workflow_tabs"]
        x, y, w, h = region
        report[size] = {}
        for key, now in screen["windows"].items():
            then = old[size]["windows"][key]
            path = Path(system) / size / f"rust-{key}.png"
            a = pixels(previous / path, then["rust_sha256"])
            b = pixels(folder / path, now["rust_sha256"])
            assert a.shape == b.shape
            iy, ix = np.nonzero(np.any(a != b, axis=2))
            outside = (ix < x) | (ix >= x + w) | (iy < y) | (iy >= y + h)
            ref = path.with_name(f"python-{key}.png")
            before = outside_differences(
                region, a, pixels(previous / ref, then["python_sha256"])
            )
            after = outside_differences(
                region, b, pixels(folder / ref, now["python_sha256"])
            )
            report[size][key] = {
                "beta_previous": before,
                "beta_current": after,
                "previous": then["rust_sha256"],
                "current": now["rust_sha256"],
                "same_reference": then["python_sha256"] == now["python_sha256"],
                "pixels": len(ix),
                "outside_right": int(np.sum(outside)),
            }
    return report


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Sin -O")
    new, previous, system = sys.argv[1:]
    report = delta(Path(new), Path(previous), system)
    (Path(new) / "cambios.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    for size, pages in report.items():
        print(
            size,
            [k for k, v in pages.items() if v["pixels"]],
            {k: v["outside_right"] for k, v in pages.items() if v["outside_right"]},
            [
                k
                for k, v in pages.items()
                if v["beta_current"]["signature"] != v["beta_previous"]["signature"]
            ],
        )
