"""Contrast the isolated worker against the temporary camera reference, without saving any image."""
import hashlib
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

from probraw.raw.preview import extract_embedded_thumbnail

RUST = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RUST))
from functional.closure.sensor import make_dng

SHA = "6fcf5d4079368f7a2ac1c4c9b7638b524bcfe83c8209a2a91d3afed5d12e8cc7"
CLI = Path(os.environ["PROBRAW_NATIVE_CLI"]).resolve(strict=True)


def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def read(file, kind, isolated=False):
    env = dict(os.environ, PROBRAW_NATIVE_ONLY="1", PROBRAW_DESKTOP_THUMB=kind)
    if isolated:
        env["PATH"] = os.path.join(os.environ["SystemRoot"], "System32") if os.name == "nt" else "/nonexistent"
        env.pop("PROBRAW_TOOL_DIR", None)
        env.pop("PYTHONPATH", None)
    proc = subprocess.run(
        [str(CLI), "--probraw-desktop-thumbnail", str(file)],
        timeout=30,
        capture_output=True,
        env=env,
    )
    if proc.returncode:
        assert proc.returncode == 1 and not proc.stdout, proc.returncode
        return None
    width, height = struct.unpack("<II", proc.stdout[:8])
    assert len(proc.stdout) == 8 + width * height * 3
    assert 0 < min(width, height) <= max(width, height) <= (220 if kind == "strip" else 2600)
    return [width, height, hashlib.sha256(proc.stdout[8:]).hexdigest()]


def run(out):
    source = RUST.parent / "testdata/raw/batch/AMG_20190709_TRASIEGO_0004.NEF"
    assert digest(source) == SHA
    data = {"cli": digest(CLI), "source": SHA}
    with tempfile.TemporaryDirectory(dir=out.parent) as temp:
        folder = Path(temp)
        unicode_name = folder / "Sesión ñ.NEF"
        shutil.copyfile(source, unicode_name)
        dng = folder / "sensor.dng"
        make_dng(dng)
        short = folder / "incompleto.NEF"
        with source.open("rb") as src:
            short.write_bytes(src.read(256))
        files = {"accent": unicode_name, "bare": source, "dng": dng, "truncated": short}
        originals = {k: digest(v) for k, v in files.items()}
        for kind, side in (("strip", 220), ("provisional", 2600)):
            ref = extract_embedded_thumbnail(source, max_side=side, apply_orientation=kind == "strip")
            target = [ref.shape[1], ref.shape[0], hashlib.sha256(ref.tobytes()).hexdigest()]
            values = {"beta": target}
            for case, path in files.items():
                values[case] = read(path, kind)
            values["missing"] = read(folder / "missing.NEF", kind)
            values["native"] = read(unicode_name, kind, isolated=True)
            data[kind] = values
            print(kind, {k: v and (v[:2], v[-1][:9]) for k, v in values.items()}, flush=True)
        assert originals == {k: digest(v) for k, v in files.items()}
        assert originals["bare"] == originals["accent"] == SHA
        data["hashes"] = originals
    with out.open("x", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, indent=2)
        f.write("\n")
    for kind in ("provisional", "strip"):
        case = data[kind]
        assert case["beta"] == case["bare"] == case["accent"]
        assert case["native"]
        assert case["dng"] is case["truncated"] is case["missing"] is None


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Sin -O")
    run(Path(sys.argv[1]).resolve())
