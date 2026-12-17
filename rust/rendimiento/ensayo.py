"""Reproduce the beta startup defect and verify the packaged policy independently."""

import argparse
import hashlib
import json
import os
import sys
import tempfile
from dataclasses import asdict, replace
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parents[1] / "src")]
from fixtures.performance_bytecheck import CONFIG, POLICY, WRITE, scenarios
from recorridos.material import autonomous, call, environment

from probraw import performance as perf

THREADS = dict(
    zip(
        perf.CONFIGURED_ENV_KEYS[4:],
        ("native_threads", "opencv_threads", "batch_native_threads", "blas_threads"),
        strict=True,
    )
)
MODES = ("conservative", "balanced", "aggressive")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def tests():
    yield from scenarios()
    for mode in MODES:
        for installed in (None, "valid"):
            yield (
                "save-" + mode + ("-installed" if installed else ""),
                ["--path", WRITE, "--out", "data.json", "--mode", mode],
                {},
                installed,
            )
    yield "preview-installed", ["--mode=balanced"], {}, "valid"
    yield (
        "unicode",
        [],
        {
            "PROBRAW_NATIVE_THREADS": " +٣ ",
            "PROBRAW_OPENCV_THREADS": "２",
            "PROBRAW_BLAS_THREADS": "-１",
            "PROBRAW_BATCH_NATIVE_THREADS": "１_６",
        },
        None,
    )
    for force in ("0", "1"):
        yield (
            "manual-" + force,
            [],
            {
                "PROBRAW_PERFORMANCE_FORCE": force,
                "PROBRAW_NATIVE_THREADS": "3",
                "OMP_NUM_THREADS": "7",
                "PROBRAW_BATCH_NATIVE_THREADS": "16",
            },
            "valid",
        )
    yield "bad-version", [], {}, "nonnumeric"
    yield "bad-structure", [], {}, "list"
    yield "bad-field", [], {}, "bad-field"
    yield (
        "explicit-mode",
        ["--mode=conservative"],
        {"PROBRAW_PERFORMANCE_MODE": "fast"},
        "valid",
    )
    yield (
        "disabled-explicit",
        ["--mode=conservative"],
        {"PROBRAW_DISABLE_PERFORMANCE_CONFIG": "yes", "PROBRAW_NATIVE_THREADS": "3"},
        "valid",
    )
    yield "independent-python", [], {"PYTHON_CPU_COUNT": "4"}, None


def seed(kind, saved):
    if not kind:
        return None
    if kind == "list":
        return b"[]"
    if kind == "invalid":
        return b"{"
    item = asdict(saved)
    if kind == "bad-field":
        item["opencv_threads"] = "non-numeric"
    return json.dumps(
        {
            "policy_version": {"version": 0, "nonnumeric": "oops"}.get(kind, 1),
            "hardware_signature": "other"
            if kind == "changed"
            else saved.hardware_signature,
            "policy": item,
        }
    ).encode()


def run(base, cmd, args, env, initial):
    base.mkdir()
    if initial:
        file = base / POLICY
        file.parent.mkdir()
        file.write_bytes(initial)
    start = datetime.now(UTC)
    result = call([*cmd, "tune-performance", *args], base, env)
    end = datetime.now(UTC)
    files = {
        f.relative_to(base).as_posix(): f.read_bytes()
        for f in base.rglob("*")
        if f.is_file()
    }
    assert files.pop(POLICY, None) == initial
    output = {
        "status": result.returncode,
        "stdout": sha(result.stdout),
        "stderr": sha(result.stderr),
        "files": {k: sha(v) for k, v in files.items()},
    }
    data = json.loads(result.stdout or files.get(WRITE, b"{}"))
    return output, data, files, start, end


def snapshot(host, reported):
    free = reported["available_memory_bytes"]
    if host.available_memory_bytes is None:
        assert free is None
    else:
        assert 0 < free <= host.total_memory_bytes and free % 1024 == 0
    current = replace(host, available_memory_bytes=free)
    assert reported == asdict(current)
    return current


def serialize(value, ascii=False, end=""):
    return (
        (json.dumps(value, indent=2, ensure_ascii=ascii) + end)
        .replace("\n", os.linesep)
        .encode()
    )


