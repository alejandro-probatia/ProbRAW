"""Synthesize D50 colour-chart and malformed-reference recordings."""
from __future__ import annotations

import json
from pathlib import Path
import random

import colour
import numpy as np
from probraw.profile.builder import D50_XY


ROOT = Path(__file__).resolve().parents[2]


def scenarios():
    def row(name, rgb, lab):
        return dict(patch_id=name, measured_rgb=rgb, reference_rgb=None,
                    reference_lab=lab, excluded_pixel_ratio=0.0, saturated_pixel_ratio=0.0)

    def dataset(patches, **changes):
        data = dict(chart_name="ColorChecker 24", chart_version="unit",
                    illuminant="D50", strategy="trimmed_mean",
                    samples=patches, missing_reference_patches=[])
        data.update(changes)
        return data

    p1 = row("P01", [0.1, 0.2, 0.3], [50.1234567, -1.2, 3.4])
    p2 = row("P01", [0.1, 0.2, 0.3], [50.0, 1.0, -2.0])
    missing = row("P00", [0.0] * 3, None)
    yield "empty", dataset([])
    yield "no-lab", dataset([missing])
    yield "colorimetry", dataset([p1])
    yield "profiling", dataset([p2], strategy="trimmed_mean(trim_percent=0.1,reject_saturated=true)")
    yield "order-and-duplicates", dataset([p1, missing, p2])
    yield "escaped", dataset([p2], chart_name='Muestra áé "roja" \\ Azul',
                              chart_version='01.é', illuminant='D50 🔬', strategy='a"b\\c')
    yield "optional", dataset([p1], chart_version="", illuminant="", strategy="")
    yield "extreme", dataset([row("white", [1.2, 1.1, 1.3], [100.0, 0.0, 0.0]),
                              row("black", [0.0, -0.0, -1.0], [0.0, 0.0, 0.0]),
                              row("dark", [1e-6, 1e-8, 1e-3], [8.0, 0.0, 0.0])])
    rng = random.Random(541)
    for count in [1, 3, 6, 24, 48, 96, 264]:
        patches = [row(f"P{i + 1:03d}", [rng.uniform(-0.1, 1.25) for _ in range(3)],
                       [rng.uniform(0, 100), rng.uniform(-100, 100), rng.uniform(-100, 100)])
                   for i in range(count)]
        yield f"random-{count}", dataset(patches)


def main():
    calls = []
    for i, (_, sample_set) in enumerate(scenarios()):
        xyz = [colour.Lab_to_XYZ(np.asarray(row["reference_lab"], dtype=np.float64),
                                illuminant=D50_XY).tolist()
               for row in sample_set["samples"] if row["reference_lab"] is not None]
        sample_set["samples"] = [{"$object": "PatchSample", "attrs": row}
                                 for row in sample_set["samples"]]
        stamp = "2026-12-14T09:04:50" + (".020021" if i % 2 else "") + "+00:00"
        calls.append({"fn": "cgats_bytes", "args": [
            {"$object": "SampleSet", "attrs": sample_set}, stamp, xyz,
        ]})
    target = ROOT / "rust/cgats-rs/.rust-anything/inputs.jsonl"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("".join(json.dumps(i) + "\n" for i in calls), encoding="utf-8")


if __name__ == "__main__":
    main()
