"""Real NEF replay with the release CLI and a separate offscreen Qt controller."""

import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import tifffile
from PIL import Image

sys.path.insert(0, str(Path.cwd() / "rust/restauracion"))
from recorrido import lote, run, sha


def pixels(image):
    """Compare sensor outputs independently of TIFF offsets and the embedded ICC."""
    with tifffile.TiffFile(image) as tf, image.open("rb") as stream:
        page = tf.pages[0]
        samples = page.asarray()
        tags = {}
        for tag in page.tags.values():
            stream.seek(tag.valueoffset)
            payload = stream.read(tag.valuebytecount)
            assert len(payload) == tag.valuebytecount
            tags[str(tag.code)] = {
                "bytes": len(payload),
                "sha256": hashlib.sha256(payload).hexdigest(),
            }
        return {
            "rgb": hashlib.sha256(samples.tobytes(order="C")).hexdigest(),
            "tags": tags,
        }


def main(work, controller, out):
    assert __debug__ and not work.exists() and not out.exists()
    root = work / "Sesion"
    src = root / "01_ORG"
    dst = root / "02_DRV"
    src.mkdir(parents=True)
    dst.mkdir()
    (root / ".qa-monitor").touch()
    run.PROBE = controller / "release" / run.PROBE.name
    original = Path("testdata/raw/batch/AMG_20190709_TRASIEGO_0004.NEF").resolve(
        strict=True
    )
    digest = sha(original)
    assert original.stat().st_size == 53979691
    lote.ensure_local_proof_identity(base_dir=work / "identity")
    lote.create_session(
        root,
        name="Sensor",
        queue=[],
        state={
            "batch_input_dir": str(src),
            "batch_output_dir": str(dst),
            "tiff_compression": "none",
            "tiff_maxworkers": 1,
        },
    )
    for key, bright in (("01", 1.0), ("02", 0.35)):
        target = src / (key + ".NEF")
        shutil.copyfile(original, target)
        r = lote.recipe("prophoto_rgb", 0.0)
        r.libraw_bright = bright
        r.white_balance_mode = "camera_metadata"
        lote.write_raw_sidecar(
            target, recipe=r, session_name="Sensor", session_root=root
        )
    first = [
        ["inicial", "select", "01.NEF"],
        ["siguiente", "select", "02.NEF"],
        ["volver", "select", "01.NEF"],
        ["repetir", "select", "02.NEF"],
    ]
    plans = {
        "navegar": first,
        "directo": [["directa", "select", "02.NEF"], ["exportar", "export"]],
    }
    summary = {
        "source": digest,
        "bytes": original.stat().st_size,
        "cli": sha(run.CLI),
        "steps": {},
    }
    Image.MAX_IMAGE_PIXELS = 100000000
    for phase, plan in plans.items():
        folder = work / phase
        folder.mkdir()
        lote.write_json(root / ".qa-restauracion", plan)
        states = run.launch(work, root, folder, "rust", resume=phase != "navegar")
        for tag, _, *args in plan:
            state = states[tag]
            path = folder / (tag + ".png")
            with Image.open(path) as im:
                pix = hashlib.sha256(im.convert("RGB").tobytes()).hexdigest()
                shape = list(im.size)
            expected = args[0] if args else "02.NEF"
            assert (
                not state["prompts"]
                and state["current"] == expected
                and state["loaded"]
            )
            bright = state["recipe"]["libraw_bright"]
            assert bright == (1 if expected == "01.NEF" else 0.35)
            summary["steps"][tag] = {
                "rgb": pix,
                "size": shape,
                "bright": bright,
                "cache": state["cached"],
            }
            print(tag, shape, bright, pix[:12], flush=True)
        assert all(sha(p) == digest for p in [original, src / "01.NEF", src / "02.NEF"])
    image = dst / "02.tiff"
    proof = dst / "02.tiff.probraw.proof.json"
    c = subprocess.run(
        [run.CLI, "verify-proof", proof, "--raw", src / "02.NEF", "--tiff", image],
        cwd=work,
        check=True,
        env={
            **os.environ,
            "PROBRAW_HOME": str(work / "rust/.probraw"),
            "PROBRAW_NATIVE_ONLY": "1",
        },
        timeout=90,
        capture_output=True,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    meta = json.loads(proof.read_bytes())["process"]["recipe_parameters"]
    assert meta["libraw_bright"] == 0.35
    with tifffile.TiffFile(image) as tf:
        pg = tf.pages[0]
        assert (
            pg.dtype == np.uint16
            and pg.shape[-1] == 3
            and list(pg.shape[1::-1]) == summary["steps"]["directa"]["size"]
        )
        summary["export"] = {
            "tiff": sha(image),
            "proof": sha(proof),
            "verified": c.returncode,
            "shape": list(pg.shape),
            "bits": pg.bitspersample,
            "bright": meta["libraw_bright"],
        }
    summary["planes"] = pixels(image)
    v = summary["steps"]
    assert v["siguiente"]["rgb"] == v["directa"]["rgb"] == v["repetir"]["rgb"]
    assert v["inicial"]["rgb"] == v["volver"]["rgb"] != v["siguiente"]["rgb"]
    out.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8", newline="\n")
    print("NEF, navigation and signature OK", summary["export"]["shape"], flush=True)


if __name__ == "__main__":
    main(*(Path(x).resolve() for x in sys.argv[1:]))
