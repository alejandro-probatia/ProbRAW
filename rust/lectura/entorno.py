"""Check the JPEG configuration and compare two complete local staging directories."""

import argparse
import hashlib
import json
import os
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from build_local import verify_jpeg


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def inspect(folder):
    manifest = folder / "SHA256SUMS"
    files = {
        p.relative_to(folder).as_posix(): sha(p)
        for p in folder.rglob("*")
        if p.is_file() and p != manifest
    }
    rows = [
        row.split("  ", 1) for row in manifest.read_text(encoding="utf-8").splitlines()
    ]
    assert len(rows) == len(files) and files == {name: digest for digest, name in rows}
    return files


def describe(a, b):
    # Attribute differing offsets, without rewriting either input.
    if len(a) != len(b) or a[:2] != b"MZ" or b[:2] != b"MZ":
        return {"sizes": [len(a), len(b)]}
    pe = struct.unpack_from("<I", a, 60)[0]
    assert a[pe : pe + 4] == b[pe : pe + 4] == b"PE\x00\x00"
    assert a[pe + 24 : pe + 26] == b[pe + 24 : pe + 26] == b"\x0b\x02"
    record = {}
    rest = 0
    for i, (l, r) in enumerate(zip(a, b, strict=True)):
        if l == r:
            continue
        if pe + 8 <= i < pe + 12:
            key = "TimeDateStamp"
        elif pe + 88 <= i < pe + 92:
            key = "CheckSum"
        else:
            rest += 1
            continue
        record.setdefault(key, []).append([i, l, r])
    record["other_bytes"] = rest
    return record


def compare(first, second, candidate, old):
    verify_jpeg(candidate)
    try:
        verify_jpeg(old)
    except SystemExit as exc:
        assert "(WITH_SIMD)" in str(exc)
    else:
        raise RuntimeError("La compilación previa sin SIMD se aceptó")
    a, b = inspect(first), inspect(second)
    report = {
        "manifest": [sha(f / "SHA256SUMS") for f in (first, second)],
        "files": [len(a), len(b)],
        "jpeg_header": sha(candidate / "jconfig.h"),
        "turbojpeg": sha(candidate / "libturbojpeg.a"),
        "rejected_header": sha(old / "jconfig.h"),
        "rejected": "WITH_SIMD",
        "different": {},
    }
    ext = ".exe" if os.name == "nt" else ""
    report["executables"] = {
        n: [a[n + ext], b[n + ext]] for n in ["probraw-local", "probraw-desktop"]
    }
    for name in sorted(a.keys() | b.keys()):
        if a.get(name) == b.get(name):
            continue
        report["different"][name] = (
            describe((first / name).read_bytes(), (second / name).read_bytes())
            if name in a and name in b
            else {"missing": True}
        )
    return report


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O")
    args = argparse.ArgumentParser(description=__doc__)
    for key in ["first", "second", "jpeg", "scalar", "out"]:
        args.add_argument(key, type=Path)
    opt = args.parse_args()
    data = compare(opt.first, opt.second, opt.jpeg, opt.scalar)
    with opt.out.open("x", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")
    print(data["files"], data["different"])
    raise SystemExit(int(bool(data["different"])))
