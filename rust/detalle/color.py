"""Exercise ProbRAW sharpening, denoising and lateral CA, including reopen and signed TIFFs."""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import tifffile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from blanco.color import A, T, api, diff_images, launch, sha

launch.HERE = HERE
launch.PROBE = HERE.parent / "target/functional-detalle/release" / launch.PROBE.name
FOCUS = [("sharpen", 135), ("radius", 16)]
NOISE = [("noise_luma", 36), ("noise_color", 28)]
CA = [("ca_red", 43), ("ca_blue", -56)]
STEPS = [
    ("inicio", "file", A),
    ("enfoque", "values", FOCUS),
    ("guardarenfoque", "export", None),
    ("radio", "key", "radius"),
    ("luz", "values", NOISE[:1]),
    ("color", "values", NOISE[1:]),
    ("guardarruido", "export", None),
    ("rojo", "values", CA[:1]),
    ("azul", "values", CA[1:]),
    ("inferior", "expand", None),
    ("precision", "precision", None),
    ("arrastre", "drag", 111),
    ("soltar", "release", None),
    ("ajustar", "precision", None),
    ("reaplicar", "values", FOCUS),
    ("guardartodo", "export", None),
    ("borrar", "clear", None),
    ("deshacer", "undo", None),
    ("rehacer", "redo", None),
    ("guardarbase", "export", None),
    ("superior", "show", 0),
    ("recuperar", "values", FOCUS + NOISE + CA),
    ("cambiar", "file", T),
    ("volver", "file", A),
    ("final", "export", None),
]


LARGE = [
    ("inicio", "file", A),
    ("enfoque", "values", FOCUS),
    ("primero", "drag", 55),
    ("segundo", "drag", 185),
    ("soltar", "release", None),
    ("reposo", "wait", 2450),
    ("inferior", "expand", None),
    ("precision", "precision", None),
    ("tercero", "drag", 86),
    ("cuarto", "drag", 149),
    ("liberar", "release", None),
    ("exacto", "wait", 2450),
    ("deshacer", "undo", None),
    ("rehacer", "redo", None),
    ("guardar", "export", None),
    ("ajustar", "precision", None),
    ("borrar", "clear", None),
    ("guardarbase", "export", None),
]


def large_fixture(root):
    # Reuse the synthetic camera tags. All four copies start on an even CFA
    # row and column, so the 2x2 colour arrangement does not change phase.
    make_dng = api.make_dng

    def sensor(path):
        with tempfile.TemporaryDirectory(dir=root.parent) as tmp:
            sample = Path(tmp) / "source.dng"
            make_dng(sample)
            with tifffile.TiffFile(sample) as image:
                page = image.pages[0]
                data = np.tile(page.asarray(), (2, 2))
                tags = [
                    (tag.code, tag.dtype, tag.count, tag.value, False)
                    for tag in page.tags.values()
                    if tag.code
                    in {
                        271,
                        272,
                        274,
                        33421,
                        33422,
                        50706,
                        50707,
                        50708,
                        50714,
                        50717,
                        50721,
                        50728,
                        50778,
                    }
                ]
        if path.exists():
            raise FileExistsError(path)
        tifffile.imwrite(
            path,
            data,
            photometric=32803,
            metadata=None,
            extratags=tags,
            rowsperstrip=960,
        )

    try:
        api.make_dng = sensor
        return api.fixture(root, True)
    finally:
        api.make_dng = make_dng


