"""Compare session controls and populated queues in isolated Qt windows."""

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT / "src"), str(HERE.parent / "configuracion")]
import sonda

WIN = os.name == "nt"
# Keep the preview/action probe separate from the session QA build.
PROBE_DIR = (
    HERE.parent / "target/functional-visor"
    if os.environ.get("PROBRAW_QA_VISOR") == "1"
    else sonda.OUT
)
PROBE = PROBE_DIR / "release" / ("probraw-desktop.exe" if WIN else "probraw-desktop")
CLI = Path(os.environ["PROBRAW_NATIVE_CLI"]).resolve(strict=True)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def launch(
    work,
    root,
    out,
    side,
    *,
    times=None,
    resume=False,
    sidecar_time=None,
    audit=False,
    workers=1,
):
    user = work / ("control" if times else side)
    assert user.parent == work and work.resolve() == work and not user.is_symlink()
    home = user / ".probraw"
    if resume:
        assert (home / ".qa-private").is_file()
    else:
        home.mkdir(parents=True)
        if (work / "identity").is_dir():
            import shutil

            shutil.copytree(work / "identity", home / "proof")
    (home / ".qa-private").touch()
    env = {
        k: v
        for k, v in os.environ.items()
        if not k.startswith(
            ("PROBRAW_", "NEXORAW_", "QT_", "RUST_ANYTHING_", "LD_", "PYTHON", "ICC_")
        )
    }
    env.update(
        PROBRAW_SETTINGS_DIR=str(user / "settings"),
        PROBRAW_HOME=home.as_posix(),
        USERPROFILE=user.as_posix(),
        HOME=user.as_posix(),
        LOCALAPPDATA=str(home),
        XDG_CACHE_HOME=str(home),
        XDG_CONFIG_HOME=str(user / "xdg"),
        QT_QPA_PLATFORM="offscreen",
        QT_SCALE_FACTOR="1",
        PROBRAW_PERFORMANCE_CONFIG=str(user / "performance.json"),
        NO_PROXY="127.0.0.1,localhost",
        no_proxy="127.0.0.1,localhost",
        ICC_DETERMINISTIC="1",
        ICC_ENABLE_ROTATION="0",
        OPENBLAS_NUM_THREADS="1",
        PROBRAW_BATCH_WORKERS=str(workers),
    )
    env.pop("QA_PROOF_TIMES", None)
    env.pop("QA_SIDECAR_TIME", None)
    if sidecar_time:
        assert side == "python" and times
        env["QA_SIDECAR_TIME"] = sidecar_time
    if times is not None:
        assert side == "python" and len(times) == 2
        env["QA_PROOF_TIMES"] = json.dumps(times)
    if side == "python":
        env.update(
            PYTHONPATH=str(ROOT / "src"), PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1"
        )
        cmd = [sys.executable, HERE / "referencia.py", out, root]
    else:
        env.update(
            PROBRAW_NATIVE_CLI=str(CLI),
            PROBRAW_NATIVE_ONLY="1",
            RUST_ANYTHING_FALLBACK_LOG=str(user / "trace"),
        )
        if audit:
            env["PROBRAW_BATCH_AUDIT"] = "1"
        if WIN:
            env.update(
                QT_PLUGIN_PATH=str(CLI.parent),
                QT_QPA_PLATFORM_PLUGIN_PATH=str(CLI.parent / "platforms"),
            )
        else:
            env.update(
                LD_LIBRARY_PATH=str(CLI.parent / "qt/lib"),
                QT_PLUGIN_PATH=str(CLI.parent / "qt/plugins"),
                QT_QPA_PLATFORM_PLUGIN_PATH=str(CLI.parent / "qt/plugins/platforms"),
            )
        cmd = [PROBE, "--check-layout-offscreen", root, "1440x900", out]
    p = subprocess.run(
        cmd,
        check=False,
        cwd=work,
        env=env,
        capture_output=True,
        timeout=320,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    assert p.returncode == 0, (side, p.returncode, p.stderr[-950:])
    assert not (user / "trace").exists() or not (user / "trace").stat().st_size
    return json.loads((out / (side + ".json")).read_bytes())


def clean(value, work):
    if isinstance(value, str):
        return value.replace(str(work), "$ROOT").replace(work.as_posix(), "$ROOT")
    if isinstance(value, list):
        return [clean(v, work) for v in value]
    if isinstance(value, dict):
        return {k: clean(v, work) for k, v in value.items()}
    return value
