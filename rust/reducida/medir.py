"""Measure a real thumbnail click in the beta or an instrumented native desktop."""

import argparse
import hashlib
import json
import os
import shutil
import sys
import tempfile
import threading
from pathlib import Path

import numpy as np
import psutil
import tifffile

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
sys.path.insert(0, str(RUST))
from monitor import ejecutar as launch

from probraw.session import create_session

SOURCE = "6fcf5d4079368f7a2ac1c4c9b7638b524bcfe83c8209a2a91d3afed5d12e8cc7"
CAMERA = "A.NEF"
TARGET = "B.tiff"
OPEN = {"label": "primera", "photo": CAMERA}
REAL = {"label": "real", "button": 4}
PLANS = {
    "comparar": [OPEN, {"label": "comparar", "button": 0}],
    "nitidez": [OPEN, {"label": "nitidez", "action": "sharp"}],
    "muestra": [OPEN, {"label": "muestra", "button": 9, "pick": True}],
    "cancelar": [OPEN, {"label": "cancelar", "button": 4, "next": TARGET, "delay": 260}],
    "editar": [
        OPEN,
        {"label": "exposicion", "action": "ev"},
        REAL,
        {"label": "deshacer", "action": "undo"},
        {"label": "rehacer", "action": "redo"},
    ],
    "derivar": [
        OPEN,
        {"label": "reducida", "action": "export"},
        REAL,
        {"label": "completa", "action": "export"},
    ],
    "directa": [{"label": "directa", "photo": CAMERA}],
    "precisa": [OPEN],
    "cache": [OPEN, REAL],

    "abrir": [{"label": "primera", "photo": CAMERA}, {"label": "real", "button": 4}],
    "control": [{"label": "testigo", "photo": TARGET}],
    "antes": [{"label": "antes", "photo": CAMERA, "delay": 95, "next": TARGET}],
    "durante": [{"label": "durante", "photo": CAMERA, "delay": 550, "next": TARGET}],
    "tarde": [{"label": "tarde", "photo": CAMERA, "delay": 1050, "next": TARGET}],
    "triple": [
        {
            "label": "triple",
            "photo": CAMERA,
            "delay": 550,
            "next": TARGET,
            "last": "C.tiff",
        }
    ],
    "volver": [
        {"label": "inicial", "photo": "E.tiff"},
        {"label": "retorno", "photo": CAMERA, "delay": 550, "next": "E.tiff"},
    ],
    "otras": [
        {"label": "tercera", "photo": "C.tiff"},
        {"label": "anterior", "photo": "E.tiff"},
    ],
}
PLANS["sin_sello"] = PLANS["derivar"]
launch.HERE = HERE
launch.PROBE = RUST / "target/qa-navegacion/release" / launch.PROBE.name


def sample_memory(out, plan, done, results):
    proc = psutil.Process()
    cursor = 0
    while cursor < len(plan) and not done.wait(0.03):
        name = plan[cursor]["label"]
        if not (out / (name + "-start")).exists():
            continue
        if (out / (name + "-end")).exists():
            cursor += 1
            continue
        sizes = []
        for sub in proc.children(recursive=True):
            try:
                sizes.append(sub.memory_info().rss)
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue
        if sizes:
            results[name].append((sum(sizes), len(sizes)))


def check_export(item, row, original, signed):
    sys.path.insert(0, str(RUST / "signing"))
    from signing.compare import verify

    proof = Path(str(item) + ".probraw.proof.json")
    report = json.loads(proof.read_bytes())
    assert report["subject"]["output_tiff"]["sha256"] == row["tiff"]
    assert report["subject"]["source_raw"]["sha256"] == SOURCE
    assert report["c2pa"]["embedded"] is signed
    settings = report["process"]["render_settings"]
    assert settings["context"]["entrypoint"] == "gui_single_develop"
    row["render"] = hashlib.sha256(json.dumps(settings, sort_keys=True).encode()).hexdigest()
    row["status"] = report["c2pa"]["status"]["status"]
    env = os.environ.copy()
    env.update(PROBRAW_NATIVE_ONLY="1", PROBRAW_HOME=str(item.parent / ".verify"))
    row["proof"] = verify(launch.CLI, env, ["verify-proof", proof, "--tiff", item, "--raw", original], 0)
    if signed:
        manifest = item.with_suffix(".test-report.json")
        entry = {"output_tiff": str(item), "source_sha256": SOURCE, "output_sha256": row["tiff"]}
        manifest.write_text(json.dumps({"entries": [entry]}), encoding="utf8")
        row["c2pa"] = verify(
            launch.CLI, env, ["verify-c2pa", item, "--raw", original, "--manifest", manifest], 0
        )


