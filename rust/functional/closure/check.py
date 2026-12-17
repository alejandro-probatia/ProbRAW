"""Exercise actual actions, compare exported pixels, decode proofs and check originals."""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import tifffile
from sensor import ROOT, make_dng

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import desktop_probe
from battery import NEF, RUST, identity, settings, sha
from reference import seed

# Separate analysis builds must never replace a running probe.
desktop_probe.CARGO_OUT = RUST / "target/closure-desktop"
desktop_probe.PROBE = desktop_probe.CARGO_OUT / "release" / desktop_probe.PROBE.name


def compare(raw, actual, space, work):
    """Reconstruct the desktop output independently with ProbRAW's Python pipeline."""
    import numpy as np

    from probraw.core.models import Recipe
    from probraw.profile.export import write_profiled_tiff
    from probraw.raw.pipeline import develop_standard_output_array

    recipe = Recipe(
        white_balance_mode="camera_metadata",
        output_space=space,
        profiling_mode=False,
        output_linear=False,
        tone_curve={
            "srgb": "srgb",
            "adobe_rgb": "gamma:2.2",
            "prophoto_rgb": "gamma:1.8",
        }[space],
    )
    expected = work / (space + ".tif")
    pixels = develop_standard_output_array(raw, recipe)
    write_profiled_tiff(
        expected,
        pixels,
        recipe=recipe,
        profile_path=None,
        generic_profile_dir=work / "generic",
        tiff_compression="none",
    )
    del pixels
    result = {
        "reference_sha256": sha(expected),
        "identical": sha(expected) == sha(actual),
    }
    if not result["identical"]:
        a, b = tifffile.imread(actual), tifffile.imread(expected)
        result["same_shape"] = a.shape == b.shape
        if a.shape == b.shape:
            result["different_samples"] = sum(
                int(np.count_nonzero(i != j)) for i, j in zip(a, b)
            )
            result["max_abs_diff"] = max(
                int(np.max(np.abs(i.astype(np.int32) - j))) for i, j in zip(a, b)
            )
    return result


def harness():
    source = (HERE.parent / "actions.inc").read_text(encoding="utf8")
    source = source.replace(
        '    saveAs("exposure.tiff",save);',
        """    saveAs("exposure.tiff",save);
    auto *vibrance=right->findChild<QSlider*>("slider_vibrance");
    auto *sharp=right->findChild<QSlider*>("slider_sharpen");
    auto *lightness=right->findChild<QSlider*>("slider_render_brightness");
    if(qEnvironmentVariableIsSet("QA_FLOW")){
        auto beforeEdit=viewer->result().toImage();
        vibrance->setValue(45);
        sharp->setValue(55);
        settle();
        measured["detail_changes_display"]=beforeEdit!=viewer->result().toImage();
        saveAs("adjusted.tiff",save);
        history(false);settle();history(false);settle();
        measured["undo_adjustments"]=beforeEdit==viewer->result().toImage();
    }""",
    )
    source = source.replace(
        '        measured["first_nef_exposure"]',
        """        measured["seed_detail"]=sharp->value();
        measured["seed_brightness"]=lightness->value();
        measured["first_nef_exposure"]""",
    )
    source = source.replace(
        '        measured["next_nef_balance"]',
        """        measured["restored_detail"]=sharp->value();
        measured["restored_brightness"]=lightness->value();
        measured["wb_mode"]=QJsonDocument::fromJson(text(editor.photo_state()).toUtf8()).object()["wb"].toString();
        measured["next_nef_balance"]""",
    )
    # After a reset the default selection is ProPhoto, never assume sRGB.
    source = source.replace(
        "const auto screenNEF=",
        "space->setCurrentIndex(0); emit space->activated(0); settle();\n"
        '            measured["nef_start_space"]=space->currentText();\n'
        "            const auto screenNEF=",
    )
    source = source.replace(
        'saveAs("nef-prophoto.tiff",save);',
        'saveAs("nef-prophoto.tiff",save);\n'
        "            space->setCurrentIndex(1); emit space->activated(1); settle();\n"
        '            saveAs("nef-adobe.tiff",save);',
    )
    source = source.replace(
        '    measured["window_shown"]',
        (HERE / "end.inc").read_text(encoding="utf8")
        + '\n    measured["window_shown"]',
    )
    return source


