"""Compare diagnostic reports in the two environments, preserving path differences."""

import argparse
import json
import sys
import tempfile
from pathlib import Path

from aislar import EXT, ROOT, execute, settings, sha
from ensamblar import require


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("app", type=Path)
    parser.add_argument("dest", type=Path)
    args = parser.parse_args()
    cli = args.app.resolve(strict=True) / ("probraw" + EXT)
    results = {"cli": sha(cli)}
    with tempfile.TemporaryDirectory() as temp:
        home = Path(temp)
        env = settings(home)
        env.update(
            PYTHONPATH=str(ROOT / "src"),
            PYTHONDONTWRITEBYTECODE="1",
            PYTHONUTF8="1",
            COLUMNS="80",
        )
        for command in ("check-amaze", "check-c2pa"):
            report = results[command] = {}
            raw = []
            for side, binary in (
                ("python", [sys.executable, "-m", "probraw.cli"]),
                ("rust", [cli]),
            ):
                path = home / "diagnostic.json"
                proc = execute([*binary, command, "--out", path], env, home)
                doc = json.loads(proc.stdout)
                require(
                    doc == json.loads(path.read_bytes()),
                    "El archivo no coincide con stdout",
                )
                report[side] = {
                    "exit": proc.returncode,
                    "status": doc.get("status"),
                    "report": sha(path),
                }
                if "module_path" in doc:
                    report[side].update(
                        module=Path(doc["module_path"]).name,
                        libraries=[Path(lib).name for lib in doc["native_libraries"]],
                    )
                raw.append((proc.stdout, proc.stderr, path.read_bytes(), doc))
                path.unlink()
            a, b = raw
            report["equal"] = {
                k: a[i] == b[i] for i, k in enumerate(("stdout", "stderr", "file"))
            }
            report["different"] = [
                key
                for key in sorted(set(a[3]) | set(b[3]))
                if key not in a[3] or key not in b[3] or a[3][key] != b[3][key]
            ]
            print(command, report["equal"], report["different"], flush=True)
    with args.dest.open("x", encoding="utf-8", newline="\n") as f:
        json.dump(results, f, indent=2)
        f.write("\n")
    return int(
        any(
            not all(r["equal"].values()) or r["python"]["exit"] != r["rust"]["exit"]
            for r in results.values()
            if isinstance(r, dict)
        )
    )


if __name__ == "__main__":
    raise SystemExit(main())
