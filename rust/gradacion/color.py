"""Exercise ProbRAW tone and colour grading, including reopen and signed TIFFs."""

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
launch.PROBE = HERE.parent / "target/functional-gradacion/release" / launch.PROBE.name
GRADE = [
    ("grade_midtones_hue", 143),
    ("grade_midtones_saturation", 32),
    ("grade_shadows_hue", 237),
    ("grade_shadows_saturation", -19),
    ("grade_highlights_hue", 51),
    ("grade_highlights_saturation", 28),
    ("grade_blending", 67),
    ("grade_balance", -22),
]
LIGHT = [
    ("brightness_ev", 13),
    ("contrast", 21),
    ("black_point", 17),
    ("white_point", 842),
    ("midtone", 117),
]
REGIONS = [("shadows", 38), ("highlights", -31), ("blacks", -17), ("whites", 15)]
SAT = [("vibrance", 35), ("saturation", -17)]
STEPS = [
    ("inicio", "file", A),
    ("abrir", "expand", None),
    ("primerajuste", "values", GRADE[:2]),
    ("color", "values", GRADE[2:]),
    ("tecla", "key", "grade_midtones_hue"),
    ("borrar", "clear", None),
    ("deshacer", "undo", None),
    ("rehacer", "redo", None),
    ("gradacion", "values", GRADE),
    ("reposo", "wait", 9200),
    ("guardarcolor", "export", None),
    ("claro", "show", 356),
    ("tono", "values", LIGHT),
    ("regiones", "values", REGIONS),
    ("intensidad", "values", SAT),
    ("guardarmezcla", "export", None),
    ("limpiartono", "tone", None),
    ("limpiarcolor", "clear", None),
    ("guardarbase", "export", None),
    ("reaplicar", "values", GRADE + LIGHT + REGIONS + SAT),
    ("cambiar", "file", T),
    ("volver", "file", A),
    ("comprobar", "expand", None),
    ("final", "export", None),
]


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


def compare(out, control):
    out.mkdir(parents=True)
    table = {
        "cli": sha(launch.CLI),
        "desktop": sha(Path(os.environ["PROBRAW_NATIVE_GUI"])),
        "probe": sha(launch.PROBE),
        "steps": STEPS,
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
            original = api.fixture(root, True)
            prior = root / "02_DRV/01_Muestra.tiff"
            original[prior] = sha(prior)
            api.write_json(root / ".qa-grade", STEPS)
            if replay:
                target.mkdir()
                assert (
                    work.resolve() == work
                    and (work / "python").resolve().parent == work
                )
                (work / "python").rename(work / "first-profile")
                api.write_json(
                    root / ".qa-grade-time",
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
            assert len(outputs) == sum(step == "export" for _, step, _ in STEPS)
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
    for label, _, _ in STEPS:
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
    opts = args.parse_args()
    sys.exit(compare(opts.out.resolve(), opts.control))
