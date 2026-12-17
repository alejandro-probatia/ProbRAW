"""Compare both CLI processes with controlled files and an isolated tool search path."""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CAMERA = Path("testdata/raw/batch/AMG_20190709_TRASIEGO_0004.NEF")
HEADER = b"\x89PNG\r\n\x1a\n"
FIXTURES = {
    "empty.nef": b"",
    "damaged.nef": b"short data\xad\x9f\x14",
    "broken.DNG": b"II*\x00\x08\x00\x00\x00",
    "sample.xyz": b"abc\n",
    "cámara ñ.raw": b"broken",
    "bad.tiff": b"tif",
    "bad.png": HEADER,
    "empty.tif": b"",
    "incomplete.tif": b"II*",
    "little.tiff": b"II*\x00",
    "big.tif": b"MM\x00*",
    "version.tif": b"II99",
    "truncated.png": HEADER + b"\x00\x00\x00\rIHDRABC",
    "zero.jpg": b"",
    "texto": b"sin formato\n",
}
COMMON = [
    "folder",
    "empty.nef",
    "damaged.nef",
    "broken.DNG",
    "sample.xyz",
    "cámara ñ.raw",
    "bad.tiff",
    "bad.png",
    "carta.tiff",
    "missing.NEF",
    "camera.NEF",
]


# Additional inputs kept apart from the set used to compare both builds.
EXTENDED = {
    "marca.tif": b"PE*\0",
    "comillas.tiff": b"'\n\x7f\xff",
    "ii.tif": b"II+\0\x08\0\0\0",
    "mm.tiff": b"MM\0+\0\x08\0\x01",
    "bigsize.tif": b"II+\0\x04\0\0\0" + b"\0" * 8,
    "bigshort.tif": b"MM\0+",
}


def additional():
    for name in (*EXTENDED, "foto.dat"):
        yield [
            "develop",
            name,
            "--recipe",
            "r.yml",
            "--out",
            "out.tiff",
            "--audit-linear",
            "lineal.tiff",
        ]
    yield ["raw-info", "--", "-carta.tiff"]
    yield ["metadata", "--no-c2pa", "--out", "informe.json", "--", "-carta.tiff"]


def cases(exif):
    tests = []
    for name in COMMON:
        tests.append(["raw-info", name])
        tests.append(["metadata", name, "--no-c2pa", "--out", "informe.json"])
    if exif:
        for name in (
            "folder",
            *FIXTURES,
            "missing.NEF",
            "sin_nombre",
            "firma.dat",
            "otro.sufijo",
        ):
            tests.append(
                [
                    "develop",
                    name,
                    "--recipe",
                    "r.yml",
                    "--out",
                    "out.tiff",
                    "--audit-linear",
                    "lineal.tiff",
                ]
            )
        tests += [
            ["metadata", "carta.tiff", "--no-c2pa", "--out", "folder"],
            ["metadata", "vacio.json", "--no-c2pa"],
            ["metadata", "texto.json", "--no-c2pa"],
            ["metadata", "array.json", "--no-c2pa"],
            ["metadata", "objeto.json", "--no-c2pa"],
            ["metadata", "nulo.json", "--no-c2pa"],
        ]
    else:
        for name in ("folder", "empty.nef", "broken.DNG", "cámara ñ.raw"):
            tests.append(["develop", name, "--recipe", "r.yml", "--out", "out.tiff"])
    return tests


def sha(b):
    return hashlib.sha256(b).hexdigest()


