"""Compare this release's solid Inno payload to a second build made from its ZIP."""

import argparse
import hashlib
import json
import lzma
import sys
import tempfile
import zipfile
from pathlib import Path


def sha(data):
    return hashlib.sha256(data).hexdigest()


def inspect(archive, installer, manifest):
    # Check this specific Inno Setup 6.7 solid LZMA2 stream. This does not
    # install the application, interpret setup metadata or test shortcuts.
    with zipfile.ZipFile(archive) as z:
        entries = z.infolist()
        assert len(entries) == len(set(z.namelist())) == 696
        assert all(
            not name.is_absolute() and ".." not in name.parts
            for name in map(Path, z.namelist())
        )
        size = sum(i.file_size for i in entries)
        assert (
            0 < size <= 300 * 1024 * 1024
            and z.read("SHA256SUMS") == manifest.read_bytes()
        )
    data = installer.read_bytes()
    assert data.startswith(b"MZ") and b"Inno Setup Setup Data (6.7.0)" in data
    marker = b"zlb\x1a"
    assert data.count(marker) == 1
    offset = data.index(marker) + len(marker)
    assert data[offset] == 22
    stream = lzma.LZMADecompressor(
        lzma.FORMAT_RAW, filters=[{"id": lzma.FILTER_LZMA2, "dict_size": 8388608}]
    )
    payload = stream.decompress(data[offset + 1 :], max_length=size + 1)
    assert (
        stream.eof
        and len(payload) == size
        and payload.count(manifest.read_bytes()) == 1
    )
    return {
        "installer": sha(data),
        "zip": sha(archive.read_bytes()),
        "manifest": sha(manifest.read_bytes()),
        "files": len(entries),
        "bytes": len(payload),
        "solid": sha(payload),
        "compressed": sha(data[offset : len(data) - len(stream.unused_data)]),
    }


def rebuild(archive, installer, manifest):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "distribucion"))
    from windows import setup

    original = inspect(archive, installer, manifest)
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp)
        app = work / "ProbRAW"
        with zipfile.ZipFile(archive) as z:
            assert z.testzip() is None
            z.extractall(app)
        setup(app, work, archive.stem)
        other = inspect(archive, work / installer.name, manifest)
    assert {**other, "installer": original["installer"]} == original
    return {"original": original, "second": other}


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O.")
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("archive", "installer", "manifest", "out"):
        p.add_argument(name, type=Path)
    args = p.parse_args()
    result = rebuild(args.archive, args.installer, args.manifest)
    with args.out.open("x", encoding="utf8", newline="\n") as f:
        json.dump(result, f, indent=2)
        f.write("\n")
