"""Run ProbRAW's existing comparisons against a specific desktop/CLI build.

No installation. Keep the raw logs in a private output directory. Publish
only the machine-readable summary, never the temporary fixtures or keys.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[2]
RUST = ROOT / "rust"
NEF = ROOT / "testdata/raw/batch/AMG_20190709_TRASIEGO_0004.NEF"
TESTS = {
    "cli": ("fixtures/check_native.py", "@cli"),
    "args": ("fixtures/check_usage.py",),
    "raster": ("fixtures/check_formats.py",),
    "batch": ("fixtures/check_batch.py",),
    "builder": ("fixtures/builder_verify.py",),
    "icc": ("fixtures/profile_check.py",),
    "proof": ("fixtures/proof_verify.py", "@cli", "--cli"),
    "c2pa": ("fixtures/c2pa_verify.py", "@cli"),
    "metadata": ("fixtures/metadata_verify.py",),
    "sessions": ("desktop/tests/sessions.py",),
    "inspector": ("desktop/tests/inspector.py",),
    "nef": ("fixtures/check_nef.py",),
    "desktop": ("desktop/tests/verify.py", "--nef", "--balance"),
    "switches": ("fixtures/check_release.py", "@cli"),
}


def sha(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def identity():
    cli, gui = (Path(os.environ["PROBRAW_NATIVE_" + key]).resolve(strict=True)
                for key in ("CLI", "GUI"))
    return cli, gui, {"platform": platform.system(), "python": platform.python_version(),
                      "cli_sha256": sha(cli), "desktop_sha256": sha(gui)}


def settings(folder):
    env = {k: v for k, v in os.environ.items() if not k.startswith(
        ("PROBRAW_", "NEXORAW_", "ICC_", "RUST_ANYTHING_"))}
    cli, gui, _ = identity()
    env.update(PYTHONPATH=str(ROOT / "src"), PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1",
               ICC_DETERMINISTIC="1", QT_QPA_PLATFORM="offscreen", PROBRAW_HOME=str(folder / "home"),
               PROBRAW_SETTINGS_DIR=str(folder / "settings"), PROBRAW_NATIVE_CLI=str(cli),
               PROBRAW_NATIVE_GUI=str(gui), PROBRAW_PERFORMANCE_CONFIG=str(folder / "threads.json"),
               XDG_CONFIG_HOME=str(folder / "config"), XDG_CACHE_HOME=str(folder / "cache"))
    return env


def records(key, log):
    if key == "c2pa":
        return {"comparisons": len(re.findall(r"^ok ", log, re.M)), "sdk_missing": "SDK unavailable" in log}
    if key == "metadata":
        return {"delegated": log.count("delegated before writes"), "lines": len(log.splitlines())}
    if key == "desktop":
        return {"groups": log.count("all 4 files matched byte for byte")}
    if key == "batch":
        return {"cases": log.count(" exact ")}
    if key == "sessions":
        return {"cases": log.count("exact saved session")}
    if key == "builder":
        return {"cases": log.count("ICC bytes")}
    return {}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("private", type=Path)
    parser.add_argument("--only", nargs="+", choices=TESTS)
    args = parser.parse_args()
    out = args.private.resolve()
    out.mkdir(parents=True, exist_ok=True)
    cli, gui, result = identity()
    report = out / "battery.json"
    if args.only and report.is_file():
        old = json.loads(report.read_bytes())
        if any(old[k] != v for k, v in result.items()):
            raise SystemExit("Changed binary or interpreter, use another output directory")
        result = old
    result.setdefault("tests", {})
    for key in args.only or TESTS:
        path, *extra = TESTS[key]
        tool = RUST / path
        cmd = [sys.executable, str(tool), *(str(cli) if a == "@cli" else a for a in extra)]
        if key == "icc":
            # The original script binds its default executable at import time.
            cmd = [sys.executable, "-c",
                   "import sys,pathlib;sys.path.insert(0,sys.argv[1]);import profile_check as test;"
                   "test.BIN=pathlib.Path(sys.argv[2]);test.verify()", str(tool.parent), str(cli)]
        start = time.monotonic()
        with tempfile.TemporaryDirectory(prefix="probraw-audit-") as tmp:
            env = settings(Path(tmp))
            if key == "proof":
                env["PROBRAW_NATIVE_ONLY"] = "1"
            try:
                proc = subprocess.run(cmd, cwd=ROOT, env=env, timeout=900,
                                      stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                      creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                code, raw = proc.returncode, proc.stdout
            except subprocess.TimeoutExpired as exc:
                code, raw = -1, exc.stdout or b""
        (out / f"{key}.log").write_bytes(raw)
        lines = raw.decode("utf-8", "replace")
        result["tests"][key] = {
            "script": path, "script_sha256": sha(tool), "exit": code,
            "log_sha256": hashlib.sha256(raw).hexdigest(),
            "seconds": round(time.monotonic()-start, 2), **records(key, lines)
        }
        report.write_text(json.dumps(result, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
        print(key, code, records(key, lines), flush=True)
    return int(any(t["exit"] != 0 for t in result["tests"].values()))


if __name__ == "__main__":
    raise SystemExit(main())
