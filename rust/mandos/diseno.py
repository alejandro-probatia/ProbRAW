"""Compare both release executables against the same live beta window and directory."""

import hashlib
import json
import shutil
import sys
from pathlib import Path

from PIL import Image, ImageChops

RUST = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RUST))
from altura import ventana

layout = ventana.layout


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def compare(folder, demo, env, dimensions, rects, planes):
    candidate = layout.EXE.resolve()
    assert before != candidate and digest(before) != digest(candidate)
    previous = folder / "previa"
    previous.mkdir()
    for f in folder.glob("python*.png"):
        shutil.copyfile(f, previous / f.name)
    if reverse:
        ventana.compare(folder, demo, env, dimensions, rects, planes)
    try:
        layout.EXE = before
        ventana.compare(previous, demo, env, dimensions, rects, planes)
    finally:
        layout.EXE = candidate
    if not reverse:
        ventana.compare(folder, demo, env, dimensions, rects, planes)
    reports = [
        json.loads((p / "comparison.json").read_bytes()) for p in (previous, folder)
    ]
    for k in ("requested", "python", "rgb"):
        assert reports[0][k] == reports[1][k], k
    check = {
        "reverse": reverse,
        "before": digest(before),
        "after": digest(candidate),
        "requested": dimensions,
        "actual": reports[0]["requested"],
        "beta": reports[0]["python"],
        "previous": reports[0]["native"],
        "native": reports[1]["native"],
        "old_differences": reports[0]["differences"],
        "differences": reports[1]["differences"],
        "frames": {},
    }
    for f in sorted(folder.rglob("native*.png")):
        if previous in f.parents:
            continue
        tag = f.relative_to(folder)
        g = previous / tag
        with Image.open(g) as a, Image.open(f) as b:
            assert a.size == b.size
            delta = ImageChops.difference(a.convert("RGB"), b.convert("RGB"))
            r, green, blue = delta.split()
            count = sum(
                ImageChops.lighter(r, ImageChops.lighter(green, blue)).histogram()[1:]
            )
        check["frames"][tag.as_posix()] = {
            "before": digest(g),
            "after": digest(f),
            "pixels": count,
            "bounds": delta.getbbox(),
        }
    (folder / "paired.json").write_text(
        json.dumps(check, indent=2) + "\n", encoding="utf-8"
    )
    print(
        dimensions,
        [(k, v["pixels"]) for k, v in check["frames"].items() if v["pixels"]],
        flush=True,
    )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Sin -O")
    before = Path(sys.argv.pop(1)).resolve(strict=True)
    reverse = "--reverse" in sys.argv
    if reverse:
        sys.argv.remove("--reverse")
    layout.compare = compare
    layout.main()
