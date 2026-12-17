"""Compare all six detail controls on a ramp, small images and odd strides."""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
sys.path.insert(0, str(RUST.parent / "src"))
from probraw.raw.preview import apply_adjustments

SHARP = {"sharpen": 135, "radius": 16}
NOISE = {"noise_luma": 36, "noise_color": 28}
CHROMA = {"ca_red": 43, "ca_blue": -56}
CASES = {
    "base": {},
    "radio": {"radius": 34},
    "minimo": {"radius": 1, "sharpen": 120},
    "tres": {"radius": 3, "sharpen": 85},
    "cinco": {"radius": 5, "sharpen": 105},
    "enfoque": SHARP,
    "maximo": {"sharpen": 300, "radius": 80},
    "luminancia": {"noise_luma": 36},
    "crominancia": {"noise_color": 28},
    "suave": {"noise_luma": 4, "noise_color": 6},
    "ruido": NOISE,
    "fuerte": {"noise_luma": 100, "noise_color": 100},
    "rojo": {"ca_red": 43},
    "azul": {"ca_blue": -56},
    "lateral": CHROMA,
    "inversa": {"ca_red": -100, "ca_blue": 100},
    "ruido_ca": {**NOISE, **CHROMA},
    "ruido_enfoque": {**NOISE, **SHARP},
    "todo": {**SHARP, **NOISE, **CHROMA},
    "inverso": {
        "sharpen": 53,
        "radius": 9,
        "noise_luma": 47,
        "noise_color": 61,
        "ca_red": -23,
        "ca_blue": 26,
    },
}
SIZES = [(256, 64), (257, 59), (720, 33), (23, 15), (13, 9), (7, 7), (1, 15), (13, 1)]


def options(settings):
    return {
        "denoise_luminance": settings.get("noise_luma", 0) / 100.0,
        "denoise_color": settings.get("noise_color", 0) / 100.0,
        "sharpen_amount": settings.get("sharpen", 0) / 100.0,
        "sharpen_radius": settings.get("radius", 10) / 10.0,
        "lateral_ca_red_scale": 1.0 + settings.get("ca_red", 0) / 10000.0,
        "lateral_ca_blue_scale": 1.0 + settings.get("ca_blue", 0) / 10000.0,
    }


def build(src, work):
    # Use the same crate versions as the desktop. No test hooks in the GUI.
    (work / "src").mkdir()
    shutil.copyfile(src / "adjustments.rs", work / "src/adjustments.rs")
    shutil.copytree(src / "adjustments", work / "src/adjustments")
    shutil.copyfile(HERE / "precision.rs", work / "src/main.rs")
    shutil.copyfile(src.parent / "Cargo.lock", work / "Cargo.lock")
    (work / "Cargo.toml").write_text(
        '[package]\nname="probraw-detail-test"\nversion="0.0.0"\nedition="2024"\n[workspace]\n[dependencies]\n'
        'serde_json={version="1",features=["preserve_order","float_roundtrip"]}\n'
        'core-rs={path="../core-rs"}\n',
        encoding="utf-8",
    )
    target = RUST / "target/precision-detalle"
    subprocess.run(
        ["cargo", "build", "--offline", "--release", "--target-dir", str(target)],
        cwd=work,
        check=True,
    )
    return (
        target
        / "release"
        / ("probraw-detail-test.exe" if os.name == "nt" else "probraw-detail-test")
    )


def digest(data):
    return hashlib.sha256(data.tobytes()).hexdigest()


def differences(a, b):
    changed = int(np.count_nonzero(a != b))
    return {
        "python": digest(a),
        "rust": digest(b),
        "changed": changed,
        "max": float(np.max(np.abs(a.astype(np.float64) - b.astype(np.float64)))),
    }


