"""Isolate the effect of the ProPhoto profile on the same full-resolution export."""

import argparse
import json
import os
import shutil
import tempfile
from pathlib import Path
from unittest.mock import patch

import medir
from medir import launch


def cross(dest, profile):
    assert profile.name == "ProPhoto.icm"
    source = "linux" if os.name == "nt" else "windows"
    manifest = medir.HERE / "results" / source / "payload.sha256"
    expected = {
        name: digest for digest, name in (
            line.split("  ", 1) for line in manifest.read_text(encoding="utf8").splitlines()
        )
    }["tools/argyll/ref/ProPhoto.icm"]
    assert launch.sha(profile) == expected
    execute = launch.subprocess.run
    with tempfile.TemporaryDirectory(dir=dest.parent) as folder:
        copy = Path(folder) / profile.name
        shutil.copyfile(profile, copy)
        assert launch.sha(copy) == expected

        def controlled(args, **kwargs):
            if str(args[0]) == str(launch.PROBE):
                kwargs["env"]["PROBRAW_STANDARD_ICC_DIR"] = str(copy.parent)
            return execute(args, **kwargs)

        with patch.object(launch.subprocess, "run", controlled):
            medir.run(dest, "rust", "sin_sello")
        assert launch.sha(copy) == expected
    states = json.loads((dest / "rust-sin_sello.json").read_bytes())["states"]
    for label in ("reducida", "completa"):
        assert states[label]["tags"]["34675"] == expected


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Sin -O")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dest", type=Path)
    parser.add_argument("profile", type=Path)
    args = parser.parse_args()
    cross(args.dest.resolve(), args.profile.resolve(strict=True))
