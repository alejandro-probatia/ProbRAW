"""Repeat NEF white balance through the actual packaged editor and the reference."""

import argparse
import json
from pathlib import Path
import tempfile
import sys
import os
from unittest.mock import patch

import numpy as np
from compare import HERE, identity, settings, NEF, sha

sys.path.insert(0, str(HERE.parent / "functional/closure"))
from check_package import test


def run(out, count):
    out.mkdir(exist_ok=False, parents=True)
    cli, gui, data = identity()
    assert test.CLI == cli and test.EXE == gui
    data["input_sha256"] = sha(NEF)
    data["runs"] = []
    for i in range(count):
        with tempfile.TemporaryDirectory(dir=out) as tmp:
            root = Path(tmp)
            env = settings(root)
            with patch.dict(os.environ, env, clear=True):
                errors = test.verify("nef-wb", NEF, root, balance=True)
            result = {"errors": errors, "files": {}}
            for k, py, rs in (
                ("original", "original.rgb", None),
                ("render", "ajustada.rgb", None),
                ("settings", "esperada.json", "ajustes.json"),
                ("output", "esperada.tiff", "resultado.tiff"),
            ):
                hashes = {"python" if rs else "rust": sha(root / py)}
                if rs:
                    hashes["rust"] = sha(root / rs)
                result["files"][k] = hashes
            a, b = (
                np.memmap(root / f, dtype=np.uint8, mode="r")
                for f in ("esperada.tiff", "resultado.tiff")
            )
            result["lengths"] = [int(a.size), int(b.size)]
            length = min(a.size, b.size)
            changed = np.flatnonzero(a[:length] != b[:length])
            result["different_bytes"] = int(len(changed) + abs(a.size - b.size))
            result["first_offsets"] = changed[:10].tolist()
            del a, b
            if errors:
                for f in ("esperada.tiff", "resultado.tiff"):
                    (root / f).rename(out / (str(i) + "-" + f))
            print(i, result["different_bytes"], result["first_offsets"], flush=True)
            assert sha(NEF) == data["input_sha256"]
            data["runs"].append(result)
            (out / "balance.json").write_text(
                json.dumps(data, indent=2) + "\n", encoding="utf8", newline="\n"
            )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O")
    args = argparse.ArgumentParser()
    args.add_argument("out", type=Path)
    args.add_argument("--count", type=int, default=3)
    opts = args.parse_args()
    run(opts.out.resolve(), opts.count)
