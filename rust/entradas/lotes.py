"""Measure partial output after an unreadable input in sequential and parallel batches."""

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import ImageCms

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parent.parent / "src")]
from entradas.diferencial import FIXTURES, ROOT, fingerprint, put, sha
from functional.closure.sensor import make_dng

from probraw.provenance.probraw_proof import generate_ed25519_identity


def inventory(work):
    return {
        f.relative_to(work).as_posix(): fingerprint(f) if f.is_file() else "dir"
        for f in sorted(work.rglob("*"))
    }


def differences(a, b, path=""):
    if type(a) is type(b) and isinstance(a, dict):
        for key in sorted(a.keys() | b.keys()):
            if key not in a or key not in b:
                yield path + "." + key
            else:
                yield from differences(a[key], b[key], path + "." + key)
    elif type(a) is type(b) and isinstance(a, list) and len(a) == len(b):
        for i, x in enumerate(a):
            yield from differences(x, b[i], path + f"[{i}]")
    elif type(a) is not type(b) or a != b:
        yield path


def actions():
    return [
        ("nef", ["damaged.nef"], 1),
        ("png", ["truncated.png"], 1),
        ("tiff", ["bad.tiff"], 1),
        ("primero", ["broken.DNG", "ok.dng"], 1),
        ("ultimo", ["ok.dng", "broken.DNG"], 1),
        ("paralelo", ["broken.DNG", "ok.dng"], 2),
        ("mixto", ["ok.dng", "broken.DNG", "ignored.tiff"], 2),
    ]


def compare(cli, tool, out):
    out.mkdir(parents=True)
    records = {"cli": fingerprint(cli), "exif": fingerprint(tool), "cases": {}}
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        base = Path(tmp).resolve()
        source = base / "seed"
        source.mkdir()
        (base / "bin").mkdir()
        generate_ed25519_identity(
            private_key_path=source / "test.pem", public_key_path=source / "pub.pem"
        )
        (source / "profile.icc").write_bytes(
            ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
        )
        shutil.copyfile(
            ROOT / "testdata/recipes/scientific_recipe.yml", source / "r.yml"
        )
        make_dng(base / "ok.dng")
        records["source"] = fingerprint(base / "ok.dng")
        env = {
            k: v
            for k, v in os.environ.items()
            if not k.startswith(
                ("PROBRAW_", "ICC_", "PYTHON", "RUST_ANYTHING_", "NEXORAW_")
            )
        }
        env.update(
            QT_QPA_PLATFORM="offscreen",
            PROBRAW_NATIVE_ONLY="1",
            ICC_DETERMINISTIC="1",
            PATH=str(base / "bin"),
            PROBRAW_TOOL_DIR=str(tool.parent),
            C2PA_TIMESTAMP_URL="http://127.0.0.1:1/stamp",
        )
        for label, names, workers in actions():
            args = [
                "batch-develop",
                "src",
                "--recipe",
                "r.yml",
                "--out",
                "out",
                "--no-c2pa",
                "--profile",
                "profile.icc",
                "--proof-key",
                "test.pem",
                "--proof-public-key",
                "pub.pem",
                "--workers",
                str(workers),
                "--tiff-compression",
                "none",
                "--cache-dir",
                "../cache",
            ]
            entry = {"names": names, "args": args}
            records["cases"][label] = entry
            jobs = {}
            for side, binary in (("python", None), ("rust", cli)):
                root = base / label / side
                work = root / "work"
                jobs[side] = work
                shutil.copytree(source, work)
                (work / "src").mkdir()
                for i, name in enumerate(names):
                    target = work / "src" / f"{i + 1:02}{Path(name).suffix}"
                    if name == "ok.dng":
                        shutil.copyfile(base / name, target)
                    elif name == "ignored.tiff":
                        shutil.copyfile(ROOT / "rust/fixtures/images/ramp.tiff", target)
                    else:
                        target.write_bytes(FIXTURES[name])
                    os.utime(target, ns=(1700000000000000000,) * 2)
                (work / "out").mkdir()
                (work / "out/antiguo.tiff").write_bytes(b"existing render")
                before = inventory(work)
                e = dict(
                    env,
                    PROBRAW_HOME=str(root / "home"),
                    PROBRAW_SETTINGS_DIR=str(root / "settings"),
                    PROBRAW_ARGYLL_CACHE_DIR=str(root / "argyll"),
                )
                if not binary:
                    e.update(
                        PYTHONPATH=str(ROOT / "src"),
                        PYTHONDONTWRITEBYTECODE="1",
                        PYTHONUTF8="1",
                        PYTHONIOENCODING="utf-8",
                    )
                else:
                    e.update(RUST_ANYTHING_FALLBACK_LOG=str(root / "delegations"))
                cmd = [binary] if binary else [sys.executable, "-m", "probraw"]
                proc = subprocess.run(
                    [*cmd, *args],
                    cwd=work,
                    env=e,
                    capture_output=True,
                    timeout=140,
                    check=False,
                )
                if binary:
                    assert (root / "delegations").read_bytes() == b""
                after = inventory(work)
                assert all(after.get(file) == digest for file, digest in before.items())
                files = {name: h for name, h in after.items() if name not in before}
                assert not any(
                    name.endswith((".pem", ".key", "batch_manifest.json"))
                    for name in files
                )
                entry[side] = {
                    "exit": proc.returncode,
                    "stdout": sha(proc.stdout),
                    "stderr": sha(proc.stderr),
                    "last_line": sha(proc.stderr.rstrip(b"\r\n").rsplit(b"\n", 1)[-1]),
                    "warnings": proc.stderr.count(b"ColourUsageWarning"),
                    "files": files,
                    "originals": True,
                }
                (out / f"{label}-{side}.stderr").write_bytes(proc.stderr)
            p, r = entry["python"], entry["rust"]
            entry["same_error"] = p["last_line"] == r["last_line"]
            entry["different"] = [
                k for k in ("exit", "stdout", "stderr") if p[k] != r[k]
            ]
            entry["documents"] = {}
            for name in sorted(p["files"].keys() | r["files"].keys()):
                if p["files"].get(name) == r["files"].get(name):
                    continue
                if name.endswith(".json") and name in p["files"] and name in r["files"]:
                    entry["documents"][name] = list(
                        differences(
                            *(
                                json.loads((jobs[k] / name).read_bytes())
                                for k in ("python", "rust")
                            )
                        )
                    )
                else:
                    entry["different"].append(name)
            print(
                label,
                p["exit"],
                r["exit"],
                entry["different"],
                entry["documents"],
                flush=True,
            )
        put(out / "result.json", records)
    return int(any(t["different"] or t["documents"] for t in records["cases"].values()))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O")
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("binary", type=Path)
    args.add_argument("out", type=Path)
    args.add_argument("--exiftool", type=Path, required=True)
    opts = args.parse_args()
    raise SystemExit(
        compare(
            opts.binary.resolve(strict=True),
            opts.exiftool.resolve(strict=True),
            opts.out.resolve(),
        )
    )
