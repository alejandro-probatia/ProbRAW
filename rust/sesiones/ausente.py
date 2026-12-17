"""Repeat missing-file MTF requests in independent processes with an isolated home."""

import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def run(cli, work):
    env = dict(
        os.environ,
        PROBRAW_NATIVE_ONLY="1",
        PROBRAW_HOME=str(work / "home"),
        PYTHONUTF8="1",
        PYTHONDONTWRITEBYTECODE="1",
        ICC_DETERMINISTIC="1",
        OPENBLAS_NUM_THREADS="1",
    )
    env.pop("PYTHONPATH", None)
    env["RUST_ANYTHING_FALLBACK_LOG"] = str(work / "delegation.log")
    task = ["mtf-roi-worker", "missing.roi", "result.npz"]

    def invoke(cmd, settings):
        out = subprocess.run(
            [*cmd, *task],
            env=settings,
            cwd=work,
            capture_output=True,
            timeout=20,
            check=False,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        assert not (work / "result.npz").exists()
        assert out.returncode == 2 and not out.stdout, (out.returncode, out.stdout[:80])
        return out.stderr.decode("utf8")

    results = {}
    for path in ["falta.NEF", "carpeta ausente/óptica.nef"]:
        request = {"path": path, "display_roi": [0, 3, 111, 12], "recipe": {}}
        (work / "missing.roi").write_text(json.dumps(request), encoding="utf-8")
        reference = invoke(
            [sys.executable, "-m", "probraw.cli"],
            dict(env, PYTHONPATH=str(ROOT / "src")),
        )
        outcomes = Counter(invoke([cli], env) for _ in range(100))
        results[path] = {
            "python": reference,
            "rust": dict(outcomes),
            "exit": 2,
            "stdout": "",
            "outputs": [],
        }
        print(path, dict(outcomes), flush=True)
    trace = work / "delegation.log"
    assert not trace.exists() or not trace.stat().st_size
    return {"cli": hashlib.sha256(cli.read_bytes()).hexdigest(), "results": results}


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O")
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("out", type=Path)
    target = args.parse_args().out.resolve()
    with tempfile.TemporaryDirectory(dir=target.parent, prefix="mtf-") as tmp:
        report = run(
            Path(os.environ["PROBRAW_NATIVE_CLI"]).resolve(strict=True), Path(tmp)
        )
    with target.open("x", encoding="utf-8", newline="\n") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
        f.write("\n")
    raise SystemExit(
        int(any(c["rust"] != {c["python"]: 100} for c in report["results"].values()))
    )
