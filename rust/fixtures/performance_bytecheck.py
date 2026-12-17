"""Compare tune-performance without reading or writing a system policy."""
from __future__ import annotations

import argparse
from contextlib import chdir, redirect_stderr, redirect_stdout
from dataclasses import asdict, replace
from datetime import datetime, timezone
from io import StringIO
import json
import os
from pathlib import Path
import subprocess
import tempfile
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[2]
CRATE = ROOT / "rust/app"
EXE = CRATE / "target/release" / ("probraw-local.exe" if os.name == "nt" else "probraw-local")
CONFIG = "PROBRAW_PERFORMANCE_CONFIG"
POLICY = "private/active.json"
WRITE = "settings/equipo á.json"


def scenarios():
    yield "diagnostic", [], {}, None
    yield "quiet-report", ["--quiet", "--out", "report.json"], {}, None
    for mode in ["balanced", "aggressive", "conservative"]:
        yield mode, ["--mode", mode, "--out=report.json"], {}, None
    yield "mode-env", [], {"PROBRAW_PERFORMANCE_MODE": "safe"}, None
    yield "disabled", ["--mode=aggressive"], {"PROBRAW_DISABLE_PERFORMANCE_CONFIG": "1"}, None
    yield "overrides", [], {
        "PROBRAW_NATIVE_THREADS": "3", "PROBRAW_OPENCV_THREADS": "2",
        "PROBRAW_BATCH_NATIVE_THREADS": "1", "PROBRAW_BLAS_THREADS": "5",
        "OMP_NUM_THREADS": "99", "PROBRAW_PERFORMANCE_FORCE": "YES",
    }, None
    yield "installed", [], {}, "valid"
    yield "forced", ["--mode", "aggressive"], {"PROBRAW_PERFORMANCE_FORCE": "1"}, "valid"
    yield "different-machine", [], {}, "changed"
    yield "unsupported-version", [], {}, "version"
    yield "broken", [], {}, "invalid"
    yield "ignore-installed", [], {"PROBRAW_PERFORMANCE_MODE": "fast"}, "valid"
    yield "write", ["--path", WRITE], {}, None
    yield "write-and-report", ["--path", WRITE, "--out", "result.json", "--quiet"], {}, None
    yield "alternate-system", ["--write-system", "--path", WRITE, "--out", "result.json"], {}, "valid"
    yield "write-with-mode", ["--mode=aggressive", "--path", WRITE, "--quiet"], {
        "PROBRAW_DISABLE_PERFORMANCE_CONFIG":"true",
    }, None
    yield "disabled-installed", [], {"PROBRAW_DISABLE_PERFORMANCE_CONFIG": "yes"}, "valid"
    yield "thread-formats", [], {
        "PROBRAW_NATIVE_THREADS": "1_2", "PROBRAW_OPENCV_THREADS": "auto",
        "PROBRAW_BATCH_NATIVE_THREADS": "-1", "PROBRAW_BLAS_THREADS": "0",
    }, None
    yield "bad-path", ["--path", "."], {}, None
    yield "bad-report", ["--out", "."], {}, None
    yield "write-before-error", ["--path", WRITE, "--out", "."], {}, None


