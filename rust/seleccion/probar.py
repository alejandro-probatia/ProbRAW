"""Exercise rapid file selection, editing and direct export on a temporary session."""

import argparse
import hashlib
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

import numpy as np
import tifffile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from detalle.color import (
    CA,
    FOCUS,
    NOISE,
    A,
    T,
    api,
    diff_images,
    large_fixture,
    launch,
    measure,
    sha,
)

RAW = ("file", A)
TIFF = ("file", T)
SAVE = ("export", None)
RELEASE = ("release", None)
START = ("inicio", [RAW], 2700)
SHARP = ("ajuste", [("values", FOCUS + NOISE + CA), ("drag", 191), RELEASE], 2450)


def steps(suite, delay):
    def after(*actions):
        return [actions[0], *(([("pause", delay)]) if delay else []), *actions[1:]]

    if suite == "cambio":
        return [
            START,
            SHARP,
            ("tiff", after(TIFF, SAVE), 3200),
            ("raw", after(RAW, SAVE), 3200),
            ("azul", [TIFF], 2700),
            ("volver", [RAW], 2700),
            ("final", [SAVE], 3200),
        ]
    if suite == "arrastre":
        return [
            START,
            ("real", [("zoom", "Zoom 1:1")], 2500),
            ("primero", [("drag", 55), ("drag", 185), RELEASE, SAVE], 3200),
            ("segundo", [("drag", 117), ("drag", 139), SAVE, RELEASE], 3200),
            ("cambiar", [("drag", 143), RELEASE, TIFF], 2700),
            ("volver", [RAW], 2700),
            ("final", [SAVE], 3200),
        ]
    if suite == "controles":
        return [
            START,
            SHARP,
            ("tiff", after(TIFF, ("drag", 67), RELEASE), 2700),
            ("convertir", [SAVE], 3200),
            ("raw", after(RAW, ("drag", 79), RELEASE), 2700),
            ("volver", [TIFF], 2700),
            ("recuperar", [RAW], 2700),
            ("final", [SAVE], 3200),
        ]
    if suite == "grupo":
        return [
            START,
            SHARP,
            ("ida", after(TIFF, RAW, TIFF), 2700),
            ("ambas", after(RAW, ("add", T), SAVE), 3200),
            ("solo", [RAW], 2700),
            ("exportar", [SAVE], 3200),
            ("otra", [TIFF], 2700),
            ("resultados", after(TIFF, ("add", A), SAVE), 3200),
        ]
    raise ValueError(suite)


def run(out, suite, delay, control):
    plan = steps(suite, delay)
    out.mkdir(parents=True)
    launch.HERE = HERE
    launch.PROBE = (
        HERE.parent / "target/functional-seleccion/release" / launch.PROBE.name
    )
    table = {
        "cli": sha(launch.CLI),
        "desktop": sha(Path(os.environ["PROBRAW_NATIVE_GUI"])),
        "probe": sha(launch.PROBE),
        "steps": plan,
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
            original = large_fixture(root)
            prior = root / "02_DRV/01_Muestra.tiff"
            original[prior] = sha(prior)
            api.write_json(root / ".qa-seleccion", plan)
            if replay:
                target.mkdir()
                assert (work / "python").resolve().parent == work
                (work / "python").rename(work / "first-profile")
                api.write_json(
                    root / ".qa-seleccion-time",
                    [
                        table["rust"]["outputs"][name]["time"]
                        for name in table["rust"]["issued"]
                    ],
                )
            states = launch.launch(work, root, target, profile)
            assert all(sha(p) == h for p, h in original.items())
            issued = []
            for label, seq, _ in plan:
                state = states[label]
                assert len(state["events"]) == len(seq)
                if "report" in state:
                    report = state["report"].encode("utf-8")
                    payload = json.loads(report)
                    assert not payload["errors"], payload["errors"]
                    assert payload["input_files"] == len(payload["outputs"])
                    names = [Path(o["output"]).name for o in payload["outputs"]]
                    issued.extend(names)
                    state["report"] = {
                        "sha": hashlib.sha256(report).hexdigest(),
                        "bytes": len(report),
                        "names": names,
                    }
            outputs = {}
            for image in sorted((root / "02_DRV").glob("*.tiff")):
                if image == prior:
                    continue
                source = A if image.name.startswith("01_Muestra") else T
                outputs[image.name] = measure(
                    image, root / "01_ORG" / source, work, profile
                )
                for name in (image.name, image.name + ".probraw.proof.json"):
                    shutil.copyfile(image.parent / name, out / (side + "-" + name))
            print(side, len(states), issued, flush=True)
            assert sorted(issued) == sorted(outputs)
            table[side] = {
                "states": launch.clean(states, work),
                "outputs": outputs,
                "source": {p.name: h for p, h in original.items()},
                "issued": issued,
            }
            root.rename(work / ("run-" + side))
    assert table["python"]["source"] == table["rust"]["source"]
    table.update(
        screens={},
        panels={},
        photos={},
        changes={},
        edits={},
        proof_fields={},
        tiffs={},
        elapsed={},
    )
    if control:
        table["aligned"] = {}
    for label, _, _ in plan:
        a, b = [table[k]["states"][label] for k in ("python", "rust")]
        table["changes"][label] = list(api.differences(a, b))
        for field, prefix, suffix in (
            ("screens", "", ""),
            ("panels", "panel-", ""),
            ("photos", "", "-solo"),
        ):
            table[field][label] = diff_images(
                *(out / f"{k}-{prefix}{label}{suffix}.png" for k in ("python", "rust"))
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
            table["photos"][label]["pixels"],
            table["panels"][label]["pixels"],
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
    api.write_json(out / "prueba.json", table)
    print(table["tiffs"], flush=True)
    return int(
        any(table["changes"].values())
        or any(
            v["pixels"]
            for k in ("photos", "panels", "screens")
            for v in table[k].values()
        )
        or any(v["python"] != v["rust"] for v in table["edits"].values())
        or table["python"]["outputs"] != table["rust"]["outputs"]
    )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar Python sin -O")
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("out", type=Path)
    args.add_argument("suite", choices=["cambio", "controles", "arrastre", "grupo"])
    args.add_argument("--delay", type=int, default=0)
    args.add_argument("--control", action="store_true")
    opts = args.parse_args()
    sys.exit(run(opts.out.resolve(), opts.suite, opts.delay, opts.control))
