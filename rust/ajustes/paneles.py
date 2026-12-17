"""Replay the three saved-profile panels in the same disposable session."""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path

import tifffile
from PIL import Image, ImageChops

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from aplicar import acciones as api

launch = api.ejecutar
launch.HERE = HERE
sha = launch.sha
A = "01_Muestra.dng"
B = "01_Otra.dng"
PANELS = [
    ("luz", 1, "Luz y color"),
    ("radio", 2, "Óptica 85"),
    ("raw", 3, "RAW de sesión"),
]
PLAN = [("origen", 1, -1, A)]
for tag, tab, title in PANELS:
    PLAN.extend([("guardar-" + tag, tab, 0, title), ("copiar-" + tag, tab, 3, "")])
PLAN.append(("destino", 1, -1, B))
for tag, tab, title in PANELS:
    PLAN.append(("pegar-" + tag, tab, 4, ""))
for tag, tab, title in PANELS:
    PLAN.extend(
        [
            ("elegir-" + tag, tab, -2, "1"),
            ("activar-" + tag, tab, 1, ""),
            ("asignar-" + tag, tab, 2, A),
        ]
    )
PLAN.extend([("volver", 2, -1, A), ("exportar", 3, -3, ""), ("cola", 3, -4, "")])
DOCS = ["session.json", A + ".probraw.json", B + ".probraw.json"]


def fixture(root):
    original = api.fixture(root, True)
    project = root / "00_configuraciones/session.json"
    baseline = json.loads(project.read_bytes())
    baseline["metadata"]["created_at"] = baseline["metadata"]["updated_at"] = (
        "2026-03-19T13:04:05+00:00"
    )
    api.write_json(project, baseline)
    source = root / "01_ORG" / A
    target = root / "01_ORG" / B
    api.make_dng(target, clipped=True)
    os.utime(target, ns=(1797336000000000000,) * 2)
    assert sha(source) != sha(target)
    original[target] = sha(target)
    side = source.with_name(A + ".probraw.json")
    doc = json.loads(side.read_bytes())
    doc["recipe"]["false_color_suppression_steps"] = 1
    api.write_json(side, doc)
    second = api.write_raw_sidecar(
        target,
        recipe=api.recipe("prophoto_rgb", -0.25),
        session_name="Aplicación directa",
        session_root=root,
        detail_adjustments={"radius": 9},
        render_adjustments={"brightness_ev": 0.5},
    )
    doc = json.loads(second.read_bytes())
    doc["created_at"] = doc["updated_at"] = "2026-03-19T13:04:05+00:00"
    doc["mtf_analysis"] = {"value": 42}
    api.write_json(second, doc)
    api.write_json(root / ".qa-ajustes", PLAN)
    return original


