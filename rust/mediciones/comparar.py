"""Measure identical RGB data and compare all curve samples, JSON, CSV and errors.

Only the wall clock and document geometry are supplied by the test. The native
program has no access to reference measurements before it finishes.
"""
import argparse
import ast
import csv
from dataclasses import asdict
from datetime import datetime, timezone
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace
import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from probraw.analysis.mtf import analyze_slanted_edge_mtf

STAMP = "2026-12-15T12:13:14+00:00"


class Clock:
    @staticmethod
    def now(tz):
        return datetime.fromisoformat(STAMP).astimezone(tz)


def original():
    """Load unmodified reporting methods without instantiating the Qt UI."""
    source = ROOT / "src/probraw/ui/window/mtf.py"
    tree = ast.parse(source.read_text(encoding="utf-8"))
    cls, = [c for c in tree.body if isinstance(c, ast.ClassDef) and c.name == "MTFAnalysisMixin"]
    keep = {"_mtf_lpmm", "_mtf_pixel_pitch_um_value", "_mtf_post_nyquist_metrics",
            "_mtf_limited_extended_frequencies", "_mtf_analysis_payload", "_mtf_payload_to_csv", "_mtf_metric_rows", "_mtf_context_rows",
            "_mtf_frequency_range_label", "_mtf_extended_frequency_range_label", "_mtf_suggestion",
            "_format_mtf_pixels", "_format_mtf_cycles", "_format_mtf_lpmm"}
    cls.body = [f for f in cls.body if isinstance(f, ast.FunctionDef) and f.name in keep or
                isinstance(f, ast.Assign) and f.targets[0].id == "MTF_EXTENDED_ANALYSIS_MAX_FREQUENCY"]
    env = dict(np=np, csv=csv, io=io, json=json, datetime=Clock, timezone=timezone)
    exec(compile(ast.Module(body=[tree.body[0], cls], type_ignores=[]), str(source), "exec"), env)
    return env[cls.name]()


def inputs():
    y, x = np.mgrid[:180, :180].astype(np.float32)
    a = np.deg2rad(5.)
    d = (x - 90.) * np.float32(np.cos(a)) + (y - 90.) * np.float32(np.sin(a))

    def edge(sigma=1.2, shift=0.):
        return cv2.GaussianBlur((d > shift).astype(np.float32), (0, 0), sigmaX=sigma, sigmaY=sigma)

    def rgb(z):
        return np.repeat(z[..., None], 3, axis=2)

    gray = rgb(edge())
    roi = (25, 25, 130, 130)
    yield "vertical", gray, roi, 4.36
    yield "sharp", rgb(edge(0.6)), roi, 0.
    yield "blur", rgb(edge(2.4)), roi, 5.
    yield "horizontal", gray.transpose(1, 0, 2), (25, 26, 129, 128), 5.
    yield "reversed", 1. - gray, (41, 32, 99, 123), 0.
    yield "rgb", np.stack([edge(1., 1.25), edge(1.), edge(1., -0.75)], axis=2), roi, 3.75
    yield "channel-flat", np.stack([edge(), edge(), x * 0.], axis=2), roi, 0.
    yield "axis", rgb((x >= 90).astype(np.float32)), roi, 5.
    yield "diagonal", rgb((x + y >= 180).astype(np.float32)), (25, 25, 128, 124), 0.
    sharpen = 0.25 + 0.5 * (edge(0.6) + 1.2 * (edge(0.6) - edge(2.4)))
    yield "halo", rgb(sharpen), roi, 3.141
    y, x = np.mgrid[:220, :220].astype(np.float32)
    signal = ((x - 121.) - (y - 110.) * 0.1 > 0.).astype(np.float32)
    signal = cv2.GaussianBlur(signal, (0, 0), 1.2)
    noise = np.random.default_rng(3).normal(0., 0.08, x.shape).astype(np.float32)
    texture = cv2.GaussianBlur(noise, (0, 0), 1.) + 0.04 * x / 220.
    yield "textured", rgb(np.clip(.08 + .72 * signal + (1. - signal) * texture, 0., 1.)), (20, 20, 180, 180), 5.
    for index, (width, height, angle, sigma) in enumerate((
        (24, 24, 5., .9), (33, 47, -6.1, 1.5), (97, 81, -2.91, .35),
        (77, 129, 87.6, 1.5), (124, 92, 178., 1.), (249, 253, 4., 1.7),
        (201, 140, -3.2, 1.2), (312, 269, 94.2, 1.9), (410, 350, -87., 2.3),
        (118, 168, 30., .9), (64, 86, 62., 2.1), (89, 106, 20., .8),
    )):
        yy, xx = np.mgrid[:height, :width].astype(np.float32)
        alpha = np.deg2rad(angle)
        d = (xx - width / 2.) * np.float32(np.cos(alpha)) + (yy - height / 2.) * np.float32(np.sin(alpha))
        colors = np.stack([edge(sigma, shift) for shift in (-.35, 0., .61)], axis=2)
        yield f"size-{index:02}", colors, (0, 0, width, height), 3.2 + .01 * index
    yield "flat", np.full_like(gray, .5), roi, 0.
    yield "small", gray, (80, 80, 23, 24), 0.