def run(dest, side, scenario):
    source = RUST.parent / "testdata/raw/batch/AMG_20190709_TRASIEGO_0004.NEF"
    assert launch.sha(source) == SOURCE
    plan = PLANS[scenario]
    if side == "python" and scenario in {"sin_sello", "derivar", "nitidez", "muestra", "editar", "cache", "precisa"}:
        raise ValueError("Este recorrido necesita el controlador Qt de Rust")
    dest.mkdir(exist_ok=True, parents=True)
    assert str(dest).isascii()
    result = dest / (side + "-" + scenario + ".json")
    assert not result.exists()
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        work = Path(tmp).resolve()
        root = work / "Sesion"
        out = work / "out"
        out.mkdir()
        folder = root / "01_ORG"
        folder.mkdir(parents=True)
        (root / ".qa-monitor").touch()
        create_session(root, name="Navegacion", queue=[], state={})
        if scenario not in {"control", "otras"}:
            shutil.copyfile(source, folder / CAMERA)
            assert launch.sha(folder / CAMERA) == SOURCE
        if scenario in {"precisa", "cache", "sin_sello"}:
            (root / ("." + scenario)).touch()
        if scenario in {"control","antes","durante","tarde","triple","volver","otras","cancelar"}:
            y, x = np.indices((360, 540))
            rgb = (
                np.stack((x + 4 * y, 29 * x - y, x + 13 * y), axis=2) % 150 + 51
            ).astype(np.uint8)
            tifffile.imwrite(folder / TARGET, rgb, photometric="rgb", metadata=None)
            if scenario in {"otras", "triple", "volver"}:
                for i, name in enumerate(("C", "D", "E"), 1):
                    tifffile.imwrite(
                        folder / (name + ".tiff"),
                        np.roll(rgb, 17 * i, axis=0),
                        photometric="rgb",
                        metadata=None,
                    )
        originals = {f.name: launch.sha(f) for f in folder.iterdir()}
        (root / ".escala").write_text(json.dumps(plan), encoding="utf8")
        tracker = {s["label"]: [] for s in plan}
        done = threading.Event()
        worker = threading.Thread(target=sample_memory, args=(out, plan, done, tracker))
        worker.start()
        try:
            observations = launch.launch(work, root, out, side)
            if scenario in {"derivar", "sin_sello"}:
                assert side == "rust"
                for label in ("reducida", "completa"):
                    item = out / (label + ".tiff")
                    with tifffile.TiffFile(item) as tif:
                        page = tif.pages[0]
                        assert page.shape == (5520, 8288, 3)
                        assert page.bitspersample == 16
                        tags = {str(tag.code): hashlib.sha256(
                            tag.value if isinstance(tag.value, bytes) else repr(tag.value).encode()
                        ).hexdigest() for tag in page.tags.values()}
                        pixels = hashlib.sha256(np.ascontiguousarray(page.asarray())).hexdigest()
                        observations[label].update(
                            tiff=launch.sha(item), tiff_size=list(page.shape), pixels=pixels,
                            tags=tags, depth=page.bitspersample,
                        )
                    check_export(item, observations[label], folder / CAMERA, scenario == "derivar")
                    if label == "completa":
                        a, b = observations["reducida"], observations["completa"]
                        changed_tags = [
                            k for k in a["tags"].keys() | b["tags"].keys()
                            if a["tags"].get(k) != b["tags"].get(k)
                        ]
                        print("TIFF", a["tiff"] == b["tiff"], "RGB", a["pixels"] == b["pixels"],
                              "Etiquetas diferentes", changed_tags, a["status"], b["status"],
                              "Receta", a["render"] == b["render"], flush=True)
                        assert a["pixels"] == b["pixels"] and a["render"] == b["render"]
                        if scenario == "sin_sello":
                            assert a["tiff"] == b["tiff"]
        finally:
            done.set()
            worker.join()
        assert observations.keys() == tracker.keys()
        assert all(launch.sha(folder / f) == digest for f, digest in originals.items())
        assert launch.sha(source) == SOURCE
        proof = {
            "originals": originals,
            "plan": plan,
            "side": side,
            "states": observations,
        }
        if side == "rust":
            proof.update(
                probe=launch.sha(launch.PROBE),
                desktop=launch.sha(Path(os.environ["PROBRAW_NATIVE_GUI"])),
                cli=launch.sha(launch.CLI),
            )
        for name, obs in observations.items():
            samples = tracker[name]
            obs.update(
                samples=len(samples),
                rss_peak=max((s[0] for s in samples), default=None),
                processes=max((s[1] for s in samples), default=0),
            )
            print(
                side,
                name,
                obs["photo"],
                obs["image"],
                obs["ready"],
                obs["disabled"],
                obs.get("enabled"),
                obs["rss_peak"],
                obs["rgb"][:9],
                flush=True,
            )
        with result.open("x", encoding="utf8", newline="\n") as f:
            json.dump(proof, f, ensure_ascii=False, indent=2)
            f.write("\n")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Sin -O")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("side", choices=("python", "rust"))
    parser.add_argument("cases", nargs="+", choices=PLANS)
    args = parser.parse_args()
    for name in args.cases:
        run(args.out.resolve(), args.side, name)
