"""Exercise the optional RAW audit separately from the reference queue."""

import argparse
import json
import tempfile
from pathlib import Path

import cola
import ejecutar


def run(out):
    out.mkdir(parents=True)
    raw = ejecutar.ROOT / "testdata/raw/batch/AMG_20190709_TRASIEGO_0004.NEF"
    original = ejecutar.sha(raw)
    with tempfile.TemporaryDirectory(dir=out.parent, prefix="audit-") as tmp:
        work = Path(tmp).resolve()
        root = work / "Ensayo"
        paths = {p: ejecutar.sha(p) for p in cola.fixture(root, raw)}
        cola.ensure_local_proof_identity(base_dir=work / "identity")
        data = ejecutar.launch(work, root, out, "rust", audit=True)
        assert all(ejecutar.sha(p) == value for p, value in paths.items())
        assert ejecutar.sha(raw) == original
        dest = root / "02_DRV"
        manifest = json.loads((dest / "batch_manifest.json").read_bytes())
        [entry] = manifest["entries"]
        assert entry["source_sha256"] == original
        output = dest / "01-bien_v002.tiff"
        audit = dest / "_linear_audit/01-bien_v002.scene_linear.tiff"
        proof = Path(str(output) + ".probraw.proof.json")
        assert Path(entry["linear_audit_tiff"]) == audit
        assert entry["output_sha256"] == ejecutar.sha(output)
        assert entry["proof_sha256"] == ejecutar.sha(proof)
        assert (
            Path(
                json.loads(proof.read_bytes())["process"]["render_settings"]["context"][
                    "linear_audit_tiff"
                ]
            )
            == audit
        )
        assert data["mixta"]["count"] == "3" and data["reintento"]["count"] == "1"
        result = {
            "cli": ejecutar.sha(ejecutar.CLI),
            "probe": ejecutar.sha(ejecutar.PROBE),
            "source_intact": True,
            "linked": True,
            "files": {
                p.relative_to(root).as_posix(): ejecutar.sha(p)
                for p in sorted(dest.rglob("*"))
                if p.is_file()
            },
        }
    with (out / "audit.json").open("x", encoding="utf-8", newline="\n") as f:
        json.dump(result, f, indent=2)
        f.write("\n")
    print("RAW audit, metadata and original verified")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O")
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("out", type=Path)
    run(args.parse_args().out.resolve())
