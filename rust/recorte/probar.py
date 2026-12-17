"""Recorre la edición de un DNG y verifica la salida en procesos independientes."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import tifffile
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from aplicar import acciones
from monitor import ejecutar as launch

CASES = {
    "interior": ([480, 320, 660, 416], [492, 332, 644, 397]),
    "frontera": ([70, 70, 480, 350], [305, 256, 126, 123]),
    "nivel": ([70, 70, 480, 350], [110, 110, 410, 320]),
    "vertical": ([70, 70, 480, 350], [110, 110, 410, 320]),
}


def steps(case, beta):
    first, last = CASES[case]
    planar = case in ("interior", "frontera")
    yield {"key": "base", "op": "click", "id": 4, "capture": True}
    yield {"key": "entera", "op": "export"}
    yield {"key": "primero", "op": "crop", "points": first, "capture": True}
    yield {"key": "segundo", "op": "crop", "points": last, "capture": True}
    yield {"key": "deshacer", "op": "undo"}
    yield {"key": "rehacer", "op": "redo"}
    yield {"key": "salida", "op": "export"}
    yield {"key": "reset", "op": "click", "id": 4}
    if planar:
        yield {"key": "derecha", "op": "click", "id": 7, "capture": True}
    elif case == "nivel":
        yield {"key": "derecha", "op": "level", "points": [170, 180, 350, 210]}
    else:
        yield {"key": "derecha", "op": "vertical", "points": [245, 140, 275, 290]}
    yield {"key": "giro", "op": "export"}
    yield {"key": "encaje", "op": "click", "id": 5}
    if not beta:
        yield {"key": "control", "op": "control"}
        yield {"key": "retorno", "op": "return"}


def again(case):
    yield {"key": "nueva", "op": "state"}
    yield {
        "key": "real",
        "op": "click",
        "id": 4,
        "capture": case in ("interior", "frontera"),
    }
    yield {"key": "repetida", "op": "export"}
    if case in ("interior", "frontera"):
        for i, label in enumerate(("media", "izquierda", "cero"), 1):
            yield {"key": "vista" + str(i), "op": "click", "id": 7}
            yield {"key": label, "op": "export"}
    yield {"key": "tiff", "op": "reopen", "file": "01_Muestra_v005.tiff"}


def read(p):
    return json.loads(p.read_bytes())


def save(p, data):
    p.write_text(
        json.dumps(data, indent=2, ensure_ascii=False) + "\n", "utf8", newline="\n"
    )


def pix(a):
    return sha256(a.tobytes()).hexdigest()


def artifact(item, work, root, dest, side):
    src = root / "01_ORG/01_Muestra.dng"
    image = Path(item["output"])
    proof = Path(item["proof"])
    assert (
        image.parent == root / "02_DRV"
        and proof.parent == image.parent
        and Path(item["source"]) == src
    )
    check = subprocess.run(
        [launch.CLI, "verify-proof", proof, "--tiff", image, "--raw", src],
        check=False,
        cwd=work,
        env={
            **os.environ,
            "PROBRAW_NATIVE_ONLY": "1",
            "PROBRAW_HOME": str(work / side / ".probraw"),
        },
        capture_output=True,
        timeout=45,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    assert check.returncode == 0, (image.name, check.stderr[-210:])
    doc = read(proof)
    subject = doc["subject"]
    assert subject["source_raw"]["sha256"] == launch.sha(src)
    assert subject["output_tiff"]["sha256"] == launch.sha(image)
    settings = doc["process"]["render_settings"]
    geom = settings["render_adjustments"].get("geometry")
    with tifffile.TiffFile(image) as f:
        page = f.pages[0]
        array = page.asarray()
        assert array.dtype == np.uint16 and array.shape[-1] == 3
        icc = sha256(page.tags[34675].value).hexdigest()
    for file in (image, proof):
        shutil.copyfile(file, dest / file.name)
    return {
        "file": image.name,
        "proof": launch.sha(proof),
        "exit": check.returncode,
        "tiff": launch.sha(image),
        "icc": icc,
        "shape": list(array.shape),
        "pixels": pix(array),
        "geometry": geom,
    }


def evaluate(case, states, dest, outputs):
    x0, y0, x1, y1 = CASES[case][1]
    x0, x1 = sorted((x0, x1))
    y0, y1 = sorted((y0, y1))
    first = tifffile.imread(dest / outputs["entera"]["file"])
    selection = first[y0:y1, x0:x1].copy()
    turns = {
        "salida": 0,
        "giro": -1,
        "repetida": -1,
        "media": 2,
        "izquierda": 1,
        "cero": 0,
    }
    for key, record in outputs.items():
        if key == "entera" or (case in ("nivel", "vertical") and key != "salida"):
            continue
        expected = np.rot90(selection, turns[key])
        current = tifffile.imread(dest / record["file"])
        same_size = expected.shape == current.shape
        record["expected"] = pix(expected)
        record["different"] = (
            int(np.any(current != expected, axis=2).sum()) if same_size else None
        )
        record["black_borders"] = [
            bool(not np.any(row))
            for row in (current[0], current[-1], current[:, 0], current[:, -1])
        ]
    for key in ("segundo", "derecha", "real"):
        path = dest / (key + "-viewer.png")
        if path.is_file():
            source = np.asarray(Image.open(dest / (key + "-source.png")).convert("RGB"))
            target = np.asarray(Image.open(path).convert("RGB"))
            expected = np.rot90(source[y0:y1, x0:x1], 0 if key == "segundo" else -1)
            states[key]["view"] = {
                "pixels": pix(target),
                "reference": pix(expected),
                "size": list(target.shape[:2]),
            }


def run(dest, case, level, probe, profiles):
    beta = probe is None
    side = "python" if beta else "rust"
    assert not beta or case in ("interior", "frontera")
    dest.mkdir(parents=True)
    launch.HERE = HERE
    if probe:
        launch.PROBE = probe / launch.PROBE.name
        os.environ["PATH"] = str(launch.CLI.parent) + os.pathsep + os.environ["PATH"]

    def scaled(cmd, **kwargs):
        env = kwargs["env"]
        assert env["QT_QPA_PLATFORM"] == "offscreen"
        env["QT_SCALE_FACTOR"] = str(level / 100)
        if profiles is not None:
            env["PROBRAW_STANDARD_ICC_DIR"] = str(profiles)
        return subprocess.run(cmd, check=kwargs.pop("check"), **kwargs)

    launch.subprocess = SimpleNamespace(
        run=scaled, CREATE_NO_WINDOW=getattr(subprocess, "CREATE_NO_WINDOW", 0)
    )
    temp = Path("tmp") if os.name == "nt" else Path("/dev/shm")
    with tempfile.TemporaryDirectory(dir=temp, prefix="qa-rec-") as td:
        work = Path(td).resolve()
        root = work / "Ensayo"
        acciones.ensure_local_proof_identity(base_dir=work / "identity")
        originals = acciones.fixture(root, True)
        report = {
            "case": case,
            "scale": level,
            "originals": {
                p.relative_to(root).as_posix(): h for p, h in originals.items()
            },
            "side": side,
            "cli": launch.sha(launch.CLI),
        }
        if profiles is not None:
            report["specified_icc"] = launch.sha(profiles / "ProPhoto.icm")
        if probe:
            report.update(
                probe=launch.sha(launch.PROBE),
                desktop=launch.sha(Path(os.environ["PROBRAW_NATIVE_GUI"])),
            )
        outputs = {}
        states = {}
        edits = []
        for phase in range(1 if beta else 2):
            path = dest if not phase else dest / "otra"
            if phase:
                path.mkdir()
            plan = list(again(case) if phase else steps(case, beta))
            save(root / ".recortes", plan)
            data = launch.launch(work, root, path, side, resume=bool(phase))
            assert all(launch.sha(p) == h for p, h in originals.items())
            assert (root / "02_DRV/01_Muestra.tiff").read_bytes() == b"preserve"
            if phase:
                for p in path.glob("real-*.png"):
                    shutil.copyfile(p, dest / p.name)
            for step in plan:
                label = step["key"]
                st = data[label]
                if step["op"] == "export":
                    raw = st.pop("report")
                    event = json.loads(raw)
                    assert len(event["outputs"]) == 1 and not event["errors"], event[
                        "errors"
                    ]
                    outputs[label] = artifact(
                        event["outputs"][0], work, root, dest, side
                    )
                    st["report_sha256"] = sha256(raw.encode()).hexdigest()
                    st["report"] = launch.clean(event, work)
                states[label] = launch.clean(st, work)
            sidecar = root / "01_ORG/01_Muestra.dng.probraw.json"
            shutil.copyfile(sidecar, path / "foto.json")
            current = read(sidecar)
            edits.append(
                {
                    "geometry": current["render_adjustments"].get("geometry"),
                    "files": [Path(it["tiff_path"]).name for it in current["outputs"]],
                    "status": current["status"],
                    "sha": launch.sha(sidecar),
                }
            )
        evaluate(case, states, dest, outputs)
        report.update(states=states, edits=edits, outputs=outputs)
        save(dest / "resultado.json", report)
        print(
            case,
            level,
            side,
            [(name, o["shape"][:2], o.get("different")) for name, o in outputs.items()],
            flush=True,
        )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O.")
    p = ArgumentParser()
    p.add_argument("dest", type=Path)
    p.add_argument("case", choices=list(CASES))
    p.add_argument("percent", type=int, choices=[100, 125, 150, 175, 200])
    p.add_argument("probe", type=Path, nargs="?")
    p.add_argument(
        "--profiles", type=Path, help="Directorio de control que contiene ProPhoto.icm"
    )
    args = p.parse_args()
    run(
        args.dest.resolve(),
        args.case,
        args.percent,
        args.probe.resolve(strict=True) if args.probe else None,
        args.profiles.resolve(strict=True) if args.profiles else None,
    )