def encode(value):
    return json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False).encode()


def digest(b):
    return sha256(b).hexdigest()


def describe(expected, actual):
    return {"equal": expected == actual, "reference": digest(expected), "native": digest(actual)}


def run(folder, exe):
    ui = original()
    ui.tr = lambda s: s
    cases, arrays = [], []
    for name, image, roi, pitch in inputs():
        here = folder / name
        here.mkdir()
        image = np.ascontiguousarray(image, dtype="<f4")
        x, y, w, h = roi
        image[y:y+h, x:x+w].tofile(here / "rgb.f32")
        size = list(image.shape[1::-1])
        cases.append(dict(id=name, roi=list(roi), file="Medición " + name + ".tif",
                          pitch=pitch, time=STAMP, pitch_source="manual_pixel_pitch" if pitch else None,
                          size=size, display_size=size, display_roi=list(roi)))
        arrays.append(image)
    (folder / "cases.json").write_bytes(encode(cases))
    subprocess.run([exe, folder], check=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    records = []
    for case, image in zip(cases, arrays, strict=True):
        here = folder / case["id"]
        record = {"id": case["id"], "input": digest((here / "rgb.f32").read_bytes())}
        records.append(record)
        try:
            result = analyze_slanted_edge_mtf(image, tuple(case["roi"]))
        except ValueError as exc:
            record["error"] = describe(str(exc).encode(), (here / "native.err").read_bytes())
            continue
        ui._mtf_last_result = result
        ui._mtf_last_display_roi = case["display_roi"]
        ui._mtf_last_display_dimensions = case["display_size"]
        ui._mtf_analysis_image_dimensions = lambda: case["size"]
        ui.spin_mtf_pixel_pitch_um = SimpleNamespace(value=lambda: case["pitch"])
        ui._mtf_pixel_pitch_auto_source = case["pitch_source"]
        ui._selected_file = case["file"]
        payload = ui._mtf_analysis_payload()
        (here / "original.all").write_bytes(encode(asdict(result)))
        (here / "original.json").write_bytes(encode(payload))
        (here / "original.csv").write_text(ui._mtf_payload_to_csv(payload), encoding="utf-8")
        hints = [ui._mtf_suggestion(result)]
        if case["pitch"]:
            hints.append("lp/mm válido solo si la ROI está a escala 1:1.")
        expected = dict(metrics=ui._mtf_metric_rows(result), context=ui._mtf_context_rows(result),
                        hint=" ".join(hints + result.warnings))
        (here / "original.tables").write_bytes(encode(expected))
        for ext in ["json", "csv", "tables"]:
            record[ext] = describe((here / ("original." + ext)).read_bytes(), (here / ("native." + ext)).read_bytes())
        record["reopened"] = describe((here / "original.json").read_bytes(), (here / "restored.json").read_bytes())
        other = json.loads((here / "native.json").read_bytes())
        record["fields"] = [k for k, v in payload["summary"].items() if k not in other["summary"]
                            or encode(v) != encode(other["summary"][k])]
        record["curves"] = {}
        for k, v in payload["curves"].items():
            values = other["curves"].get(k, [])
            n = sum(encode(a) == encode(b) for a, b in zip(v, values))
            record["curves"][k] = [n, len(v), len(values)]
        extra = json.loads((here / "native.all").read_bytes())
        record["full_spectrum"] = describe(encode([result.frequency_extended, result.mtf_extended]),
                                            encode([extra["frequency_extended"], extra["mtf_extended"]]))
    return dict(binary=digest(exe.read_bytes()), timestamp=STAMP, opencv=cv2.__version__,
                numpy=np.__version__, platform=sys.platform, cases=records)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--binary", type=Path, default=ROOT / "rust/mtf/target/release/examples" /
                        ("measure.exe" if os.name == "nt" else "measure"))
    args = parser.parse_args()
    args.folder.mkdir(parents=True, exist_ok=False)
    report = run(args.folder, args.binary.resolve(strict=True))
    (args.folder / "result.json").write_bytes(encode(report) + b"\n")
    ok = 0
    for case in report["cases"]:
        if all(case[k]["equal"] for k in ("json", "csv", "error", "full_spectrum", "tables", "reopened") if k in case):
            ok += 1
        else:
            print(case["id"], case["fields"],
                  [v for v in case["curves"].values() if len(set(v)) > 1])
    print(f"{ok}/{len(report['cases'])} casos idénticos")
    sys.exit(0 if ok == len(report["cases"]) else 1)
