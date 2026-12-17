"""Inspect the actual signed exports made by the offscreen Qt navigation probe."""

import json
import shutil
import sys
from pathlib import Path
from unittest.mock import patch

from conversion import RUST, run, sha

sys.path.insert(0, str(RUST))
sys.path.insert(0, str(RUST / "reducida"))
import medir


def observe(dest):
    check = medir.check_export

    def inspect(item, row, original, signed):
        check(item, row, original, signed)
        proof = json.loads(Path(str(item) + ".probraw.proof.json").read_bytes())
        settings = proof["process"]["render_settings"]
        ctx = settings["context"]
        sidecar = json.loads(Path(str(original) + ".probraw.json").read_bytes())
        outputs = sidecar["outputs"]
        entry = next(v for v in outputs if Path(v["tiff_path"]).name == item.name)
        assert entry.get("libraw_execution") == ctx.get("libraw_execution")
        # Read a bare copy, without the proof or the test report beside it.
        # This verifies what travels inside the TIFF when copied on its own.
        bare = item.parent / "detached" / item.name
        bare.parent.mkdir(exist_ok=True)
        shutil.copyfile(item, bare)
        assert sha(bare) == row["tiff"]
        metadata = run(medir.launch.CLI, ["metadata", bare], bare.parent)
        store = metadata["c2pa"]["manifest_store"]
        manifest = store["manifests"][store["active_manifest"]]
        [link] = [
            a["data"]
            for a in manifest["assertions"]
            if a["label"]
            in ("org.probatia.probraw.raw-link", "org.probatia.probraw.raw-link.v1")
        ]
        link = json.loads(link) if isinstance(link, str) else link
        assert link["raw_identity"]["sha256"] == medir.SOURCE
        assert link["render_settings"] == settings
        assert link["probraw"]["render_settings_sha256"] == settings["settings_sha256"]
        assert sha(bare) == row["tiff"]
        row["embedded_settings"] = link["probraw"]["render_settings_sha256"]
        row["proof_settings"] = settings["settings_sha256"]
        row["embedded_execution"] = link["render_settings"]["context"].get(
            "libraw_execution"
        )
        row["execution"] = ctx.get("libraw_execution")
        row["entrypoint"] = ctx["entrypoint"]
        row["history"] = len(outputs)
        print("signed", item.name, row["execution"], len(outputs), flush=True)

    with patch.object(medir, "check_export", inspect):
        medir.run(dest, "rust", "derivar")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Sin -O")
    observe(Path(sys.argv[1]).resolve())
