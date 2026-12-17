"""Run a private offscreen test at the requested scale with a disposable desktop."""

import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "desktop/tests"))
from verify import CLI, EXE, gui_env


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def run(folder, probe, wheel=False):
    win = sys.platform == "win32"
    binary = probe / ("probraw-desktop.exe" if win else "probraw-desktop")
    folder.mkdir(parents=True)
    full = {
        "probe": digest(binary),
        "cli": digest(CLI),
        "desktop": digest(EXE),
        "series": {},
    }
    for scale in ("1",) if wheel else ("1", "1.25", "1.5", "2"):
        path = folder / scale
        path.mkdir()
        with tempfile.TemporaryDirectory(dir=folder) as name:
            base = Path(name)
            root = base / "demo"
            root.mkdir()
            (root / (".qa-wheel" if wheel else ".qa-buttons")).touch()
            env = gui_env(base)
            env["QT_SCALE_FACTOR"] = scale
            env["QT_QPA_PLATFORM"] = "offscreen"
            if win:
                env["PATH"] = str(CLI.parent) + os.pathsep + env["PATH"]
                env["QT_PLUGIN_PATH"] = str(CLI.parent)
                env["QT_QPA_PLATFORM_PLUGIN_PATH"] = str(CLI.parent / "platforms")
            else:
                env["LD_LIBRARY_PATH"] = str(CLI.parent / "qt/lib")
                env["QT_PLUGIN_PATH"] = str(CLI.parent / "qt/plugins")
                env["QT_QPA_PLATFORM_PLUGIN_PATH"] = str(
                    CLI.parent / "qt/plugins/platforms"
                )
            p = subprocess.run(
                [
                    binary,
                    "--check-layout-offscreen",
                    root,
                    "1366x890" if win else "1366x858",
                    path,
                ],
                check=False,
                cwd=base,
                env=env,
                timeout=100,
                capture_output=True,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            if p.returncode:
                raise RuntimeError(p.returncode, p.stderr[-420:])
            data = full["series"][scale] = json.loads(
                (path / "states.json").read_bytes()
            )
            if wheel:
                print(
                    "rueda",
                    len(data),
                    "sin foco cambian",
                    sum(r["after"] != r["before"] and not r["focus"] for r in data),
                )
                continue
            for row in data:
                row["sha256"] = digest(path / row["file"])
            print(
                scale,
                [(r["width"], r["height"], r["kept"], r["back"]) for r in data],
                flush=True,
            )
    (folder / "actions.json").write_text(
        json.dumps(full, indent=2) + "\n", encoding="utf8", newline="\n"
    )


if __name__ == "__main__":
    wheel = sys.argv[-1:] == ["--wheel"]
    if wheel:
        sys.argv.pop()
    if len(sys.argv) != 3 or not __debug__:
        raise SystemExit("SALIDA SONDA [--wheel]")
    run(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), wheel)
