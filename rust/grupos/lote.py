"""Replay a real mixed-profile desktop queue, keeping both independent and clock-matched output."""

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

import tifffile
from PIL import Image, ImageChops

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "monitor"), str(HERE.parent / "functional/closure")]
import ejecutar
from sensor import make_dng

from probraw.core.models import Recipe, write_json
from probraw.core.recipe import save_recipe
from probraw.profile.generic import ensure_generic_output_profile
from probraw.provenance.probraw_proof import ensure_local_proof_identity
from probraw.session import create_session
from probraw.sidecar import write_raw_sidecar

# Use the common isolation and native fallback checks. Redirect only the
# offscreen driver so the Python application remains the unmodified reference.
ejecutar.HERE = HERE
sha = ejecutar.sha
IDS = ["A", "B", "A", "B", "C", "D", "A", ""]


def recipe(space, ev):
    return Recipe(
        output_space=space,
        output_linear=False,
        tone_curve={
            "srgb": "srgb",
            "adobe_rgb": "gamma:2.2",
            "prophoto_rgb": "gamma:1.8",
        }[space],
        profiling_mode=False,
        exposure_compensation=ev,
    )


def fixture(root):
    src = root / "01_ORG"
    dest = root / "02_DRV"
    src.mkdir(parents=True)
    dest.mkdir()
    (root / ".qa-monitor").touch()
    (root / ".qa-groups").touch()
    profiles = root / "00_configuraciones/perfiles de ajuste"
    profiles.mkdir(parents=True)
    files = []
    for i in range(len(IDS)):
        p = src / f"{i:02}.dng"
        if i == 0:
            make_dng(p)
        else:
            shutil.copyfile(files[0], p)
        os.utime(p, ns=(1797336000000000000,) * 2)
        files.append(p)

    def rel(name):
        return (profiles / name).relative_to(root).as_posix()

    definitions = [
        {
            "id": "A",
            "name": "Primer perfil",
            "kind": "manual",
            "manifest_path": rel("uno.json"),
        },
        {
            "id": "B",
            "name": "Archivo de receta",
            "kind": "advanced",
            "manifest_path": rel("dos.json"),
            "recipe_path": rel("dos.yml"),
        },
        {"id": "C", "name": "Calibrado", "manifest_path": rel("tres.json")},
        {
            "id": "D",
            "name": "Receta del manifiesto",
            "manifest_path": rel("cuatro.json"),
        },
    ]
    write_json(
        profiles / "uno.json",
        {
            "recipe": asdict(recipe("srgb", -0.5)),
            "detail_adjustments": {"sharpen": 0, "radius": 14},
            "render_adjustments": {"brightness_ev": 0.5},
        },
    )
    write_json(profiles / "dos.json", {"recipe": asdict(recipe("prophoto_rgb", 2.0))})
    save_recipe(recipe("adobe_rgb", -0.125), profiles / "dos.yml")
    write_json(
        profiles / "tres.json",
        {"kind": "chart", "calibrated_recipe": asdict(recipe("prophoto_rgb", 0.125))},
    )
    save_recipe(recipe("srgb", 0.75), profiles / "d.json")
    write_json(
        profiles / "cuatro.json",
        {
            "render_recipe_path": rel("d.json"),
            "recipe": asdict(recipe("adobe_rgb", -1.0)),
        },
    )
    create_session(
        root,
        name="Perfiles",
        queue=[
            {"source": str(path), "development_profile_id": key, "status": "pending"}
            for path, key in zip(files, IDS, strict=True)
        ],
        state={
            "development_profiles": definitions,
            "batch_input_dir": str(src),
            "batch_output_dir": str(dest),
            "tiff_compression": "none",
            "tiff_maxworkers": 1,
        },
    )
    prior = write_raw_sidecar(
        files[3],
        recipe=recipe("prophoto_rgb", -0.25),
        session_name="Perfiles",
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
    # A previous MTF measurement alone must not override a profile recipe.
    write_json(Path(str(files[6]) + ".probraw.json"), {"mtf_analysis": {"value": 39}})
    return files


def differences(a, b, name=""):
    if type(a) is not type(b):
        yield name
    elif isinstance(a, dict):
        for k in sorted(a.keys() | b.keys()):
            field = f"{name}.{k}"
            if k not in a or k not in b:
                yield field
            else:
                yield from differences(a[k], b[k], field)
    elif isinstance(a, list) and len(a) == len(b):
        for i, (l, r) in enumerate(zip(a, b, strict=True)):
            yield from differences(l, r, f"{name}[{i}]")
    elif a != b:
        yield name


def capture(work, root, out, side, times, workers=1, cached=False):
    inputs = fixture(root)
    if cached:
        ensure_generic_output_profile(
            "srgb", directory=root / "00_configuraciones/profiles/standard"
        )
    originals = {p: sha(p) for p in inputs}
    start = datetime.now(UTC).replace(microsecond=0)
    data = ejecutar.launch(
        work, root, out, "python" if times else side, times=times, workers=workers
    )
    end = datetime.now(UTC).replace(microsecond=0)
    assert originals == {p: sha(p) for p in inputs}
    states = ejecutar.clean(data, work)
    details = {}
    docs = {}
    issued = {}
    target = root / "02_DRV"
    for i, p in enumerate(inputs):
        image = target / (p.stem + ".tiff")
        if not image.exists():
            continue
        proof = Path(str(image) + ".probraw.proof.json")
        sidecar = Path(str(p) + ".probraw.json")
        proof_data = json.loads(proof.read_bytes())
        state = json.loads(sidecar.read_bytes())
        docs[i] = [proof_data, state]
        for doc in [sidecar, proof]:
            shutil.copyfile(doc, out / (side + "-" + doc.name))
        issued[i] = [proof_data["generated_at_utc"], state["updated_at"]]
        if not times:
            assert all(start <= datetime.fromisoformat(x) <= end for x in issued[i])
        result = subprocess.run(
            [ejecutar.CLI, "verify-proof", proof, "--tiff", image, "--raw", p],
            cwd=work,
            env={
                **os.environ,
                "PROBRAW_NATIVE_ONLY": "1",
                "PROBRAW_HOME": str(work / side / ".probraw"),
            },
            capture_output=True,
            check=False,
            timeout=30,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        assert result.returncode == 0, (side, i, result.stderr[-220:])
        with tifffile.TiffFile(image) as tf:
            page = tf.pages[0]
            details[i] = {
                "profile": state["development_profile"].get("id"),
                "ev": state["recipe"]["exposure_compensation"],
                "space": state["recipe"]["output_space"],
                "brightness": state["render_adjustments"].get("brightness_ev"),
                "radius": state["detail_adjustments"].get("radius"),
                "mtf": state.get("mtf_analysis"),
                "verified": True,
                "samples": hashlib.sha256(page.asarray().tobytes()).hexdigest(),
                "icc": hashlib.sha256(page.tags[34675].value).hexdigest(),
                "tiff": sha(image),
                "sidecar": sha(sidecar),
                "proof": sha(proof),
            }
    files = {
        p.relative_to(root).as_posix(): sha(p)
        for p in sorted(target.rglob("*"))
        if p.is_file()
    }
    files.update(
        {
            p.relative_to(root).as_posix(): sha(p)
            for p in sorted((root / "01_ORG").glob("*.probraw.json"))
        }
    )
    print(
        side,
        [
            (i, v["profile"], v["space"], v["ev"], v["brightness"])
            for i, v in details.items()
        ],
        flush=True,
    )
    print(
        "order",
        [e[0] for e in states["procesar-progress"] if e[1] == "done"],
        flush=True,
    )
    root.rename(work / ("run-" + side))
    return {
        "result": details,
        "states": states,
        "files": files,
        "originals": [*originals.values()],
        "issued": issued,
        "start": start.isoformat(),
        "stop": end.isoformat(),
    }, docs


def compare(out, workers, cached):
    out.mkdir(parents=True)
    report = {
        "cached": cached,
        "workers": workers,
        "cli": sha(ejecutar.CLI),
        "probe": sha(ejecutar.PROBE),
    }
    with tempfile.TemporaryDirectory(dir=out.parent, prefix="perfil-") as tmp:
        work = Path(tmp).resolve()
        root = work / "Ensayo"
        ensure_local_proof_identity(base_dir=work / "identity")
        a, left = capture(work, root, out, "python", None, workers, cached)
        b, right = capture(work, root, out, "rust", None, workers, cached)
        report.update(python=a, rust=b)
        if set(left) == set(right) == set(range(len(IDS))):
            order = [e[0] for e in a["states"]["procesar-progress"] if e[1] == "done"]
            assert sorted(order) == list(range(len(IDS)))
            control = out / "control"
            control.mkdir()
            # The replay is single-threaded. Map times by row, never by the
            # completion order of concurrently processed images.
            order = [0, 2, 6, 1, 3, 4, 5, 7]
            instants = [[b["issued"][i][k] for i in order] for k in (0, 1)]
            c, aligned = capture(
                work, root, control, "control", instants, cached=cached
            )
            assert [
                v[0] for v in c["states"]["procesar-progress"] if v[1] == "done"
            ] == order
            report["control"] = c
            for key, source in [("direct", left), ("same_times", aligned)]:
                report[key] = {
                    i: [list(differences(source[i][j], right[i][j])) for j in [0, 1]]
                    for i in source
                }
            print(
                "same times",
                [
                    (i, [len(v) for v in rows])
                    for i, rows in report["same_times"].items()
                ],
                flush=True,
            )
    screens = {}
    for key in ["inicio", "procesar", "reposo", "volver"]:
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
    print("windows", [(k, v["pixels"]) for k, v in screens.items()])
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
    args.add_argument("--workers", type=int, choices=[1, 2], default=1)
    args.add_argument(
        "--preparar-icc",
        action="store_true",
        help="Iniciar con el ICC sRGB ya guardado en cada sesión",
    )
    opts = args.parse_args()
    raise SystemExit(compare(opts.out.resolve(), opts.workers, opts.preparar_icc))
