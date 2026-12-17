"""Replay both direct development buttons and the menu with a populated queue."""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import tifffile
from PIL import Image, ImageChops

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "grupos"))
from lote import differences, ejecutar, make_dng, recipe, sha

from probraw.core.models import write_json
from probraw.provenance.probraw_proof import ensure_local_proof_identity
from probraw.session import create_session
from probraw.sidecar import write_raw_sidecar

ejecutar.HERE = HERE
STATES = [
    "inicio",
    "vacia",
    "invalida",
    "sinimagenes",
    "derivados",
    "seleccion",
    "seleccionreposo",
    "atajo",
    "atajoreposo",
    "carpeta",
    "monitor",
    "volver",
]
BATCHES = ["seleccion", "atajo", "carpeta"]


def fixture(root, manual):
    src = root / "01_ORG"
    dest = root / "02_DRV"
    src.mkdir(parents=True)
    dest.mkdir()
    (root / "vacia").mkdir()
    (root / ".qa-monitor").touch()
    (root / ".qa-aplicar").touch()
    profiles = root / "00_configuraciones/perfiles de ajuste"
    profiles.mkdir(parents=True)
    raw = src / "01_Muestra.dng"
    make_dng(raw)
    image = np.arange(102 * 138 * 3, dtype=np.uint16).reshape((102, 138, 3))
    Image.fromarray((image % 256).astype("uint8")).save(src / "01_Muestra.png")
    tifffile.imwrite(src / "02_Azul.TIF", image, photometric="rgb")
    (src / "03_dañada.JPG").write_bytes(b"invalid")
    (src / "no imagen.txt").write_text("opcional", encoding="ascii")
    (src / "otras").mkdir()
    shutil.copyfile(src / "01_Muestra.png", src / "otras/04.png")
    (dest / "01_Muestra.tiff").write_bytes(b"preserve")
    for p in src.iterdir():
        os.utime(p, ns=(1797336000000000000,) * 2)
    definitions = []
    for key, space, ev in [("A", "srgb", -0.5), ("B", "adobe_rgb", 0.125)]:
        manifest = profiles / (key + ".json")
        write_json(
            manifest,
            {
                "recipe": asdict(recipe(space, ev)),
                "detail_adjustments": {"sharpen": 0, "radius": 14},
                "render_adjustments": {"brightness_ev": 0.5},
            },
        )
        definitions.append(
            {
                "name": "Ajuste " + key,
                "id": key,
                "kind": "manual",
                "profile_type": "basic",
                "manifest_path": manifest.relative_to(root).as_posix(),
            }
        )
    create_session(
        root,
        name="Aplicación directa",
        queue=[
            {"source": str(src / p), "development_profile_id": "B", "status": "pending"}
            for p in ("02_Azul.TIF", "01_Muestra.dng")
        ],
        state={
            "active_development_profile_id": "" if manual else "A",
            "development_profiles": definitions,
            "batch_input_dir": str(src),
            "batch_output_dir": str(dest),
            "tiff_compression": "none",
            "tiff_maxworkers": 1,
        },
    )
    prior = write_raw_sidecar(
        raw,
        recipe=recipe("prophoto_rgb", -0.25),
        session_name="Aplicación directa",
        session_root=root,
        development_profile={
            "id": "own",
            "name": "Guardado en la toma",
            "kind": "manual",
        },
        detail_adjustments={"radius": 16},
        render_adjustments={"brightness_ev": -0.25},
    )
    state = json.loads(prior.read_bytes())
    state["created_at"] = state["updated_at"] = "2026-03-19T13:04:05+00:00"
    state["mtf_analysis"] = {"value": 17}
    write_json(prior, state)
    return {p: sha(p) for p in src.rglob("*") if p.is_file() and p != prior}


