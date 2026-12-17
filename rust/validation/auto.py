"""Exercise real auto-profile-batch CLI paths with isolated, synthetic sensor inputs.

Keep direct runs (independent clocks) and controlled comparisons distinct.
For the control, Python reads the original instants of the native execution.
No production clock or observed file is rewritten. All cases use local keys.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
from contextlib import ExitStack, chdir, redirect_stdout, redirect_stderr
from datetime import datetime, timezone
from io import StringIO
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [
    str(ROOT / "src"),
    str(HERE.parent / "functional"),
    str(HERE.parent / "functional/closure"),
]
from probraw.cli import main as oracle
import paths
from battery import identity, settings, sha
from sensor import make_dng
from paths_checked import wait_for_close
from probraw import sidecar, workflow
from probraw.provenance import probraw_proof as proof


def grid(path, scale=1.0, gap=6, clipped=False):
    # Isolated synthetic CFA test card. Only the newly created fixture is mapped.
    import numpy as np
    import tifffile

    make_dng(path, clipped=clipped)
    sensor = tifffile.memmap(path, mode="r+")
    assert sensor.shape == (480, 720)
    sensor_bayer = sensor.copy()
    sensor[:] = 150
    for y in range(4):
        for x in range(6):
            cell = sensor_bayer[
                120 * y + 60 : 120 * y + 62, 120 * x + 60 : 120 * x + 62
            ]
            color = np.clip(np.rint(cell * scale), 0, 65535).astype(sensor.dtype)
            top = 112 + y * 64 + gap
            left = 168 + x * 64 + gap
            n = 32 - gap
            sensor[top : top + 2 * n, left : left + 2 * n] = np.tile(color, (n, n))
    sensor.flush()
    del sensor


EXPECTED = {
    "initial_rejection": (2, None),
    "broken": (2, None),
    "damaged_capture": (0, "validated"),
    "damaged_holdout": (0, "validated"),
    "training_rejection": (2, "rejected"),
    "accepted": (0, "validated"),
    "held_out": (0, "validated"),
    "validation_failure": (2, "rejected"),
    "inconclusive": (0, "validated"),
    "custom_paths": (0, "validated"),
    "without_calibration": (0, "validated"),
    "expired": (2, "expired"),
    "mixed": (0, "validated"),
    "raw_target": (0, "validated"),
    "empty_targets": (2, "validated"),
    "default_model": (2, "rejected"),
}


def setup(folder, name):
    paths.prepare(folder)
    args = next(cmd for key, cmd, _ in paths.plan(False) if key == "auto-batch").copy()
    args.remove("--allow-fallback-detection")
    (folder / "charts/chart.tiff").unlink()
    source = folder / "charts/chart.dng"
    if name in {"initial_rejection", "default_model"}:
        make_dng(source)
        if name == "default_model":
            args += ["--min-confidence", "0", "--allow-fallback-detection"]
    else:
        grid(source)
        model = "-am" if name == "training_rejection" else "-ag"
        with (folder / "base.yml").open("a", encoding="utf8") as f:
            f.write(f'\nargyll_colprof_args: ["-ql", "{model}", "-u", "-R"]\n')
    if name in {"held_out", "validation_failure", "inconclusive", "custom_paths"}:
        reserve = folder / "charts/second.dng"
        if name == "inconclusive":
            make_dng(reserve)
        else:
            grid(reserve, 0.58 if name == "validation_failure" else 0.99)
        args.extend(["--validation-holdout-count", "1"])
    if name == "custom_paths":
        args += [
            "--profile-artifacts",
            "minimal",
            "--development-profile-out",
            "spec/develop.json",
            "--calibrated-recipe-out",
            "spec/master.json",
            "--validation-report",
            "spec/validación.json",
            "--profile-validity-days",
            "10",
            "--camera",
            "Cámara A",
            "--lens",
            "50 mm f/2.8",
        ]
        text = (
            (folder / "base.yml")
            .read_text("utf8")
            .replace("white_balance_mode: fixed", "white_balance_mode: camera_metadata")
            .replace("exposure_compensation: 0.0", "exposure_compensation: 0.5")
        )
        (folder / "base.yml").write_text(text, encoding="utf8")
    if name == "mixed":
        make_dng(folder / "charts/cropped.dng")
        grid(folder / "charts/other.dng", 0.98)
        args[args.index("--profile-workers") + 1] = "2"
        (folder / "work").mkdir()
        (folder / "work/extra.txt").write_bytes(b"keep this file")
    if name == "without_calibration":
        args += ["--no-development-calibration"]
    if name == "expired":
        args += ["--profile-validity-days", "0"]
    if name == "raw_target":
        grid(folder / "targets/target.dng", 0.99)
    if name == "broken":
        source.write_bytes(b"not an image" * 35)
        (folder / "charts/empty.dng").write_bytes(b"")
        truncated = folder / "charts/small.dng"
        make_dng(truncated)
        with truncated.open("rb+") as f:
            f.truncate(1024)
    if name in {"damaged_capture", "damaged_holdout"}:
        (folder / "charts/z-corrupt.dng").write_bytes(b"not a raw file" * 64)
        if name == "damaged_holdout":
            args += ["--validation-holdout-count", "1"]
    if name == "empty_targets":
        (folder / "targets/a.tiff").unlink()
    return args


def now():
    return datetime.now(timezone.utc)


def read(path):
    return json.loads(path.read_bytes())


def execute(args, folder, env):
    return subprocess.run(
        args,
        cwd=folder,
        env=env,
        capture_output=True,
        check=False,
        timeout=1800,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )


def compare_to_reference(root, args, env, window):
    """Re-execute the reference with only the captured generation times."""
    native = root / "native"
    status = (
        read(native / "profile.json")["metadata"]["session_profile_status"]
        if (native / "profile.json").is_file()
        else None
    )
    instant = status["generated_at"] if status else None
    stamps = []
    manifest = native / "renders/batch_manifest.json"
    if manifest.is_file():
        for entry in read(manifest)["entries"]:
            record = native / entry["proof_path"]
            assert entry["proof_sha256"] == sha(record)
            assert entry["output_sha256"] == sha(native / entry["output_tiff"])
            assert entry["source_sha256"] == sha(native / entry["source_raw"])
            stamps.append(read(record)["generated_at_utc"])
    side_times = []
    for p in (native / "targets").glob("*.probraw.json"):
        value = read(p)
        assert value["created_at"] == value["updated_at"]
        side_times.append(value["created_at"])
    for time in [*stamps, *side_times, *([instant] if instant else [])]:
        assert window[0] <= datetime.fromisoformat(time) <= window[1]

    class Clock:
        @staticmethod
        def now(tz):
            return datetime.fromisoformat(stamps.pop(0)).astimezone(tz)

    stdout, stderr = StringIO(), StringIO()
    with ExitStack() as stack:
        stack.enter_context(chdir(root / "input"))
        stack.enter_context(patch.dict(os.environ, env, clear=True))
        stack.enter_context(patch.object(proof, "datetime", Clock))
        if instant:
            override = stack.enter_context(
                patch.object(workflow, "_utc_now_iso", return_value=instant)
            )
        if side_times:
            stack.enter_context(
                patch.object(
                    sidecar, "_utc_now_iso", side_effect=lambda: side_times.pop(0)
                )
            )
        stack.enter_context(redirect_stdout(stdout))
        stack.enter_context(redirect_stderr(stderr))
        code = oracle(args)
        if instant:
            assert override.call_count == 1
        assert not stamps and not side_times
    return subprocess.CompletedProcess(
        args,
        code,
        *(s.getvalue().replace("\n", os.linesep).encode() for s in (stdout, stderr)),
    )


def record(folder, name, result, before):
    final = paths.snapshot(folder)
    assert all(final.get(k) == v for k, v in before.items()), name
    for key in ("stdout", "stderr"):
        (folder.parent / f"{name}.{key}").write_bytes(getattr(result, key))
    return {
        "exit": result.returncode,
        "stdout": hashlib.sha256(result.stdout).hexdigest(),
        "stderr": hashlib.sha256(result.stderr).hexdigest(),
        "outputs": {k: v for k, v in final.items() if k not in before},
    }


def different(native, reference, native_dir, ref_dir):
    details = {}
    for k in ("exit", "stdout", "stderr"):
        if native[k] != reference[k]:
            details[k] = []
    a, b = native["outputs"], reference["outputs"]
    for k in sorted(a.keys() | b.keys()):
        if a.get(k) == b.get(k):
            continue
        fields = []
        if k in a and k in b and k.endswith(".json"):
            fields = paths.changed_fields(read(native_dir / k), read(ref_dir / k)) or [
                ".serialization"
            ]
        details[k] = fields
    return details


def exercise(cli, destination, name, cache):
    root = destination / name
    current = root / "input"
    current.mkdir(parents=True)
    args = setup(current, name)
    before = paths.snapshot(current)
    saved = root / "saved"
    shutil.copytree(current, saved)
    env = settings(root)
    env.update(PROBRAW_ARGYLL_CACHE_DIR=str(cache), PROBRAW_ARGYLL_COLPROF_CACHE="yes")
    fallback = root / "fallback.log"
    restricted = dict(
        env, PROBRAW_NATIVE_ONLY="1", RUST_ANYTHING_FALLBACK_LOG=str(fallback)
    )
    start = now().replace(microsecond=0)
    result = execute([cli, *args], current, restricted)
    end = now()
    native = record(current, "native", result, before)
    proof_count = 0
    if result.returncode == 0:
        for item in read(current / "renders/batch_manifest.json")["entries"]:
            check = execute(
                [
                    cli,
                    "verify-proof",
                    item["proof_path"],
                    "--tiff",
                    item["output_tiff"],
                    "--raw",
                    item["source_raw"],
                ],
                current,
                restricted,
            )
            assert check.returncode == 0, (name, "Proof", check.returncode)
            proof_count += 1
    assert not fallback.read_bytes(), name
    wait_for_close(current, root / "native")
    shutil.copytree(saved, current)
    direct = record(
        current,
        "direct",
        execute([sys.executable, "-m", "probraw", *args], current, env),
        before,
    )
    wait_for_close(current, root / "direct")
    wait_for_close(saved, current)
    # A fresh interpreter keeps forked reference workers free of LibRaw
    # threads left by previous cases. It does not change the start method.
    run_control = execute(
        [
            sys.executable,
            str(Path(__file__).resolve()),
            "--control",
            str(root),
            start.isoformat(),
            end.isoformat(),
            *args,
        ],
        current,
        env,
    )
    control = record(current, "control", run_control, before)

    wait_for_close(current, root / "control")
    summary = {
        "args": args,
        "originals_unchanged": True,
        "delegations": 0,
        "proof_count": proof_count,
        "native": native,
        "direct": direct,
        "controlled": control,
        "direct_differences": different(
            native, direct, root / "native", root / "direct"
        ),
        "controlled_differences": different(
            native, control, root / "native", root / "control"
        ),
    }
    path = root / "native/profile.json"
    if path.exists():
        doc = read(path)
        status = doc["metadata"]["session_profile_status"]
        summary.update(
            status=status["status"],
            validation=status["validation_status"],
            training=status["training_status"],
            mean=doc["error_summary"]["mean_delta_e2000"],
            max=doc["error_summary"]["max_delta_e2000"],
        )
    expected, state = EXPECTED[name]
    summary["expected_outcome"] = (
        native["exit"] == direct["exit"] == control["exit"] == expected
        and summary.get("status") == state
        and proof_count == (1 if expected == 0 else 0)
    )
    if name in {"held_out", "validation_failure", "inconclusive", "custom_paths"}:
        expected_validation = {
            "validation_failure": "rejected",
            "inconclusive": "not_validated",
        }.get(name, "validated")
        summary["expected_outcome"] &= summary.get("validation") == expected_validation
    if name in {"damaged_capture", "damaged_holdout"} and result.returncode == 0:
        doc = json.loads(result.stdout)
        summary["expected_outcome"] &= doc["chart_captures_used"] == 1
        summary["expected_outcome"] &= all(
            row["reason"] == "processing_error" for row in doc["chart_captures_skipped"]
        )
        summary["expected_outcome"] &= len(doc["chart_captures_skipped"]) == (
            1 if name == "damaged_holdout" else 2
        )
        if name == "damaged_holdout":
            summary["expected_outcome"] &= summary.get("validation") == "not_validated"
    return summary


def main():
    if sys.flags.optimize:
        raise SystemExit("Ejecutar sin -O")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--cache", type=Path)
    parser.add_argument("--only", nargs="+", choices=tuple(EXPECTED))
    args = parser.parse_args()
    cli, _gui, build = identity()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    cache = args.cache.resolve() if args.cache else out / "profile-cache"
    cases = {}
    build.pop("desktop_sha256")
    build.update(
        comparison="independent, then shared profile and signing instants", cases=cases
    )
    for name in args.only or EXPECTED:
        info = exercise(cli, out, name, cache)
        cases[name] = info
        print(
            name,
            info["expected_outcome"],
            info.get("status"),
            info.get("validation"),
            "direct",
            list(info["direct_differences"]),
            "control",
            str(info["controlled_differences"])[:360],
            flush=True,
        )
        (out / "auto.json").write_text(
            json.dumps(build, ensure_ascii=False, indent=2) + "\n",
            encoding="utf8",
            newline="\n",
        )
    assert sha(cli) == build["cli_sha256"]
    if any(
        not d["expected_outcome"] or d["controlled_differences"] for d in cases.values()
    ):
        return 2
    return 0


if __name__ == "__main__":
    if sys.argv[1:2] == ["--control"]:
        if sys.flags.optimize:
            raise SystemExit("Ejecutar sin -O")
        result = compare_to_reference(
            Path(sys.argv[2]),
            sys.argv[5:],
            dict(os.environ),
            tuple(datetime.fromisoformat(v) for v in sys.argv[3:5]),
        )
        sys.stdout.buffer.write(result.stdout)
        sys.stderr.buffer.write(result.stderr)
        sys.exit(result.returncode)
    sys.exit(main())
