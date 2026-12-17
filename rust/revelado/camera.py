"""Reference vs standalone RAW controls. Real TIFF bytes and CLI streams, no tolerance."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

RUST = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RUST / "functional/closure"))
from sensor import make_dng

RECIPES = {
    "default": {},
    "portrait": {"demosaic_edge_quality": 5},
    "invalid_method": {"demosaic_algorithm": "not-a-method"},
    "border": {"demosaic_edge_quality": 7},
    "four": {"four_color_rgb": True},
    "fixed": {"black_level_mode": "fixed:370"},
    "white": {"black_level_mode": "white:53000"},
    "camera": {"white_balance_mode": "camera_metadata"},
    "automatic": {"white_balance_mode": "auto"},
    "median": {"false_color_suppression_steps": 2},
    "combined": {
        "demosaic_edge_quality": 2,
        "four_color_rgb": True,
        "false_color_suppression_steps": 1,
        "black_level_mode": "fixed:180",
        "white_balance_mode": "camera_metadata",
    },
    "bright": {
        "libraw_bright": 1.4,
        "libraw_auto_bright": True,
        "libraw_auto_bright_thr": 0.04,
    },
    "maximum": {"libraw_adjust_maximum_thr": 0.53, "libraw_no_auto_scale": True},
    "aberration": {
        "libraw_chromatic_aberration_red": 1.01,
        "libraw_chromatic_aberration_blue": 0.99,
    },
    "audit": {
        "output_space": "adobe_rgb",
        "exposure_ev": 0.75,
        "white_balance_mode": "camera_metadata",
        "demosaic_edge_quality": 4,
    },
    "highlights": {"libraw_highlight_mode": "blend"},
    "exposure": {"libraw_exp_shift": 1.4, "libraw_exp_preserve_highlights": 0.3},
    "gamma": {"libraw_gamma_power": 2.2, "libraw_gamma_slope": 4.5},
    "monitor": {
        "output_space": "prophoto_rgb",
        "tone_curve": "gamma:1.8",
        "output_linear": False,
        "demosaic_edge_quality": 3,
    },
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def run(binary, out, names):
    out.mkdir(exist_ok=True, parents=True)
    env = {
        k: v
        for k, v in os.environ.items()
        if not k.startswith(
            ("PROBRAW_", "NEXORAW_", "RUST_ANYTHING_", "PYTHON", "ICC_")
        )
    }
    env.update(
        PYTHONPATH=str(RUST.parent / "src"),
        PYTHONDONTWRITEBYTECODE="1",
        PYTHONUTF8="1",
        PYTHONIOENCODING="utf8",
        ICC_DETERMINISTIC="1",
        COLUMNS="80",
        PROBRAW_NATIVE_ONLY="1",
        OPENBLAS_NUM_THREADS="1",
        OMP_NUM_THREADS="1",
    )
    rows = {}
    with tempfile.TemporaryDirectory(prefix="camera-") as tmp:
        folder = Path(tmp)
        env.update(PROBRAW_HOME=tmp, PROBRAW_SETTINGS_DIR=tmp)
        original = folder / "capture.dng"
        make_dng(original)
        before = digest(original.read_bytes())
        for key in names:
            recipe = RECIPES[key]
            source = original
            if key == "portrait":
                import tifffile

                source = folder / "rotated.dng"
                shutil.copy2(original, source)
                with tifffile.TiffFile(source, mode="r+") as data:
                    data.pages[0].tags[274].overwrite(6)
            input_sha = digest(source.read_bytes())
            result = {}
            for engine, command in (
                ("python", [sys.executable, "-m", "probraw"]),
                ("rust", [str(binary)]),
            ):
                work = folder / (key + "-" + engine)
                work.mkdir()
                shutil.copy2(source, work / original.name)
                (work / "recipe.json").write_text(json.dumps(recipe), encoding="utf-8")
                args = [
                    "develop",
                    original.name,
                    "--recipe",
                    "recipe.json",
                    "--out",
                    "result.tiff",
                ]
                if key == "audit":
                    args += ["--audit-linear", "linear.tiff"]
                proc = subprocess.run(
                    [*command, *args],
                    cwd=work,
                    env=env,
                    capture_output=True,
                    timeout=90,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
                assert digest((work / original.name).read_bytes()) == input_sha
                result[engine] = {
                    "code": proc.returncode,
                    "stdout": proc.stdout,
                    "stderr": proc.stderr,
                }
                for p in work.iterdir():
                    if p.name not in (original.name, "recipe.json") and p.is_file():
                        result[engine][p.name] = p.read_bytes()
            a, b = result.values()
            keys = sorted(a.keys() | b.keys())
            changed = [k for k in keys if a.get(k) != b.get(k)]
            for k in changed:
                if k != "code":
                    for engine, data in result.items():
                        if k in data:
                            (out / f"{key}-{engine}-{k}").write_bytes(data[k])
            rows[key] = {
                "input": input_sha,
                "options": recipe,
                "changed": changed,
                **{
                    label: {
                        k: digest(v) if type(v) is bytes else v for k, v in data.items()
                    }
                    for label, data in result.items()
                },
            }
            print(key, a["code"], b["code"], changed, flush=True)
            (out / "camera.json").write_text(
                json.dumps(
                    {
                        "input": before,
                        "binary": digest(binary.read_bytes()),
                        "cases": rows,
                    },
                    indent=2,
                )
                + "\n",
                encoding="utf-8",
            )
    for key, row in rows.items():
        assert not row["changed"], key
        if key == "invalid_method":
            assert row["python"]["code"] != 0 and "result.tiff" not in row["rust"]
        else:
            assert row["python"]["code"] == 0 and "result.tiff" in row["rust"], key
            if key == "audit":
                assert "linear.tiff" in row["rust"]


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O")
    args = argparse.ArgumentParser()
    args.add_argument("binary", type=Path)
    args.add_argument("out", type=Path)
    args.add_argument("cases", nargs="*")
    opts = args.parse_args()
    run(opts.binary.resolve(strict=True), opts.out, opts.cases or RECIPES)