def run(binary=None):
    if binary is None:
        subprocess.run(["cargo", "build", "--release", "--locked", "--bin", "probraw-local"],
                       cwd=CRATE, check=True)
    binary = (binary or EXE).resolve(strict=True)
    with tempfile.TemporaryDirectory(prefix="probraw-configuration-") as root:
        # probraw.cli configures the runtime during import, so isolate even
        # that first read inside the test directory.
        with patch.dict(os.environ, {CONFIG: str(Path(root) / "absent.json")}):
            from probraw import performance as perf
            from probraw.cli import main as original
        excluded = set(perf.CONFIGURED_ENV_KEYS) | {CONFIG, perf.MODE_ENV, perf.FORCE_ENV, perf.DISABLE_ENV}
        env = {k:v for k,v in os.environ.items() if k not in excluded}
        env.update({CONFIG: POLICY, "ICC_DETERMINISTIC": "1"})
        cases = files = failed = 0
        for name, args, extra, config in scenarios():
            cases += 1
            native = Path(root) / name / "native"
            python = Path(root) / name / "python"
            log = Path(root) / name / "fallback.log"
            if "--write-system" in args and ("--path" not in args or args[args.index("--path")+1] != WRITE):
                raise AssertionError("The system configuration is outside this test")
            with patch.dict(os.environ, env, clear=True):
                host = perf.detect_hardware()
                initial = perf.recommend_policy(host, mode="conservative")
            seed = None
            for base in (native, python):
                base.mkdir(parents=True)
                if config:
                    path = base / POLICY
                    path.parent.mkdir()
                    payload = dict(policy_version=0 if config=="version" else 1,
                                   hardware_signature="other" if config=="changed" else host.signature,
                                   policy=asdict(initial))
                    seed = ("{" if config=="invalid" else json.dumps(payload)).encode()
                    path.write_bytes(seed)

            before = datetime.now(timezone.utc)
            proc = subprocess.run([binary, "tune-performance", *args], cwd=native,
                                  capture_output=True, env=dict(env, **extra, RUST_ANYTHING_FALLBACK_LOG=str(log)))
            after = datetime.now(timezone.utc)
            if not log.is_file() or log.read_bytes():
                raise AssertionError(f"unexpected fallback: {name}")
            expected_code = 2 if name in {"bad-path", "bad-report", "write-before-error"} else 0
            if proc.returncode != expected_code:
                raise AssertionError((name, proc.returncode, proc.stderr[:120]))
            result = native / WRITE
            data = json.loads(proc.stdout or result.read_bytes()) if proc.stdout or result.is_file() else {}
            # Available memory changes between processes. Verify every
            # stable probe independently and give Python the same snapshot.
            snapshot = host
            if data:
                observed = data["hardware"]["available_memory_bytes"]
                if host.available_memory_bytes is None:
                    assert observed is None
                else:
                    assert 0 < observed <= host.total_memory_bytes and observed % 1024 == 0
                snapshot = replace(host, available_memory_bytes=observed)
                assert data["hardware"] == asdict(snapshot), (name,data["hardware"],asdict(snapshot))
            else:
                assert proc.returncode == 2
            instant = before
            if "generated_at" in data:
                instant = datetime.fromisoformat(data["generated_at"])
                assert before <= instant <= after
                assert instant.astimezone(timezone.utc).isoformat() == data["generated_at"]

            class Clock:
                @staticmethod
                def now(tz=None):
                    return instant.astimezone(tz)

            stdout, stderr = StringIO(newline=os.linesep), StringIO(newline=os.linesep)
            with (chdir(python), patch.dict(os.environ, dict(env, **extra), clear=True),
                  patch.object(perf, "_RUNTIME_POLICY", None), patch.object(perf, "_OPENCV_CONFIGURED", False),
                  patch.object(perf, "detect_hardware", return_value=snapshot),
                  patch.object(perf, "datetime", Clock), redirect_stdout(stdout), redirect_stderr(stderr)):
                perf.configure_runtime(configure_opencv=False)
                code = original(["tune-performance", *args])

            def outputs(folder):
                active = folder / POLICY
                assert (active.read_bytes() if active.exists() else None) == seed
                return {p.relative_to(folder):p.read_bytes() for p in folder.rglob("*")
                        if p.is_file() and p.relative_to(folder) != Path(POLICY)}

            expected = (code, stdout.getvalue().encode(), stderr.getvalue().encode(), outputs(python))
            actual = (proc.returncode, proc.stdout, proc.stderr, outputs(native))
            files += len(expected[3])
            if expected != actual:
                failed += 1
                print(name, "unequal fields", [i for i in range(4) if actual[i] != expected[i]])
                if expected[1] and actual[1]:
                    a, b = json.loads(expected[1]), json.loads(actual[1])
                    print([k for k in a if a[k] != b.get(k)])
        print(f"{cases} cases, {files} output files, {failed} differences")
        if failed:
            raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path)
    run(parser.parse_args().binary)