def capture(work, root, out, side, manual, scenario, times=None):
    original = scenario.fixture(root, manual)
    start = datetime.now(UTC).replace(microsecond=0)
    full = ejecutar.launch(work, root, out, "python" if times else side, times=times)
    end = datetime.now(UTC).replace(microsecond=0)
    assert original == {p: sha(p) for p in original}
    assert (root / "02_DRV/01_Muestra.tiff").read_bytes() == b"preserve"
    states = {}
    for key in scenario.STATES:
        state = full[key]
        raw = state.pop("report")
        state["report_hash"] = hashlib.sha256(raw.encode()).hexdigest()
        try:
            state["report"] = json.loads(raw)
        except ValueError:
            state["report"] = raw
        # Pillow embeds repr(path) in its message. Keep the exact original
        # hash above, remove the private fixture directory from the transcript.
        if isinstance(state["report"], dict):
            for error in state["report"].get("errors", []):
                error["error"] = error["error"].replace(repr(str(work))[1:-1], "$ROOT")
        states[key] = ejecutar.clean(state, work)
    details = {}
    docs = {}
    issued = {}
    target = root / "02_DRV"
    for proof in sorted(target.glob("*.tiff.probraw.proof.json")):
        data = json.loads(proof.read_bytes())
        src = root / "01_ORG" / data["subject"]["source_raw"]["basename"]
        name = data["subject"]["output_tiff"]["basename"]
        image = target / name
        assert src in original and image.is_file()
        result = subprocess.run(
            [ejecutar.CLI, "verify-proof", proof, "--tiff", image, "--raw", src],
            cwd=work,
            env={
                **os.environ,
                "PROBRAW_NATIVE_ONLY": "1",
                "PROBRAW_HOME": str(work / side / ".probraw"),
            },
            capture_output=True,
            check=False,
            timeout=35,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        assert not result.returncode, (side, name, result.stderr[-220:])
        docs[proof.name] = data
        shutil.copyfile(proof, out / (side + "-" + proof.name))
        issued[name] = data["generated_at_utc"]
        with tifffile.TiffFile(image) as tf:
            page = tf.pages[0]
            details[name] = {
                "source": src.name,
                "shape": list(page.shape),
                "tiff": sha(image),
                "samples": hashlib.sha256(page.asarray().tobytes()).hexdigest(),
                "icc": hashlib.sha256(page.tags[34675].value).hexdigest(),
                "verified": True,
            }
    sidecar = root / "01_ORG/01_Muestra.dng.probraw.json"
    edits = json.loads(sidecar.read_bytes())
    docs[sidecar.name] = edits
    shutil.copyfile(sidecar, out / (side + "-" + sidecar.name))
    rendered = [v["rendered_at"] for v in edits.get("outputs", [])]
    if not times:
        assert all(
            start <= datetime.fromisoformat(x) <= end
            for x in [*issued.values(), *rendered]
        )
    files = {
        p.relative_to(root).as_posix(): sha(p)
        for p in [*target.rglob("*"), sidecar]
        if p.is_file()
    }
    print(
        side,
        len(files),
        [
            (k, states[k]["active"], states[k]["count"], states[k]["prompts"])
            for k in scenario.STATES
        ],
        flush=True,
    )
    root.rename(work / ("run-" + side))
    return {
        "states": states,
        "results": details,
        "files": files,
        "originals": {p.relative_to(root).as_posix(): s for p, s in original.items()},
        "issued": issued,
        "rendered": rendered,
        "start": start.isoformat(),
        "stop": end.isoformat(),
        "profile": edits.get("development_profile"),
        "mtf": edits.get("mtf_analysis"),
    }, docs


def compare(out, manual, scenario=None):
    if scenario is None:
        scenario = sys.modules[__name__]
    out.mkdir(parents=True)
    report = {"manual": manual, "cli": sha(ejecutar.CLI), "probe": sha(ejecutar.PROBE)}
    with tempfile.TemporaryDirectory(dir=out.parent, prefix="acciones-") as tmp:
        work = Path(tmp).resolve()
        root = work / "Ensayo"
        ensure_local_proof_identity(base_dir=work / "identity")
        a, left = capture(work, root, out, "python", manual, scenario)
        b, right = capture(work, root, out, "rust", manual, scenario)
        report.update(python=a, rust=b)
        if set(a["issued"]) == set(b["issued"]) and len(a["rendered"]) == len(
            b["rendered"]
        ):
            control = out / "control"
            control.mkdir()
            order = [
                Path(it["output"]).name
                for k in scenario.BATCHES
                for it in a["states"][k]["report"]["outputs"]
            ]
            assert set(order) == set(a["issued"]) and len(order) == len(a["issued"])
            times = [[b["issued"][n] for n in order], b["rendered"]]
            c, aligned = capture(
                work, root, control, "control", manual, scenario, times
            )
            report["control"] = c
            for key, source in [("direct", left), ("same_times", aligned)]:
                report[key] = {
                    n: list(differences(source[n], right[n])) for n in source
                }
            print("replay", c["files"] == b["files"], flush=True)
    screens = {}
    for key in scenario.STATES:
        paths = [out / (s + "-" + key + ".png") for s in ("python", "rust")]
        with Image.open(paths[0]) as p, Image.open(paths[1]) as r:
            assert p.size == r.size
            channels = ImageChops.difference(p.convert("RGB"), r.convert("RGB")).split()
            rgb = ImageChops.lighter(channels[0], ImageChops.lighter(*channels[1:]))
            screens[key] = {
                "python": sha(paths[0]),
                "rust": sha(paths[1]),
                "dimensions": [list(p.size), list(r.size)],
                "pixels": sum(rgb.histogram()[1:]),
                "bounds": rgb.getbbox(),
            }
    report["screens"] = screens
    print("screens", [(k, v["pixels"]) for k, v in screens.items()])
    print("states", list(differences(a["states"], b["states"]))[:12])
    with (out / "report.json").open("x", encoding="utf-8", newline="\n") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
        f.write("\n")
    return int(
        a["files"] != b["files"]
        or report.get("control", {}).get("files") != b["files"]
        or a["states"] != b["states"]
        or any(v["pixels"] for v in screens.values())
    )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O")
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("out", type=Path)
    args.add_argument("--manual", action="store_true")
    options = args.parse_args()
    raise SystemExit(compare(options.out.resolve(), options.manual))
