"""Cotejo de los dos errores de lectura MTF con distintos inventarios."""

import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory


def probe(root, commands):
    report = {}
    for version, command in commands.items():
        calls = []
        for i, source in enumerate(("falta.NEF", "carpeta ausente/óptica.nef")):
            work = root / version / str(i)
            work.mkdir(parents=True)
            request = {"path": source, "display_roi": [0, 3, 111, 12], "recipe": {}}
            (work / "test.roi").write_text(
                json.dumps(request, ensure_ascii=False), encoding="utf-8"
            )
            env = dict(
                os.environ,
                ICC_DETERMINISTIC="1",
                PROBRAW_NATIVE_ONLY="1",
                PROBRAW_HOME=str(work / "home"),
                PROBRAW_SETTINGS_DIR=str(work / "settings"),
                PYTHONUTF8="1",
                PYTHONPATH=str(Path(__file__).resolve().parents[2] / "src"),
            )
            out = subprocess.run(
                [*command, "mtf-roi-worker", "test.roi", "result.npz"],
                cwd=work,
                env=env,
                capture_output=True,
                timeout=40,
                check=False,
            )
            calls.append(
                {
                    "input": source,
                    "exit": out.returncode,
                    "stdout": out.stdout.decode("utf-8"),
                    "stderr": out.stderr.decode("utf-8"),
                    "npz": (work / "result.npz").exists(),
                }
            )
        report[version] = {
            "cli": hashlib.sha256(command[0].read_bytes()).hexdigest()
            if version != "beta"
            else None,
            "calls": calls,
        }
        print(version, [c["exit"] for c in calls], repr(calls[0]["stderr"])[:132])
    return report


def main():
    package, old, cargo, dst = (Path(p).resolve(strict=True) for p in sys.argv[1:])
    with TemporaryDirectory(dir=dst) as d:
        root = Path(d)
        commands = {
            "beta": [Path(sys.executable), "-m", "probraw"],
            "previous": [old],
            "package": [package],
            "cargo": [cargo],
        }
        if os.name == "nt":
            same = root / "repaired"
            same.mkdir()
            fixed = Path(shutil.copy2(cargo, same))
            shutil.copytree(package.parent / "native", same / "native")
            commands["same_exe_new_libraries"] = [fixed]
        report = probe(root, commands)
        (dst / "mtf.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )


if __name__ == "__main__":
    main()
