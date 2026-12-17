"""Compare real develop processes, their exact diagnostics, and every output file."""

import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from serie import ROOT, digest, native_env, variants


def commands():
    for name, data in variants():
        if name in {
            "rgb-ok",
            "progressive-ok",
            "cmyk-ok",
            "restart-ok",
            "gray-ok",
            "rgb-header-4",
            "rgb-header-6",
            "rgb-header-20",
            "rgb-header-609",
            "rgb-header-620",
            "cmyk-header-300",
            "gray-scan-3",
            "cmyk-scan-14",
            "rgb-scan-2",
            "rgb-scan-128",
            "progressive-scan-63",
            "restart-scan-99",
            "full-scan-255",
            "progressive-junk",
            "gray-empty_scan",
            "rgb-premature",
            "progressive-altered-329",
            "cmyk-altered-421",
            "rgb-altered-6785",
            "gray-altered-408",
        }:
            yield name, data


def invoke(root, label, client, body, cli):
    work = root / label / client
    work.mkdir(parents=True)
    file = work / "muestra ñ.jpg"
    file.write_bytes(body)
    (work / "r.json").write_bytes(b"{}")
    if client == "python":
        env = dict(
            os.environ,
            PYTHONPATH=str(ROOT / "src"),
            PYTHONDONTWRITEBYTECODE="1",
            PYTHONUTF8="1",
            PROBRAW_HOME=str(root / "config" / label / client),
        )
        cmd = [sys.executable, "-m", "probraw.cli"]
    else:
        env = native_env(root / ("isolated-" + label))
        cmd = [cli]
    env.update(
        QT_QPA_PLATFORM="offscreen",
        ICC_DETERMINISTIC="1",
        ICC_ENABLE_ROTATION="0",
        OPENBLAS_NUM_THREADS="1",
    )
    args = [
        "develop",
        file.name,
        "--recipe",
        "r.json",
        "--out",
        "result.tiff",
        "--audit-linear",
        "linear.tiff",
    ]
    proc = subprocess.run(
        [*cmd, *args],
        cwd=work,
        env=env,
        check=False,
        capture_output=True,
        timeout=140,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    assert file.read_bytes() == body and (work / "r.json").read_bytes() == b"{}"
    return {
        "code": proc.returncode,
        "stdout": proc.stdout.hex(),
        "stderr": proc.stderr.hex(),
        "files": {
            p.relative_to(work).as_posix(): digest(p.read_bytes())
            for p in sorted(work.rglob("*"))
            if p.is_file() and p.name not in (file.name, "r.json")
        },
    }


def run(out):
    cli = Path(os.environ["PROBRAW_NATIVE_CLI"]).resolve(strict=True)
    report = {"cli": digest(cli.read_bytes()), "tests": {}}
    with tempfile.TemporaryDirectory(prefix="ProbRAW jpg ") as tmp:
        for label, body in commands():
            a, b = [
                invoke(Path(tmp), label, side, body, cli) for side in ["python", "rust"]
            ]
            report["tests"][label] = {"input": digest(body), "python": a, "rust": b}
            print(
                label, a["code"], b["code"], [k for k in a if a[k] != b[k]], flush=True
            )
    results = report["tests"]
    report["different"] = sum(v["python"] != v["rust"] for v in results.values())
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("x", encoding="utf-8", newline="\n") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
        f.write("\n")
    print("different", report["different"], "/", len(results), flush=True)
    return int(bool(report["different"]))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O")
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("out", type=Path)
    raise SystemExit(run(args.parse_args().out.resolve()))
