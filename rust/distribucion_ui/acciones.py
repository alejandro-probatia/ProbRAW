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


def run(folder, probe):
    win = sys.platform == "win32"
    binary = probe / ("probraw-desktop.exe" if win else "probraw-desktop")
    folder.mkdir(parents=True)
    full = {
        "probe": digest(binary),
        "cli": digest(CLI),
        "desktop": digest(EXE),
        "series": {},
    }
    for scale in ("1", "1.25", "1.5", "2"):
        path = folder / scale
        path.mkdir()
        with tempfile.TemporaryDirectory(dir=folder) as name:
            base = Path(name)
            root = base / ("i" * 24) / "demo"
            (root / "Árbol ñ" / ("W" * 49 + "0123")).mkdir(parents=True)
            (root / ".prueba").touch()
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
            print(
                scale, "keyboard", data["keyboard"], "form", data["normal"], flush=True
            )
            print(
                {
                    k: sum(int(bool(x[k])) for x in data["states"])
                    for k in (
                        "shortcut",
                        "action",
                        "popup",
                        "cancel",
                        "excess",
                        "ellipsis",
                        "suffix",
                        "full",
                        "vertical",
                        "text",
                        "accessible",
                    )
                },
                flush=True,
            )
    (folder / "actions.json").write_text(
        json.dumps(full, indent=2) + "\n", encoding="utf8", newline="\n"
    )


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit("SALIDA SONDA")
    run(*(Path(p).resolve() for p in sys.argv[1:]))
