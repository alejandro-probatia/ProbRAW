"""Create only synthetic input reports for the original compare_qa_reports.

Rust Anything runs units under fresh temporary working directories. Use
absolute pathlib paths in the local recording, never production reports.
"""
from itertools import product
import json
from pathlib import Path

DEST = Path(__file__).resolve().parents[1] / "qa-rs" / ".rust-anything" / "inputs"


def inputs():
    cases = [
        {},
        {
            "status": "válido",
            "training_captures": ["cam1.nef", "cam2.nef"],
            "validation_captures": ["carta.dng"],
            "training_error_summary": {"mean_delta_e2000": 0.75, "max_delta_e2000": 1.25},
            "validation_error_summary": {
                "mean_delta_e2000": 0.8, "max_delta_e2000": 4.375, "p95_delta_e2000": 3.5,
            },
            "validation_capture_quality": {
                "capture_count": 1,
                "min_brightest_neutral_luma": 0.45,
                "min_median_luma": 0.12,
                "max_neutral_density_spread_ev": 0.1,
                "max_neutral_illumination_gradient_ev": 0.05,
            },
            "checks": [{"id": "A", "passed": False}, {"id": "ok", "passed": True}],
        },
        {
            "status": "fuera de rango",
            "validation_error_summary": {"mean_delta_e2000": "3", "max_delta_e2000": "1e-7"},
            "checks": [
                {"id": "B", "severity": "error", "passed": False},
                {"id": "B", "severity": "error", "passed": False},
                {"id": "ñ", "severity": "info", "passed": False},
                {"passed": False},
            ],
            "training_capture_quality": {"min_median_luma": "0.12"},
            "training_patch_outliers": [{"patch_id": "P01"}],
            "validation_patch_outliers": [{"patch_id": "P03"}, None, {}, {"patch_id": 5}],
            "validation_worst_patches": [
                {"patch_id": "P01", "delta_e2000": "4.5"}, {}, 2,
                {"patch_id": "P02"}, {"patch_id": "P03"}, {"patch_id": "P04"},
            ],
        },
        {
            "status": "",
            "validation_error_summary": {"mean_delta_e2000": 0.8, "max_delta_e2000": "abc"},
            "checks": [None, {"passed": 0}, {"passed": False, "severity": ""}],
            "validation_capture_quality": {},
            "training_capture_quality": {"capture_count": 8},
        },
        {
            "status": "sin señal 🎞",
            "training_captures": "🎬é",
            "validation_captures": {"a": 1},
            "checks": {},
            "training_error_summary": "invalid",
            "validation_error_summary": {"p95_delta_e2000": True, "max_delta_e2000": False},
            "validation_capture_quality": [],
            "training_capture_quality": {"capture_count": 0, "min_median_luma": 1e-5},
        },
        {
            "status": "rejected",
            "validation_error_summary": {"mean_delta_e2000": -0.0, "max_delta_e2000": 1.0},
            "checks": [{"passed": False, "id": 9}, {"passed": False, "id": "á"}],
            "validation_capture_quality": {"capture_count": 0, "min_median_luma": 1.125},
        },
    ]
    paths = []
    for i, case in enumerate(cases):
        path = DEST / f"sesión_{i}" / "qa.report.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(case, ensure_ascii=False), encoding="utf-8")
        paths.append({"$path": str(path)})
    yield from product(paths, repeat=2)
    yield from product(paths, repeat=3)
    for i, text in enumerate(("{", "", "[]", '{"training_captures": 7}', 'null')):
        path = DEST / f"invalid_{i}.json"
        path.write_text(text, encoding="utf-8")
        yield [paths[0], {"$path": str(path)}]


if __name__ == "__main__":
    DEST.mkdir(exist_ok=True, parents=True)
    with (DEST / "qa.jsonl").open("w", encoding="utf-8") as stream:
        for paths in inputs():
            print(json.dumps({"fn": "compare_qa_reports", "args": [paths]}), file=stream)
