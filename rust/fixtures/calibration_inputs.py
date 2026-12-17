"""Build additional real SampleSet calls for rust-anything record."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def scenarios():
    cases = [json.loads(line) for line in (ROOT / "rust/fixtures/cli.jsonl")
             .read_text(encoding="utf-8").splitlines()]
    for case in cases:
        if case["name"] in {"neutrals-0", "neutrals-1", "neutrals-4",
                            "neutral-options-first", "empty-profile"}:
            sample_set = json.loads(case["files"]["samples.json"])
            yield case["name"], sample_set, json.loads(case["files"]["r.json"])
            if case["name"] == "neutrals-0":
                template = case["files"]["samples.json"]

    for scenario in ("low", "zero", "threshold", "clipped", "dim", "high",
                     "missing", "duplicate", "base", "rgb", "short", "dark"):
        data = json.loads(template)
        patches = data["samples"]
        recipe = {}
        if scenario == "duplicate":
            patches.append(dict(patches[0], measured_rgb=[0.29, 0.56, 0.14]))
        elif scenario == "clipped":
            patches.append(dict(patches[0], patch_id="P02", measured_rgb=[1.0, 0.5, 0.1]))
        elif scenario == "base":
            recipe.update(exposure_compensation=-2.5, white_balance_mode="auto",
                          wb_multipliers=[2.1, 1.5, 1.02, 1.5], denoise="mild", sharpen="on")
        elif scenario == "short":
            recipe.update(wb_multipliers=[0.8, 1.3], profiling_mode=False,
                          denoise="mild", sharpen="on")
        for i, patch in enumerate(patches):
            if scenario == "low":
                patch["reference_lab"][0] = 2
            if scenario == "zero":
                patch["measured_rgb"][1] = 0
            if scenario == "threshold":
                patch["saturated_pixel_ratio"] = 0.02
            if scenario == "dim":
                patch["measured_rgb"] = [0.003, 0.002, 0.001]
            if scenario == "high":
                patch["measured_rgb"] = [20, 22, 25]
            if scenario == "missing" and i > 1:
                patch["reference_lab"] = None
            if scenario == "rgb":
                patch["measured_rgb"] = [0.08 + i * 0.11, 0.12 + i * 0.04, 0.3]
            if scenario == "dark":
                patch["reference_lab"][0] = 30 - i
        yield scenario, data, recipe


def main():
    calls = []
    for _, samples, recipe in scenarios():
        samples.setdefault("missing_reference_patches", [])
        samples["samples"] = [{"$object": "PatchSample", "attrs": row}
                              for row in samples["samples"]]
        calls.append({"fn": "build_development_profile", "args": [
            {"$object": "SampleSet", "attrs": samples},
            {"$object": "Recipe", "attrs": recipe},
        ]})
    target = ROOT / "rust/calibration-rs/.rust-anything/inputs.jsonl"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("".join(json.dumps(row) + "\n" for row in calls), encoding="utf-8")


if __name__ == "__main__":
    main()
