"""Run the same 14 isolated comparisons concurrently in three private folders."""

import json
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from battery import ROOT, RUST, TESTS, identity


def run(out):
    out.mkdir(exist_ok=False)
    _cli, _gui, meta = identity()
    tasks = list(TESTS)
    groups = [
        ["switches", "metadata", "c2pa", "proof"],
        ["desktop", "inspector", "sessions", "nef"],
    ]
    groups.append([key for key in tasks if all(key not in group for group in groups)])

    def check_group(keys):
        folder = out / keys[0]
        proc = subprocess.run(
            [sys.executable, RUST / "functional/battery.py", folder, "--only", *keys],
            cwd=ROOT,
            check=False,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        if proc.returncode not in (0, 1):
            raise RuntimeError((keys, proc.returncode))
        data = json.loads((folder / "battery.json").read_bytes())
        for key, value in meta.items():
            if data[key] != value:
                raise RuntimeError("Binary changed during validation")
        for name in keys:
            shutil.copyfile(folder / (name + ".log"), out / (name + ".log"))
        return data["tests"]

    with ThreadPoolExecutor(max_workers=3) as service:
        results = {
            name: row
            for part in service.map(check_group, groups)
            for name, row in part.items()
        }
    meta["tests"] = {key: results[key] for key in tasks}
    (out / "battery.json").write_text(
        json.dumps(meta, indent=2) + "\n", encoding="utf8"
    )
    return int(any(r["exit"] for r in results.values()))


if __name__ == "__main__":
    raise SystemExit(run(Path(sys.argv[1]).resolve()))
