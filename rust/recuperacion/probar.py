"""Restart the real offscreen applications on the same isolated three-photo session."""

import argparse
import hashlib
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from detalle.color import A, api, launch, measure, sha

B = "04_Repetida.dng"
C = "05_Nueva.dng"
D = "00_configuraciones/session.json"
PLAN = [
    [
        ("abrir", "open", None),
        ("una", "file", A),
        (
            "cambioA",
            "edit",
            {
                "sharpen": 143,
                "brightness_ev": 13,
                "contrast": 21,
                "noise_color": 28,
                "grade_midtones_hue": 143,
                "grade_midtones_saturation": 32,
            },
        ),
        ("guardarA", "save", None),
        ("dos", "file", B),
        (
            "cambioB",
            "edit",
            {
                "sharpen": 67,
                "brightness_ev": -26,
                "contrast": -17,
                "noise_color": 15,
                "ca_blue": -56,
                "saturation": 33,
            },
        ),
        ("guardarB", "save", None),
    ],
    [
        ("reinicio", "open", None),
        ("volverB", "file", B),
        ("salidaB", "export", None),
        ("volverA", "file", A),
        ("salidaA", "export", None),
        ("nueva", "file", C),
        ("salidaC", "export", None),
    ],
]


def run(out):
    launch.HERE = HERE
    launch.PROBE = HERE.parent / "target/functional-desktop/release" / launch.PROBE.name
    out = out.resolve()
    out.mkdir(parents=True)
    table = {
        "cli": sha(launch.CLI),
        "desktop": sha(Path(os.environ["PROBRAW_NATIVE_GUI"])),
        "probe": sha(launch.PROBE),
        "plan": PLAN,
    }
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        work = Path(tmp).resolve()
        api.ensure_local_proof_identity(base_dir=work / "identity")
        for side in ("python", "rust"):
            root = work / "Ensayo"
            original = api.fixture(root, True)
            src = root / "01_ORG"
            for name in (B, C):
                shutil.copyfile(src / A, src / name)
                os.utime(src / name, ns=(1797336000000000000,) * 2)
                original[src / name] = sha(src / name)
            prior = root / "02_DRV/01_Muestra.tiff"
            original[prior] = sha(prior)
            result = table[side] = {
                "states": {},
                "outputs": {},
                "sources": {
                    str(p.relative_to(root)): digest for p, digest in original.items()
                },
            }
            for i, plan in enumerate(PLAN):
                api.write_json(root / ".qa-recovery", plan)
                target = out / str(i)
                target.mkdir(exist_ok=True)
                states = launch.launch(work, root, target, side, resume=i > 0)
                for label, action, _ in plan:
                    state = states[label]
                    saved = target / f"{side}-{label}-saved.json"
                    part = result["states"][label] = {
                        k: state[k]
                        for k in ("source", "controls", "count", "initial_size")
                    }
                    part["session"] = sha(saved)
                    if action == "export":
                        report = state["report"].encode("utf-8")
                        data = json.loads(report)
                        assert not data["errors"] and len(data["outputs"]) == 1
                        part["report"] = hashlib.sha256(report).hexdigest()
                        img = Path(data["outputs"][0]["output"])
                        assert (
                            img.parent.resolve() == (root / "02_DRV").resolve()
                            and img != prior
                        )
                        result["outputs"][label] = measure(
                            img, src / state["source"], work, side
                        )
                assert all(sha(p) == digest for p, digest in original.items())
                shutil.copyfile(root / D, target / f"{side}-exit.json")
                for name in (A, B, C):
                    sidecar = src / (name + ".probraw.json")
                    if sidecar.exists():
                        shutil.copyfile(sidecar, target / f"{side}-{name}.json")
                print(side, i, len(states), flush=True)
            root.rename(work / ("run-" + side))
    api.write_json(out / "resumen.json", table)
    assert table["python"]["sources"] == table["rust"]["sources"]
    for label, ref in table["python"]["states"].items():
        native = table["rust"]["states"][label]
        print(
            label,
            [k for k in ref if native[k] != ref[k]],
            [
                k
                for k in ref["controls"]
                if native["controls"].get(k) != ref["controls"][k]
            ],
        )
    for label, ref in table["python"]["outputs"].items():
        print(
            label,
            [k for k, v in ref.items() if table["rust"]["outputs"][label].get(k) != v],
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    run(p.parse_args().out)
