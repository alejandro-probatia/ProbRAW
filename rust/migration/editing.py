"""Instrument a disposable copy of the real window. Compare to Python, with no visible UI."""

import hashlib
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import tifffile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "functional"))
import desktop_probe
from battery import ROOT, RUST, identity, settings, sha


def run(out):
    _cli, _gui, build = identity()
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        folder = Path(tmp)
        template = (RUST / "functional/actions.inc").read_text("utf8")
        actions = (
            template[: template.index("    tabs->setCurrentIndex(1);")]
            + (HERE / "editing.inc").read_text("utf8")
            + "\n"
            + template[template.index('    measured["window_shown"]') :]
        )
        (folder / "actions.inc").write_text(actions, encoding="utf8")
        desktop_probe.HERE = folder
        desktop_probe.CARGO_OUT = RUST / "target/editing-desktop"
        desktop_probe.PROBE = (
            desktop_probe.CARGO_OUT / "release" / desktop_probe.PROBE.name
        )
        if "--reuse" not in sys.argv:
            desktop_probe.compile_probe()
        demo = folder / "demo"
        raw = demo / "session/01_ORG"
        raw.mkdir(parents=True)
        from probraw.profile.builder import build_matrix_shaper_icc

        matrix = np.array(
            [[0.436, 0.385, 0.143], [0.222, 0.717, 0.061], [0.014, 0.097, 0.714]]
        )
        (demo / "lab.icc").write_bytes(
            build_matrix_shaper_icc("Gamut fixture", matrix, 2.2)
        )
        dest = folder / "results"
        dest.mkdir()
        shutil.copyfile(
            ROOT / "testdata/charts/synthetic_colorchecker.tiff", raw / "01.tiff"
        )
        shutil.copyfile(RUST / "fixtures/images/ramp.tiff", raw / "02.tiff")
        import cv2

        yy, xx = np.mgrid[0:180, 0:180].astype(np.float32)
        a = np.deg2rad(5.0)
        edge = (
            (xx - 90) * np.float32(np.cos(a)) + (yy - 90) * np.float32(np.sin(a)) > 0
        ).astype(np.float32)
        edge = cv2.GaussianBlur(edge, (0, 0), sigmaX=1.2, sigmaY=1.2)
        edge = np.rint(np.repeat(edge[:, :, None], 3, axis=2) * 65535.0).astype(
            np.uint16
        )
        tifffile.imwrite(raw / "03.tiff", edge, photometric="rgb", metadata=None)
        sys.path.insert(0, str(RUST / "functional/closure"))
        from sensor import make_dng

        make_dng(raw / "04.DNG")
        originals = {f: sha(f) for f in raw.iterdir()}
        env = settings(folder)
        env.update(PROBRAW_NATIVE_ONLY="1", HOME=str(folder), USERPROFILE=str(folder))
        env["PATH"] = os.pathsep.join(
            p
            for p in env["PATH"].split(os.pathsep)
            if p and not shutil.which("python", path=p)
        )
        proc = subprocess.run(
            [desktop_probe.PROBE, "--check-layout-offscreen", demo, "1800x1020", dest],
            cwd=folder,
            env=env,
            check=False,
            capture_output=True,
            timeout=240,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        if proc.returncode:
            print(proc.stderr.decode(errors="replace")[-1400:])
            raise RuntimeError(proc.returncode)
        obs = json.loads((dest / "probe.json").read_bytes())
        assert obs["actions_ok"] and not obs["window_shown"]
        assert all(sha(f) == v for f, v in originals.items())
        saved = demo / "session/00_configuraciones/adjustment_profiles"
        profiles = sorted(p.parent.parent.name for p in saved.rglob("profile.json"))
        assert profiles == ["color_contrast", "detail", "raw_export"]
        from probraw.raw.preview import apply_tone_curve
        from probraw.ui.window.display import DisplayControlsMixin

        view = DisplayControlsMixin()
        base = tifffile.imread(dest / "base.tiff")
        image = base.astype(np.float32) / 65535
        crop = base[60:300, 90:450]
        points = [(0.0, 0.0), (0.25, 0.43), (0.75, 0.84), (1.0, 1.0)]

        def quantize(a):
            from probraw.core.utils import _quantize_float_to_uint16_tiled

            return _quantize_float_to_uint16_tiled(a)

        expected = {
            "crop": crop,
            "redo": crop,
            "undo": base,
            "linear": base,
            "turn": quantize(view._rotate_output_image(image, 90)),
            "level": quantize(
                view._rotate_output_image(image, math.degrees(math.atan2(24, 320)))
            ),
            "curve": quantize(apply_tone_curve(image, points)),
        }
        results = {}
        for name, expected_pixels in expected.items():
            item = dest / (name + ".tiff")
            observed = tifffile.imread(item)
            assert expected_pixels.shape == observed.shape, (
                name,
                observed.shape,
                expected_pixels.shape,
            )
            different = int(np.count_nonzero(observed != expected_pixels))
            error = int(np.max(np.abs(observed.astype(np.int32) - expected_pixels)))
            template = dest / "base.tiff"
            with tifffile.TiffFile(template) as tif:
                icc = tif.pages[0].tags[34675].value
            from probraw.core.utils import _write_tiff_array

            gold = dest / ("python-" + name + ".tiff")
            _write_tiff_array(
                gold,
                np.ascontiguousarray(expected_pixels),
                icc_profile=icc,
                compression=None,
            )
            results[name] = {
                "different": different,
                "max_abs_diff": error,
                "shape": list(observed.shape),
                "sha256": sha(item),
                "reference_sha256": sha(gold),
            }
            print(name, observed.shape, different, error, sha(item) == sha(gold))
        from probraw.analysis.mtf import analyze_slanted_edge_mtf

        mtf = analyze_slanted_edge_mtf(
            edge.astype(np.float32) / 65535, (25, 25, 130, 130)
        )
        mtf_ref = {
            k: getattr(mtf, k)
            for k in ("mtf50", "mtf50p", "mtf30", "mtf10", "acutance")
        }
        print("MTF", mtf_ref, obs["mtf"])
        from probraw.profile.gamut import build_gamut_pair_diagnostics

        def spec(name):
            return (
                {"kind": "standard", "key": name}
                if name
                else {"kind": "icc", "path": str(demo / "lab.icc")}
            )

        gamut = []
        for a, b in [
            ("adobe_rgb", "srgb"),
            ("prophoto_rgb", "adobe_rgb"),
            ("srgb", "prophoto_rgb"),
            ("", "srgb"),
        ]:
            payload = build_gamut_pair_diagnostics(profile_a=spec(a), profile_b=spec(b))
            assert not payload["skipped"], payload["skipped"]
            gamut.append([item["inside_samples"] for item in payload["comparisons"]])
        assert obs["gamut_counts"] == gamut, (obs["gamut_counts"], gamut)
        print("Gamut", gamut)
        build["gamut_python"] = gamut
        assert obs["cache"] and not obs["window_shown"]
        build.update(
            mtf_python=mtf_ref,
            mtf_differences={
                k: obs["mtf"][k] - v for k, v in mtf_ref.items() if obs["mtf"][k] != v
            },
            actions=obs,
            profiles=profiles,
            files=results,
            originals_unchanged=True,
            probe_sha256=sha(desktop_probe.PROBE),
            harness_sha256=hashlib.sha256(actions.encode()).hexdigest(),
        )
        (out / "editing.json").write_text(
            json.dumps(build, ensure_ascii=False, indent=2) + "\n",
            encoding="utf8",
            newline="\n",
        )
        assert all(r["sha256"] == r["reference_sha256"] for r in results.values())


if __name__ == "__main__":
    if sys.flags.optimize:
        raise SystemExit("Ejecutar sin -O")
    run(Path(sys.argv[1]).resolve())
