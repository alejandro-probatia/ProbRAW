"""Inspect both public commands in an isolated copy without a system install."""

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WIN = os.name == "nt"
EXT = ".exe" if WIN else ""


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def settings(home):
    env = {
        k: v
        for k, v in os.environ.items()
        if not k.startswith(
            (
                "PROBRAW_",
                "PYTHON",
                "RUST_ANYTHING_",
                "ICC_",
                "QT_",
                "VIRTUAL_ENV",
                "LD_",
            )
        )
    }
    env.update(
        HOME=str(home),
        USERPROFILE=str(home),
        XDG_CACHE_HOME=str(home / "cache"),
        XDG_CONFIG_HOME=str(home / "config"),
        PROBRAW_HOME=str(home / "app"),
        PROBRAW_SETTINGS_DIR=str(home / "settings"),
        PROBRAW_PERFORMANCE_CONFIG=str(home / "hardware.json"),
        QT_QPA_PLATFORM="offscreen",
        ICC_DETERMINISTIC="1",
        ICC_ENABLE_ROTATION="0",
        OPENBLAS_NUM_THREADS="1",
    )
    return env


def execute(command, env, folder):
    return subprocess.run(
        command,
        env=env,
        cwd=folder,
        timeout=240,
        capture_output=True,
        check=False,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )


def inspect(pkg, folder):
    records = {}
    with tempfile.TemporaryDirectory(prefix="Prob RAW ñ ", dir=folder) as temp:
        home = Path(temp)
        base = home / "Aplicación"
        shutil.copytree(pkg, base)
        cli = base / ("probraw" + EXT)
        gui = base / ("probraw-ui" + EXT)
        if not cli.exists():
            (base / ("probraw-local" + EXT)).rename(cli)
            (base / ("probraw-desktop" + EXT)).rename(gui)
        records.update(cli=sha(cli), desktop=sha(gui))
        sample = ROOT / "testdata/charts/synthetic_colorchecker.tiff"
        env = settings(home)
        env["PATH"] = str(home)
        if WIN:
            env["PATH"] += os.pathsep + str(Path(env["SYSTEMROOT"]) / "System32")
        if shutil.which("python", path=env["PATH"]):
            raise RuntimeError("Python available")
        out = home / "editor"
        out.mkdir()
        p = execute(
            [
                gui,
                "--check-offscreen",
                sample,
                ROOT / "testdata/recipes/scientific_recipe.yml",
                out,
            ],
            env,
            home,
        )
        print("GUI", p.returncode, p.stderr[-105:], flush=True)
        records["editor"] = {
            "code": p.returncode,
            "files": sorted(f.name for f in out.iterdir() if f.is_file()),
        }
        for label in ["present", "missing", "damaged"]:
            if label == "missing":
                (base / "c2pa").rename(home / "original")
            if label == "damaged":
                (base / "c2pa").mkdir()
                filename = next(
                    f.name
                    for f in (home / "original").iterdir()
                    if f.suffix in (".so", ".dll", ".dylib")
                )
                (base / "c2pa" / filename).write_bytes(b"not an SDK")
            p = execute(
                [cli, "check-c2pa", "--out", home / (label + ".json")], env, home
            )
            data = json.loads(p.stdout) if p.stdout else {}
            paths = [Path(v) for v in data.get("native_libraries", [])]
            matched = len(paths) == 1 and all(
                f.is_file() and f.parent == base / "c2pa" for f in paths
            )
            records[label] = {
                "code": p.returncode,
                "status": data.get("status"),
                "available": data.get("available"),
                "local": matched,
                "libraries": len(paths),
                "python": ".py" in str(data.get("module_path")),
                "report": (home / (label + ".json")).is_file(),
            }
            print(label, records[label], flush=True)
    return records


def main():
    target = Path(sys.argv[2]).resolve()
    target.mkdir(parents=True)
    records = inspect(Path(sys.argv[1]).resolve(strict=True), target)
    (target / "record.json").write_text(
        json.dumps(records, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    return int(
        records["editor"]["code"] != 0
        or not records["present"]["local"]
        or records["present"]["python"]
        or records["present"]["code"] != 0
        or any(
            records[k]["code"] != 2 or records[k]["available"]
            for k in ["missing", "damaged"]
        )
    )


if __name__ == "__main__":
    raise SystemExit(main())