def capture(work, out, side, replay=None):
    root = work / "Ensayo"
    original = fixture(root)
    times = None
    issued = {}
    rendered = {}
    if replay:
        table, times = replay
        api.write_json(root / ".qa-clock", table)
    start = datetime.now(UTC).replace(microsecond=0)
    states = launch.launch(work, root, out, side, times=times)
    end = datetime.now(UTC).replace(microsecond=0)
    assert original == {p: sha(p) for p in original}
    assert (root / "02_DRV/01_Muestra.tiff").read_bytes() == b"preserve"
    assert set(states) == {r[0] for r in PLAN}
    files = {}
    details = {}
    for proof in (root / "02_DRV").glob("*.tiff.probraw.proof.json"):
        proof_data = json.loads(proof.read_bytes())
        src = root / "01_ORG" / proof_data["subject"]["source_raw"]["basename"]
        tiff = proof.parent / proof_data["subject"]["output_tiff"]["basename"]
        assert src in original and tiff.exists()
        issued[tiff.name] = proof_data["generated_at_utc"]
        raw_doc = json.loads((src.parent / (src.name + ".probraw.json")).read_bytes())
        assert raw_doc["mtf_analysis"]["value"] == (17 if src.name == A else 42)
        assert raw_doc["source"]["sha256"] == original[src]
        assert len(raw_doc["outputs"]) == 1
        rendered[src.name] = raw_doc["outputs"][0]["rendered_at"]
        result = subprocess.run(
            [launch.CLI, "verify-proof", proof, "--tiff", tiff, "--raw", src],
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
        assert not result.returncode, (side, result.stderr[-220:])
        with tifffile.TiffFile(tiff) as tf:
            page = tf.pages[0]
            details[tiff.name] = {
                "source": src.name,
                "tiff": sha(tiff),
                "samples": hashlib.sha256(page.asarray().tobytes()).hexdigest(),
                "shape": list(page.shape),
                "icc": hashlib.sha256(page.tags[34675].value).hexdigest(),
                "verified": True,
            }
    for path in [
        *(root / "00_configuraciones/adjustment_profiles").rglob("*"),
        *(root / "02_DRV").glob("*"),
        *(root / "01_ORG").glob("*.probraw.json"),
        root / "00_configuraciones/session.json",
    ]:
        if path.is_file():
            key = path.relative_to(root).as_posix()
            files[key] = sha(path)
            if path.suffix in {".json", ".yml"}:
                dest = out / (side + "-files") / key
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(path, dest)
    for row in states.values():
        raw = row["report"]
        row["report_hash"] = hashlib.sha256(raw.encode()).hexdigest()
        if raw:
            row["report"] = json.loads(raw)
    assert len(issued) == len(rendered) == 2
    if not replay:
        assert all(
            start <= datetime.fromisoformat(t) <= end
            for t in [*issued.values(), *rendered.values()]
        )
    root.rename(work / ("run-" + ("control" if replay else side)))
    print(side, len(files), list(details), flush=True)
    return {
        "files": files,
        "results": details,
        "issued": issued,
        "rendered": rendered,
        "states": launch.clean(states, work),
        "originals": {k.name: v for k, v in original.items()},
    }


def snapshot(out, side, label, name):
    return json.loads((out / f"{side}-{label}-{name}").read_bytes())


def clocks(out, result):
    # The direct comparison has already run. Supply only the recorded instants
    # to a third, independent session, in the order of the single worker.
    table = {}
    for label, _, action, _ in PLAN:
        session_doc = snapshot(out, "rust", label, "session.json")
        entry = {"session": session_doc["metadata"]["updated_at"]}
        if action == 0:
            category = {
                "guardar-luz": "color_contrast",
                "guardar-radio": "detail",
                "guardar-raw": "raw_export",
            }[label]
            profile = session_doc["state"][category + "_profiles"][0]
            entry["profile"] = profile["created_at"]
        if action in (1, 2, 4, -2):
            targets = (A, B) if action == 2 else (B,)
            entry["edits"] = [
                snapshot(out, "rust", label, path + ".probraw.json")["updated_at"]
                for path in targets
            ]
        table[label] = entry
    rows = result["states"]["exportar"]["report"]["outputs"]
    assert result["states"]["exportar"]["report"]["workers"] == 1
    times = [
        [result["issued"][Path(row["output"]).name] for row in rows],
        [result["rendered"][Path(row["source"]).name] for row in rows],
    ]
    return table, times


def file_differences(out, a, b, control=False):
    diffs = {}
    base = out / "control" if control else out
    for name in sorted(a["files"].keys() | b["files"].keys()):
        if a["files"].get(name) == b["files"].get(name):
            continue
        paths = [base / "python-files" / name, out / "rust-files" / name]
        diffs[name] = (
            list(api.differences(*(json.loads(p.read_bytes()) for p in paths)))
            if name.endswith(".json") and all(p.is_file() for p in paths)
            else ["<bytes>"]
        )
    return diffs


def stages(out, control=False):
    table = {}
    base = out / "control" if control else out
    for label, *_ in PLAN:
        row = table[label] = {}
        for name in DOCS:
            left = base / f"python-{label}-{name}"
            right = out / f"rust-{label}-{name}"
            a, b = [json.loads(p.read_bytes()) for p in (left, right)]
            row[name] = {
                "python": sha(left),
                "rust": sha(right),
                "diff": list(api.differences(a, b)),
            }
    return table


def compare(out):
    out.mkdir(parents=True)
    report = {"cli": sha(launch.CLI), "probe": sha(launch.PROBE)}
    with tempfile.TemporaryDirectory(dir=out.parent, prefix="panel-") as tmp:
        work = Path(tmp).resolve()
        api.ensure_local_proof_identity(base_dir=work / "identity")
        for side in ["python", "rust"]:
            report[side] = capture(work, out, side)
        control = out / "control"
        control.mkdir()
        report["control"] = capture(
            work, control, "python", clocks(out, report["rust"])
        )
    a, b = report["python"], report["rust"]
    screens = {}
    for label, *_ in PLAN:
        paths = [out / (s + "-" + label + ".png") for s in ["python", "rust"]]
        with Image.open(paths[0]) as p, Image.open(paths[1]) as r:
            assert p.size == r.size
            channels = ImageChops.difference(p.convert("RGB"), r.convert("RGB")).split()
            rgb = ImageChops.lighter(channels[0], ImageChops.lighter(*channels[1:]))
            screens[label] = {
                "python": sha(paths[0]),
                "rust": sha(paths[1]),
                "dimensions": [list(p.size), list(r.size)],
                "pixels": sum(rgb.histogram()[1:]),
                "bounds": rgb.getbbox(),
            }
    report["screens"] = screens
    report["states_diff"] = list(api.differences(a["states"], b["states"]))
    report["direct"] = file_differences(out, a, b)
    report["same_times"] = file_differences(out, report["control"], b, True)
    report["stages"] = stages(out)
    report["replay_stages"] = stages(out, True)
    print(
        "control",
        len(report["same_times"]),
        report["control"]["states"] == b["states"],
        flush=True,
    )
    with (out / "report.json").open("x", encoding="utf-8", newline="\n") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(
        "screens",
        sum(row["pixels"] == 0 for row in screens.values()),
        len(screens),
        "TIFF",
        a["results"] == b["results"],
        "states",
        len(report["states_diff"]),
        "files",
        len(report["direct"]),
    )
    return int(
        a != b
        or report["control"] != b
        or bool(report["states_diff"])
        or any(row["pixels"] for row in screens.values())
    )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O")
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("out", type=Path)
    raise SystemExit(compare(args.parse_args().out.resolve()))
