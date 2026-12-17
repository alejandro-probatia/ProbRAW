"""Run the original regression suites against the public command names."""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

from aislar import EXT, ROOT, WIN, sha
from ensamblar import require, verify


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("app", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    pkg = args.app.resolve(strict=True)
    files = verify(pkg)
    cli = pkg / ("probraw" + EXT)
    gui = pkg / ("probraw-ui" + EXT)
    record = {"cli": sha(cli), "desktop": sha(gui), "tests": {}}
    env = dict(
        os.environ,
        PROBRAW_NATIVE_CLI=str(cli),
        PROBRAW_NATIVE_GUI=str(gui),
        PROBRAW_NATIVE_ONLY="1",
        QT_QPA_PLATFORM="offscreen",
        ICC_DETERMINISTIC="1",
    )
    for name in [
        "LD_LIBRARY_PATH",
        "QT_PLUGIN_PATH",
        "PROBRAW_NATIVE_QT_LIB_DIR",
        "QT_QPA_PLATFORM_PLUGIN_PATH",
    ]:
        env.pop(name, None)
    if WIN:
        env.update(
            QT_PLUGIN_PATH=str(pkg), QT_QPA_PLATFORM_PLUGIN_PATH=str(pkg / "platforms")
        )
    for cmd in [
        ["rust/revelado/independent.py", str(cli)],
        ["rust/desktop/tests/verify.py", "--balance", "--nef"],
        ["rust/desktop/tests/inspector.py"],
        ["rust/desktop/tests/sessions.py"],
    ]:
        proc = subprocess.run(
            [sys.executable, *cmd],
            cwd=ROOT,
            env=env,
            capture_output=True,
            check=False,
            timeout=900,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        stdout = proc.stdout.decode("utf8", "replace")
        print(proc.returncode, cmd[0], stdout[-1050:], flush=True)
        record["tests"][cmd[0]] = {
            "exit": proc.returncode,
            "stdout": stdout.splitlines(),
        }
        if proc.returncode:
            print(proc.stderr.decode("utf8", "replace")[-510:], flush=True)
            raise SystemExit(1)
    require(files == verify(pkg), "Se ha modificado la aplicación")
    with args.output.open("x", encoding="utf-8", newline="\n") as f:
        json.dump(record, f, indent=2)
        f.write("\n")


if __name__ == "__main__":
    main()
