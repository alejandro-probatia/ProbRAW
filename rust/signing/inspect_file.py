"""Read the same signed file twice per CLI. Preserve every byte difference."""

import json
import os
from pathlib import Path
import shutil
import sys
import time
from contextlib import chdir
from unittest.mock import patch

from compare import HERE, identity, sha, digest, settings

sys.path.insert(0, str(HERE.parent / "fixtures"))
from metadata_verify import reference, native


def inspect(case):
    image = Path("signed.tiff")
    proof = ".probraw.proof.json"
    upstream = case / "results/single.tiff"
    shutil.copyfile(upstream, image)
    shutil.copyfile(str(upstream) + proof, str(image) + proof)
    inputs = {p: sha(p) for p in (image, Path(str(image) + proof))}
    if os.name != "nt":
        os.utime(image, (time.time() + 86400, 1685050234.125))
    reads = []
    results = []
    for i, call in enumerate((reference, native, reference, native)):
        if os.name == "nt":
            os.utime(image, (1694030400.25, 1685050234.125))
        dest = Path("report.json")
        dest.unlink(missing_ok=True)
        code, stdout, stderr = call([str(image), "--out", str(dest)])
        data = dest.read_bytes()
        assert code == 0 and not stderr
        payload = json.loads(stdout)
        assert payload == json.loads(data)
        assert payload["c2pa"]["status"] == payload["probraw_proof"]["status"] == "ok"
        # Equality here is an additional content test. The complete bytes,
        # including the SDK's map ordering, are compared separately below.
        if results:
            assert payload == results[0], (
                i,
                [k for k in payload if payload[k] != results[0][k]],
            )
        results.append(payload)
        reads.append(
            dict(
                exit=code,
                stdout=digest(stdout),
                stderr=digest(stderr),
                file=digest(data),
            )
        )
    assert not Path("fallback.log").read_bytes()
    assert all(sha(p) == h for p, h in inputs.items())
    return dict(
        asset=sha(image),
        python=reads[::2],
        rust=reads[1::2],
        direct=[reads[i] == reads[i + 1] for i in (0, 2)],
        python_repeat=reads[0] == reads[2],
        rust_repeat=reads[1] == reads[3],
        fields_equal=True,
        originals_unchanged=True,
        delegations=0,
    )


def main(gui, out):
    _, _, info = identity()
    info["reads"] = {}
    for name in ("local", "external"):
        root = out / name
        root.mkdir(parents=True)
        with chdir(root), patch.dict(os.environ, settings(root), clear=True):
            info["reads"][name] = inspect(gui / name)
        data = info["reads"][name]
        print(name, data["direct"], data["python_repeat"], data["rust_repeat"])
    (out / "inspect.json").write_text(
        json.dumps(info, indent=2) + "\n", encoding="utf8", newline="\n"
    )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O")
    main(*(Path(p).resolve() for p in sys.argv[1:]))
