"""Inputs for rust-anything record. Its Python runner uses a temporary cwd."""
from __future__ import annotations

import json
from pathlib import Path


def main():
    root = Path(__file__).resolve().parents[2]
    paths = [
        "examples/demo_session/recipe.yml",
        "examples/recipe_scientific.yml",
        "testdata/recipes/scientific_recipe.yml",
        "testdata/regression/recipes/canonical_linear.yml",
        "rust/fixtures/recipe_nested.yaml",
        "rust/fixtures/recipe_controls.json",
        "rust/fixtures/recipe_missing.json",
    ]
    inputs = [
        {"fn": "load_recipe", "args": [{"$path": str(root / path)}]}
        for path in paths
    ]
    for attrs in [
        {},
        {"profiling_mode": False, "denoise": "on", "libraw_bright": 0.25},
        {"denoise": "on", "sharpen": "mild", "tone_curve": "gamma:2.2",
         "output_linear": False, "white_balance_mode": " AuTo ",
         "libraw_highlight_mode": "blend"},
        {"denoise": "OFF", "tone_curve": "Linear", "white_balance_mode": "auto_wb"},
        {"libraw_auto_bright": True}, {"libraw_no_auto_scale": True},
        {"libraw_highlight_mode": "  ClIp  "}, {"libraw_exp_shift": "2.5"},
        {"libraw_gamma_power": 1.0000001}, {"libraw_gamma_power": 1.000002},
        {"libraw_bright": "invalid"}, {"tone_curve": None},
    ]:
        inputs.append({"fn": "scientific_guard",
                       "args": [{"$object": "Recipe", "attrs": attrs}]})
    target = root / "rust/recipe-rs/.rust-anything/inputs.jsonl"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("".join(json.dumps(i) + "\n" for i in inputs), encoding="utf-8")


if __name__ == "__main__":
    main()