def expected(name, argv, extra, kind, host, saved, native, reference):
    obs, data, files, before, after = native
    errors = name in ("bad-path", "bad-report", "write-before-error")
    assert obs["status"] == (2 if errors else 0)
    if errors:
        assert (
            obs["stderr"] == reference[0]["stderr"]
            and obs["stdout"] == reference[0]["stdout"]
        )
        if not data:
            assert obs == reference[0] and not files
            return {}
    else:
        assert obs["stderr"] == sha(b"")
    hw = snapshot(host, data["hardware"])
    mode = next((arg.split("=")[1] for arg in argv if arg.startswith("--mode=")), None)
    if "--mode" in argv:
        mode = argv[argv.index("--mode") + 1]
    # Run the original formula *before* configure_runtime can insert any defaults.
    with patch.dict(os.environ, extra, clear=True):
        rec = perf.recommend_policy(hw, mode=mode)
        active = perf.recommend_policy(hw)
        disabled = perf._env_flag(perf.DISABLE_ENV, default=False)
        force = perf._env_flag(perf.FORCE_ENV, default=False)
    loaded = kind == "valid" and not disabled and not extra.get(perf.MODE_ENV)
    if loaded:
        active = saved
        if not force:
            overrides = {
                field: max(1, int(extra[key]))
                for key, field in THREADS.items()
                if key in extra
            }
            active = replace(active, **overrides)
    cap = max(
        1, min(active.batch_worker_cap, hw.usable_cpus // active.batch_native_threads)
    )
    active = replace(active, batch_worker_cap=cap)
    variables = {} if disabled else active.environment()
    for key in perf.CONFIGURED_ENV_KEYS:
        if key in extra and (disabled or not force):
            variables[key] = extra[key]
    export = "--path" in argv
    expected_files = {}
    if export:
        stamp = datetime.fromisoformat(data["generated_at"])
        assert (
            before <= stamp <= after
            and data["generated_at"] == stamp.astimezone(UTC).isoformat()
        )
        payload = {
            "schema": "probraw-performance-policy",
            "policy_version": 1,
            "generated_at": data["generated_at"],
            "managed_by": "probraw",
            "hardware_signature": host.signature,
            "hardware": asdict(hw),
            "policy": asdict(rec),
            "environment": rec.environment(),
        }
        expected_files[WRITE] = serialize(payload)
        if not errors:
            payload["written_path"] = str(Path(WRITE))
    else:
        payload = {
            "hardware": asdict(hw),
            "hardware_signature": host.signature,
            "configured_policy_path": str(Path(POLICY)),
            "configured_policy_loaded": loaded,
            "recommended_policy": asdict(rec),
            "active_policy": asdict(active),
            "environment": variables,
        }
    parsed = payload.copy()
    if export and "--quiet" in argv:
        parsed.pop("written_path", None)
    assert data == parsed, (name, [k for k in parsed if data.get(k) != parsed[k]])
    if not errors:
        stdout = b"" if export and "--quiet" in argv else serialize(payload, end="\n")
        assert obs["stdout"] == sha(stdout), (name, "stdout")
        for i, arg in enumerate(argv):
            if arg == "--out":
                expected_files[argv[i + 1]] = serialize(payload, ascii=True)
            if arg.startswith("--out="):
                expected_files[arg[6:]] = serialize(payload, ascii=True)
    assert files == expected_files, (name, files.keys(), expected_files.keys())
    return {
        key: data[key]
        for key in (
            "policy",
            "recommended_policy",
            "active_policy",
            "configured_policy_loaded",
            "environment",
        )
        if key in data
    }


def check(cli, previous, out):
    with tempfile.TemporaryDirectory(prefix="probraw-hilos-") as temp:
        root = Path(temp)
        env = environment(root, cli)
        for key in perf.CONFIGURED_ENV_KEYS:
            env.pop(key, None)
        env[CONFIG] = POLICY
        with patch.dict(os.environ, env, clear=True):
            host = perf.detect_hardware()
            saved = perf.recommend_policy(host, mode="conservative")
        report = {
            "cli": sha(cli.read_bytes()),
            "previous": sha(previous.read_bytes()),
            "cpus": host.usable_cpus,
            "signature": host.signature,
            "cases": {},
        }
        for name, args, extra, kind in tests():
            case = root / name
            case.mkdir()
            assert (
                "--write-system" not in args or args[args.index("--path") + 1] == WRITE
            )
            initial = seed(kind, saved)
            inputs = env | extra
            log = case / "fallback.log"
            native = autonomous(inputs) | {"RUST_ANYTHING_FALLBACK_LOG": str(log)}
            if "PYTHON_CPU_COUNT" in extra:
                native["PYTHON_CPU_COUNT"] = extra["PYTHON_CPU_COUNT"]
            py = run(
                case / "beta", [sys.executable, "-m", "probraw"], args, inputs, initial
            )
            old = run(case / "before", [previous], args, native, initial)
            new = run(case / "rust", [cli], args, native, initial)
            assert log.read_bytes() == b""
            model = expected(name, args, extra, kind, host, saved, new, py)
            summaries = [
                {k: v for k, v in side[1].items() if k in model}
                for side in (py, old, new)
            ]
            assert summaries[2] == model
            row = {
                "python": py[0],
                "previous": old[0],
                "rust": new[0],
                "checked": model,
                "previous_policy": summaries[1],
                "beta_policy": summaries[0],
                "changes": [k for k in model if summaries[0].get(k) != model[k]],
            }
            report["cases"][name] = row
            print(
                name,
                py[0]["status"],
                old[0]["status"],
                new[0]["status"],
                row["changes"],
                flush=True,
            )
        out.write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
            newline="\n",
        )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Se necesitan aserciones")
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("cli", "previous", "output"):
        parser.add_argument(key, type=Path)
    opts = parser.parse_args()
    check(
        opts.cli.resolve(strict=True), opts.previous.resolve(strict=True), opts.output
    )
