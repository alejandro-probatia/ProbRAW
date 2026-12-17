"""Direct tests for f32 colour values and both 8 and 16 bit quantisation."""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
sys.path.insert(0, str(RUST.parent / "src"))
from probraw.raw.preview import apply_render_adjustments

GRADE = {
    "grade_midtones_hue": 143.0,
    "grade_midtones_saturation": 0.32,
    "grade_shadows_hue": 237.0,
    "grade_shadows_saturation": -0.19,
    "grade_highlights_hue": 51.0,
    "grade_highlights_saturation": 0.28,
    "grade_blending": 0.67,
    "grade_balance": -0.22,
}
LIGHT = {
    "brightness_ev": 0.13,
    "contrast": 0.21,
    "black_point": 0.017,
    "white_point": 0.842,
    "midtone": 1.17,
}
REGIONS = {"shadows": 0.38, "highlights": -0.31, "blacks": -0.17, "whites": 0.15}
SAT = {"vibrance": 0.35, "saturation": -0.17}
CASES = {
    "base": {},
    "puntos": {"black_point": 0.3, "white_point": 0.5},
    "exposicion": {"brightness_ev": -1.47, "contrast": -0.65},
    "medios": {"midtone": 1.17},
    "sombras": {"shadows": 0.38},
    "iluminaciones": {"highlights": -0.31},
    "blancos": {"whites": 0.15},
    "negros": {"blacks": -0.17},
    "regiones": REGIONS,
    "saturacion": SAT,
    "vibrancia_negativa": {"vibrance": -0.73, "saturation": 0.84},
    "tono": LIGHT,
    "sombra_positiva": {"grade_shadows_hue": 289.0, "grade_shadows_saturation": 0.51},
    "medios_negativa": {
        "grade_midtones_hue": 211.0,
        "grade_midtones_saturation": -0.84,
    },
    "luces_positiva": {
        "grade_highlights_hue": 305.0,
        "grade_highlights_saturation": 0.29,
    },
    "gradacion": GRADE,
    "matiz": {"temperature_kelvin": 2906, "tint": -72.3},
    "todo": {**LIGHT, **REGIONS, **SAT, **GRADE},
    "extremos": {
        "contrast": -1.0,
        "brightness_ev": 2.0,
        "midtone": 0.5,
        "highlights": 1.0,
        "whites": -1.0,
        "shadows": -1.0,
        "blacks": 1.0,
        "grade_highlights_hue": 360.0,
        "grade_highlights_saturation": 1.0,
        "grade_blending": 0.0,
        "grade_balance": 1.0,
    },
    "mezcla": {
        "brightness_ev": -0.83,
        "contrast": 0.27,
        "black_point": 0.011,
        "white_point": 0.922,
        "midtone": 1.73,
        "highlights": 0.21,
        "shadows": -0.43,
        "blacks": -0.55,
        "whites": 0.2,
        "grade_shadows_saturation": 0.67,
        "grade_highlights_saturation": -0.73,
        "grade_midtones_saturation": 0.15,
        "grade_balance": 0.82,
        "grade_blending": 0.23,
    },
}


def build(src, work):
    # Use the same crate versions as the desktop. No test hooks in the GUI.
    (work / "src").mkdir()
    shutil.copyfile(src / "adjustments.rs", work / "src/adjustments.rs")
    shutil.copytree(src / "adjustments", work / "src/adjustments")
    shutil.copyfile(HERE / "precision.rs", work / "src/main.rs")
    shutil.copyfile(src.parent / "Cargo.lock", work / "Cargo.lock")
    (work / "Cargo.toml").write_text(
        '[package]\nname="probraw-grade-test"\nversion="0.0.0"\nedition="2024"\n[workspace]\n[dependencies]\n'
        'serde_json={version="1",features=["preserve_order","float_roundtrip"]}\n'
        'core-rs={path="../core-rs"}\n',
        encoding="utf-8",
    )
    target = RUST / "target/precision-gradacion"
    subprocess.run(
        ["cargo", "build", "--offline", "--release", "--target-dir", str(target)],
        cwd=work,
        check=True,
    )
    return (
        target
        / "release"
        / ("probraw-grade-test.exe" if os.name == "nt" else "probraw-grade-test")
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


def main(dest):
    src = RUST / "desktop/src"
    # Every 16-bit code once per channel, a complete ramp of greys and
    # a permutation covering saturated and intermediate colours.
    u = np.arange(65536, dtype=np.uint32)
    rgb = np.stack([u, (u * 251 + 893) % 65536, (u * 4087 + 1) % 65536], axis=1)
    source = np.concatenate([rgb, np.broadcast_to(u[:, None], rgb.shape)]).reshape(
        512, 256, 3
    ).astype("<f4") / np.float32(65535)
    with tempfile.TemporaryDirectory(dir=RUST, prefix=".gradacion-") as tmp:
        work = Path(tmp)
        exe = build(src, work)
        (work / "values.json").write_text(
            json.dumps(list(CASES.values())), encoding="utf-8"
        )
        (work / "rgb").write_bytes(source.tobytes())
        p = subprocess.run(
            [exe, work / "values.json", work / "rgb"],
            cwd=work,
            capture_output=True,
            check=True,
            timeout=45,
        )
        actual = np.frombuffer(p.stdout, dtype="<f4").reshape(
            (len(CASES), *source.shape)
        )
    cases = {}
    for (name, options), observed in zip(CASES.items(), actual, strict=True):
        expected = apply_render_adjustments(source.copy(), **options)
        assert np.isfinite(observed).all()
        row = {"f32": differences(expected, observed)}
        for bits in (8, 16):

            def quantize(x, bits=bits):
                return np.rint(np.clip(x, 0.0, 1.0) * np.float32(2**bits - 1)).astype(
                    "<u" + str(bits // 8)
                )

            row[str(bits)] = differences(quantize(expected), quantize(observed))
        cases[name] = row
        print(name, *[v["changed"] for v in row.values()])
    report = {
        "input": digest(source),
        "values": source.size,
        "numpy": np.__version__,
        "source": hashlib.sha256((src / "adjustments.rs").read_bytes()).hexdigest(),
        "cases": cases,
    }
    dest.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return int(any(v["changed"] for data in cases.values() for v in data.values()))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar Python sin -O")
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("dest", type=Path)
    sys.exit(main(args.parse_args().dest))