def run(private, real, compile):
    private.mkdir(parents=True, exist_ok=True)
    cli, _, info = identity()
    with tempfile.TemporaryDirectory(dir=private) as td:
        case = Path(td)
        if compile:
            (case / "actions.inc").write_text(harness(), encoding="utf8")
            desktop_probe.HERE = case
            desktop_probe.compile_probe()
        demo, dest = case / "demo", case / "result"
        raw = demo / "session/01_ORG"
        raw.mkdir(parents=True)
        dest.mkdir()
        shutil.copyfile(
            ROOT / "testdata/charts/synthetic_colorchecker.tiff", raw / "01.tiff"
        )
        shutil.copyfile(RUST / "fixtures/images/ramp.tiff", raw / "02.tiff")
        make_dng(raw / "06.DNG")
        make_dng(raw / "07.DNG", clipped=True)
        for file in ("03.NEF", "04.NEF"):
            shutil.copyfile(NEF if real else raw / "06.DNG", raw / file)
        seed(raw / "03.NEF")
        (raw / "05.tiff").write_bytes(b"broken")
        originals = {p: sha(p) for p in raw.iterdir() if p.suffix != ".json"}
        output = demo / "session/02_DRV"
        output.mkdir()
        (output / "01.tiff").write_bytes(b"occupied")
        env = settings(case)
        env.update(HOME=td, USERPROFILE=td, PROBRAW_NATIVE_ONLY="1", QA_EXPORT_NEF="1")
        if not real:
            env["QA_FLOW"] = "1"
        env["PATH"] = os.pathsep.join(
            d
            for d in env["PATH"].split(os.pathsep)
            if d and not shutil.which("python", path=d)
        )
        assert not shutil.which("python", path=env["PATH"])
        proc = subprocess.run(
            [desktop_probe.PROBE, "--check-layout-offscreen", demo, "1800x1020", dest],
            cwd=case,
            env=env,
            timeout=900,
            capture_output=True,
            check=False,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        (private / "qt.log").write_bytes(proc.stderr)
        if proc.returncode:
            raise RuntimeError((proc.returncode, proc.stderr[-1200:]))
        obs = json.loads((dest / "probe.json").read_bytes())
        info.update(
            instrumented=True,
            probe_sha256=sha(desktop_probe.PROBE),
            harness_sha256=hashlib.sha256(harness().encode()).hexdigest(),
            input_sha256=sha(raw / "04.NEF"),
            sensor="NEF" if real else "synthetic DNG",
            observed=obs,
            files={},
            proofs=[],
        )
        expected = {
            "nef-prophoto.tiff": "prophoto_rgb",
            "nef-srgb.tiff": "srgb",
            "nef-adobe.tiff": "adobe_rgb",
        }
        from probraw.profile.generic import find_standard_output_profile

        for p in sorted([*dest.glob("*.tiff"), *output.glob("*.tiff")]):
            if p.name == "01.tiff":
                continue
            with tifffile.TiffFile(p) as tiff:
                page = tiff.pages[0]
                profile = page.tags.get(34675)
                icc = hashlib.sha256(profile.value).hexdigest() if profile else None
                info["files"][p.name] = {
                    "bits": page.bitspersample,
                    "channels": page.samplesperpixel,
                    "width": page.imagewidth,
                    "height": page.imagelength,
                    "icc": icc,
                    "sha256": sha(p),
                }
                if p.name in expected:
                    info["files"][p.name]["correct_icc"] = icc == sha(
                        find_standard_output_profile(expected[p.name])
                    )
        for name, space in expected.items():
            info["files"][name].update(
                compare(raw / "04.NEF", dest / name, space, case)
            )
            print(name, info["files"][name], flush=True)
        for p in sorted(output.glob("*.probraw.proof.json")):
            tiff = Path(str(p).removesuffix(".probraw.proof.json"))
            checked = subprocess.run(
                [cli, "verify-proof", p, "--tiff", tiff],
                cwd=case,
                env=env,
                capture_output=True,
                check=False,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            info["proofs"].append({"tiff": tiff.name, "exit": checked.returncode})
        if not real and (dest / "session.mediciones/control.json").exists():
            control = json.loads(
                (dest / "session.mediciones/control.json").read_bytes()
            )
            info["chart"] = {
                key: control[key]
                for key in (
                    "training_accepted",
                    "independent_validation",
                    "mean_delta_e2000",
                    "max_delta_e2000",
                    "icc_sha256",
                    "source_sha256",
                )
            }
        info["originals_unchanged"] = all(sha(p) == v for p, v in originals.items())
        info["collision_protected"] = (output / "01.tiff").read_bytes() == b"occupied"
        info["sidecar"] = json.loads((raw / "03.NEF.probraw.json").read_bytes())[
            "recipe"
        ]["exposure_compensation"]
        info["audit_count"] = len(list((output / "_linear_audit").glob("*.tiff")))
        info["manifest_count"] = len(list(output.glob("batch_manifest*.json")))
        info["session_rows"] = [
            item["status"]
            for item in json.loads(
                (demo / "session/00_configuraciones/session.json").read_bytes()
            )["queue"]
        ]
        (private / "check.json").write_text(
            json.dumps(info, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
        )
        print({k: v for k, v in obs.items() if k not in ("menus", "buttons")})
        print(info.get("chart"), info["proofs"])
        assert (
            info["originals_unchanged"]
            and info["collision_protected"]
            and not obs["window_shown"]
        )
        assert (
            obs["first_nef_exposure"] == 0.85
            and obs["next_nef_exposure"] == obs["second_tiff_exposure"] == 0
        )
        assert (
            obs["reopened_ev"] == info["sidecar"] == 0.65
            and obs["next_nef_space"] == "ProPhoto RGB"
        )
        assert (
            obs["nef_space_changes_display"]
            and obs["nef_space_changes_histogram_input"]
        )
        assert all(
            file["icc"] and file["bits"] == 16 and file["channels"] == 3
            for file in info["files"].values()
        )
        assert len({info["files"][p]["sha256"] for p in expected}) == 3
        assert (obs["seed_detail"], obs["seed_brightness"]) == (55, 31)
        assert (
            obs["restored_detail"] == obs["restored_brightness"] == 0
            and obs["wb_mode"] == "camera_metadata"
        )
        assert all(
            info["files"][p]["correct_icc"] and info["files"][p]["identical"]
            for p in expected
        )
        assert (
            info["files"]["default.tiff"]["sha256"]
            != info["files"]["srgb.tiff"]["sha256"]
        )
        if not real:
            assert (
                obs["color_enabled"]
                and obs["detail_enabled"]
                and obs["detail_changes_display"]
                and obs["undo_adjustments"]
            )
            assert (
                info["files"]["adjusted.tiff"]["sha256"]
                != info["files"]["exposure.tiff"]["sha256"]
            )
            assert (
                info["files"]["01_v002.tiff"]["sha256"]
                == info["files"]["exposure.tiff"]["sha256"]
            )
            assert (
                info["files"]["04.tiff"]["sha256"]
                == info["files"]["nef-adobe.tiff"]["sha256"]
            )
            assert obs["states"] == info["session_rows"] == ["done", "done", "error"]
            assert (
                info["manifest_count"] == 1
                and info["audit_count"] == len(info["proofs"]) == 2
            )
            assert all(row["exit"] == 0 for row in info["proofs"])
            assert (
                obs["clipping_rejected"]
                and obs["chart_generated"]
                and obs["chart_applied"]
            )
            assert info["chart"]["icc_sha256"] == info["files"]["session.tiff"]["icc"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("private", type=Path)
    parser.add_argument("--reuse", action="store_true")
    parser.add_argument("--real", action="store_true")
    opt = parser.parse_args()
    run(opt.private.resolve(), opt.real, not opt.reuse)