def measure(work, exe, w, h):
    u = np.arange(w * h, dtype=np.uint32)
    rgb = np.stack(
        [(u * 73 + 1291) % 65536, (u * 251 + 893) % 65536, (u * 4087 + 1) % 65536],
        axis=1,
    )
    source = rgb.reshape(h, w, 3).astype("<f4") / np.float32(65535)
    source[0, 0] = [0.0, 1.0, 0.5]
    source[-1, -1] = [1.0, 0.0, 0.0]
    actual = evaluate(work, exe, source, list(CASES.values()))
    cases = {}
    for (name, controls), observed in zip(CASES.items(), actual, strict=True):
        expected = apply_adjustments(source.copy(), **options(controls))
        assert np.isfinite(observed).all()
        row = {"f32": differences(expected, observed)}
        for bits in (8, 16):

            def quantize(x, bits=bits):
                return np.rint(np.clip(x, 0.0, 1.0) * np.float32(2**bits - 1)).astype(
                    "<u" + str(bits // 8)
                )

            row[str(bits)] = differences(quantize(expected), quantize(observed))
        cases[name] = row
    return {"input": digest(source), "values": source.size, "cases": cases}


def evaluate(work, exe, source, controls):
    (work / "values.json").write_text(json.dumps(controls), encoding="utf-8")
    (work / "rgb").write_bytes(source.tobytes())
    p = subprocess.run(
        [exe, work / "values.json", work / "rgb", str(source.shape[1])],
        cwd=work,
        capture_output=True,
        check=True,
    )
    return np.frombuffer(p.stdout, dtype="<f4").reshape((len(controls), *source.shape))


def sweep(work, exe):
    """Cover every integer position of every slider, with real filter inputs."""
    rng = np.random.default_rng(42)
    rows = {}
    for width in [9, 17, 25, 53, 64, 69, 720]:
        source = rng.random((8, width, 3), dtype="f")
        row = {"input": digest(source), "values": source.size, "controls": {}}
        for key, lo, hi in [
            ("sharpen", 0, 300),
            ("radius", 1, 80),
            ("noise_luma", 0, 100),
            ("noise_color", 0, 100),
            ("ca_red", -100, 100),
            ("ca_blue", -100, 100),
        ]:
            base = SHARP if key in SHARP else NOISE if key in NOISE else CHROMA
            controls = [{**base, key: n} for n in range(lo, hi + 1)]
            actual = evaluate(work, exe, source, controls)
            expected = np.stack(
                [apply_adjustments(source.copy(), **options(item)) for item in controls]
            )
            metrics = differences(expected, actual)
            if metrics["changed"]:
                print(
                    "range",
                    width,
                    key,
                    metrics["changed"],
                    np.unique(np.nonzero(actual != expected)[0]) + lo,
                    flush=True,
                )
            row["controls"][key] = {
                "count": len(controls),
                "min": lo,
                "max": hi,
                **metrics,
            }
        rows[str(width)] = row
    return rows


def main(dest):
    src = RUST / "desktop/src"
    with tempfile.TemporaryDirectory(dir=RUST, prefix=".detalle-") as tmp:
        work = Path(tmp)
        exe = build(src, work)
        ranges = sweep(work, exe)
        sizes = {f"{w}x{h}": measure(work, exe, w, h) for w, h in SIZES}
    report = {
        "numpy": np.__version__,
        "opencv": cv2.__version__,
        "cpu": cv2.getCPUFeaturesLine(),
        "settings": CASES,
        "ranges": ranges,
        "sizes": sizes,
        "source": {
            p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in (src / "adjustments.rs", src / "adjustments/detail.rs")
            if p.exists()
        },
    }
    for name in CASES:
        pairs = [v["cases"][name] for v in sizes.values()]
        print(name, *[sum(r[k]["changed"] for r in pairs) for k in ("f32", "8", "16")])
    dest.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return int(
        any(
            item["rust"] != item["python"]
            for d in ranges.values()
            for item in d["controls"].values()
        )
        or any(
            b["rust"] != b["python"]
            for v in sizes.values()
            for case in v["cases"].values()
            for b in case.values()
        )
    )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar Python sin -O")
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("dest", type=Path)
    sys.exit(main(args.parse_args().dest))