def measure(image, src, work, side):
    proof = image.with_name(image.name + ".probraw.proof.json")
    doc = json.loads(proof.read_bytes())
    result = subprocess.run(
        [launch.CLI, "verify-proof", proof, "--tiff", image, "--raw", src],
        capture_output=True,
        timeout=40,
        check=True,
        cwd=work,
        env={
            **os.environ,
            "PROBRAW_NATIVE_ONLY": "1",
            "PROBRAW_HOME": str(work / side / ".probraw"),
        },
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    with tifffile.TiffFile(image) as tf:
        page = tf.pages[0]
        return {
            "sha": sha(image),
            "pixels": hashlib.sha256(page.asarray().tobytes()).hexdigest(),
            "shape": page.shape,
            "bits": page.bitspersample,
            "proof": sha(proof),
            "time": doc["generated_at_utc"],
            "verify": result.returncode,
        }


def compare(out, control, large=False):
    steps = LARGE if large else STEPS
    out.mkdir(parents=True)
    table = {
        "cli": sha(launch.CLI),
        "desktop": sha(Path(os.environ["PROBRAW_NATIVE_GUI"])),
        "probe": sha(launch.PROBE),
        "steps": steps,
        "controller": sha(HERE / "dialog.inc"),
        "reference": sha(HERE / "referencia.py"),
    }
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        work = Path(tmp).resolve()
        api.ensure_local_proof_identity(base_dir=work / "identity")
        for side in ["python", "rust", "control"] if control else ["python", "rust"]:
            replay = side == "control"
            profile = "python" if replay else side
            target = out / side if replay else out
            root = work / "Ensayo"
            original = large_fixture(root) if large else api.fixture(root, True)
            prior = root / "02_DRV/01_Muestra.tiff"
            original[prior] = sha(prior)
            api.write_json(root / ".qa-detail", steps)
            if replay:
                target.mkdir()
                assert (
                    work.resolve() == work
                    and (work / "python").resolve().parent == work
                )
                (work / "python").rename(work / "first-profile")
                api.write_json(
                    root / ".qa-detail-time",
                    [v["time"] for v in table["rust"]["outputs"].values()],
                )
            states = launch.launch(work, root, target, profile)
            assert all(sha(p) == h for p, h in original.items())
            for state in states.values():
                if "report" in state:
                    report = state["report"].encode("utf-8")
                    state["report"] = {
                        "sha": hashlib.sha256(report).hexdigest(),
                        "bytes": len(report),
                    }
            outputs = {}
            for image in sorted((root / "02_DRV").glob("01_Muestra_v*.tiff")):
                outputs[image.name] = measure(image, root / "01_ORG" / A, work, profile)
                for name in (image.name, image.name + ".probraw.proof.json"):
                    shutil.copyfile(image.parent / name, out / (side + "-" + name))
            print(side, len(states), list(outputs), flush=True)
            assert len(outputs) == sum(step == "export" for _, step, _ in steps)
            table[side] = {
                "states": launch.clean(states, work),
                "outputs": outputs,
                "source": {p.name: h for p, h in original.items()},
            }
            root.rename(work / ("run-" + side))
    assert table["python"]["source"] == table["rust"]["source"]
    table.update(
        screens={},
        panels={},
        changes={},
        edits={},
        proof_fields={},
        tiffs={},
        elapsed={},
    )
    if control:
        table["aligned"] = {}
    for label, _, _ in steps:
        a, b = [table[k]["states"][label] for k in ("python", "rust")]
        table["changes"][label] = list(api.differences(a, b))
        for field, prefix in (("screens", ""), ("panels", "panel-")):
            table[field][label] = diff_images(
                *(out / f"{k}-{prefix}{label}.png" for k in ("python", "rust"))
            )
        if control:
            table["aligned"][label] = diff_images(
                out / "control" / f"python-{label}.png", out / f"rust-{label}.png"
            )
        table["elapsed"][label] = [
            (out / f"{k}-{label}-ms.txt").read_text(encoding="utf-8")
            for k in (
                ["python", "rust", "control/python"] if control else ["python", "rust"]
            )
        ]
        docs = [out / f"{k}-{label}-edit.json" for k in ("python", "rust")]
        table["edits"][label] = {
            "python": sha(docs[0]),
            "rust": sha(docs[1]),
            "fields": list(
                api.differences(*(json.loads(t.read_bytes()) for t in docs))
            ),
        }
        print(
            label,
            table["changes"][label][:4],
            table["panels"][label]["pixels"],
            table["screens"][label]["pixels"],
            len(table["edits"][label]["fields"]),
            flush=True,
        )
    for name in table["rust"]["outputs"]:
        files = [out / (k + "-" + name) for k in ("python", "rust")]
        a, b = [tifffile.imread(image).astype(np.int32) for image in files]
        diff = np.abs(a - b)
        table["tiffs"][name] = {
            "count": int(np.count_nonzero(diff)),
            "max": int(diff.max()),
            "equal": sha(files[0]) == sha(files[1]),
        }
        table["proof_fields"][name] = list(
            api.differences(
                *(
                    json.loads(
                        image.with_name(image.name + ".probraw.proof.json").read_bytes()
                    )
                    for image in files
                )
            )
        )
    api.write_json(out / "color.json", table)
    print(table["tiffs"], flush=True)
    return int(
        any(table["changes"].values())
        or any(v["pixels"] for k in ("panels", "screens") for v in table[k].values())
        or any(v["python"] != v["rust"] for v in table["edits"].values())
        or table["python"]["outputs"] != table["rust"]["outputs"]
    )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar Python sin -O")
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("out", type=Path)
    args.add_argument(
        "--control",
        action="store_true",
        help="Repeat Python with matching durations and proof times",
    )
    args.add_argument(
        "--large",
        action="store_true",
        help="Exercise interactive detail on a 1440-by-960 DNG",
    )
    opts = args.parse_args()
    sys.exit(compare(opts.out.resolve(), opts.control, opts.large))