def fingerprint(file):
    with file.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def put(file, data):
    with file.open("x", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")


def fixture(work):
    (work / "folder").mkdir()
    for path, b in FIXTURES.items():
        (work / path).write_bytes(b)
    for name, value in (
        ("array", []),
        ("nulo", None),
        ("texto", "foto"),
        ("objeto", {"schema": []}),
    ):
        (work / (name + ".json")).write_text(json.dumps(value), encoding="utf-8")
    (work / "vacio.json").touch()
    for src, dst in (
        (ROOT / CAMERA, "camera.NEF"),
        (ROOT / "rust/fixtures/images/ramp.tiff", "carta.tiff"),
        (ROOT / "testdata/recipes/scientific_recipe.yml", "r.yml"),
    ):
        shutil.copyfile(src, work / dst)
    from PIL import Image

    image = Image.open(work / "carta.tiff").convert("RGB")
    image.save(work / "sin_nombre", format="PNG")
    shutil.copyfile(work / "sin_nombre", work / "firma.dat")
    image.save(work / "otro.sufijo", format="JPEG")


def execute(binary, work, env, args, destination):
    destination.mkdir()
    cmd = [binary] if binary else [sys.executable, "-m", "probraw"]
    e = env.copy()
    if not binary:
        e.update(
            PYTHONPATH=str(ROOT / "src"),
            PYTHONDONTWRITEBYTECODE="1",
            PYTHONUTF8="1",
            PYTHONIOENCODING="utf-8",
        )
    else:
        e.update(RUST_ANYTHING_FALLBACK_LOG=str(destination / "delegations"))
    before = set(work.iterdir())
    proc = subprocess.run(
        [*cmd, *args], cwd=work, env=e, capture_output=True, timeout=100, check=False
    )
    if binary:
        assert (destination / "delegations").read_bytes() == b""
    result = {
        "exit": proc.returncode,
        "stdout": sha(proc.stdout),
        "stderr": sha(proc.stderr),
        "files": {},
    }
    (destination / "stdout").write_bytes(proc.stdout)
    (destination / "stderr").write_bytes(proc.stderr)
    for file in sorted(set(work.iterdir()) - before):
        assert (
            file.is_file()
            and not file.is_symlink()
            and file.name in {"out.tiff", "lineal.tiff", "informe.json"}
        )
        result["files"][file.name] = fingerprint(file)
        file.rename(destination / file.name)
    return result


def run(binary, out, exif, extended=False):
    out.mkdir(parents=True)
    records = {
        "cli": fingerprint(binary),
        "exif": fingerprint(exif) if exif else None,
        "cases": [],
    }
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        base = Path(tmp).resolve()
        work = base / "case"
        work.mkdir()
        (base / "bin").mkdir()
        fixture(work)
        if extended:
            for name, payload in EXTENDED.items():
                (work / name).write_bytes(payload)
            for name in ("foto.dat", "-carta.tiff"):
                shutil.copyfile(work / "carta.tiff", work / name)

        def snapshot():
            return {
                p.name: fingerprint(p) if p.is_file() else "dir"
                for p in sorted(work.iterdir())
            }

        records["inputs"] = snapshot()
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
            PROBRAW_HOME=str(base / "home"),
            PROBRAW_SETTINGS_DIR=str(base / "settings"),
            PROBRAW_ARGYLL_CACHE_DIR=str(base / "cache"),
        )
        if exif:
            env["PROBRAW_TOOL_DIR"] = str(exif.parent)
        assert not any(shutil.which(x, path=env["PATH"]) for x in ("python", "python3"))
        # FileAccessDate is part of the EXIF report. On Linux, seed relatime
        # ahead of ctime once. On Windows restore the input times on the copy
        # before each process. Keep identical paths, bytes and timestamps.
        stamp = int(time.time()) + 3600
        for i, args in enumerate(additional() if extended else cases(exif)):
            dest = out / f"{i:02d}"
            dest.mkdir()
            item = {"args": args}
            file = work / (args[-1] if "--" in args else args[1])
            for side, exe in (("python", None), ("rust", binary)):
                if file.exists() and (side == "python" or os.name == "nt"):
                    os.utime(file, (stamp, 1700000000))
                item[side] = execute(exe, work, env, args, dest / side)
            a, b = item["python"], item["rust"]
            item["differences"] = [k for k in a if a[k] != b[k]]
            records["cases"].append(item)
            print(
                f"{i:02d}",
                *args[:2],
                a["exit"],
                b["exit"],
                item["differences"],
                flush=True,
            )
            assert not list((work / "folder").iterdir())
            if file.is_file():
                assert fingerprint(file) == records["inputs"][file.name]
        assert snapshot() == records["inputs"]
        records["originals"] = True
    put(out / "result.json", records)
    diffs = sum(bool(k["differences"]) for k in records["cases"])
    print("Differences", diffs, "of", len(records["cases"]))
    return int(bool(diffs))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O")
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("binary", type=Path)
    cli.add_argument("out", type=Path)
    cli.add_argument("--exiftool", type=Path)
    cli.add_argument(
        "--adicional", action="store_true", help="Cabeceras BigTIFF y nombres literales"
    )
    opts = cli.parse_args()
    raise SystemExit(
        run(
            opts.binary.resolve(strict=True),
            opts.out.resolve(),
            opts.exiftool.resolve(strict=True) if opts.exiftool else None,
            opts.adicional,
        )
    )
