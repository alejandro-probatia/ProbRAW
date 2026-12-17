"""Measure a private TIFF or a copy of the reference NEF, then reopen in a new process."""

import json
import os
import shutil
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import tifffile

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
sys.path.insert(0, str(RUST))
from monitor import ejecutar as launch
from panel_mtf.probar import fixture

NEF = RUST.parent / "testdata/raw/batch/AMG_20190709_TRASIEGO_0004.NEF"
HASH = "6fcf5d4079368f7a2ac1c4c9b7638b524bcfe83c8209a2a91d3afed5d12e8cc7"


def chips():
    y, x = np.indices((480, 720), dtype=np.int64)
    plane = np.stack(
        (
            (7000 + 273 * x + 171 * y) % 61000,
            (9000 + 91 * x + 57 * y) % 54000,
            (32000 + 3 * x + 11 * y) % 58000,
        ),
        axis=-1,
    )
    plane[126:135, 156:165] = (52119, 32333, 3175)
    plane[420, 600] = (12500, 11844, 28513)
    return plane.astype(np.uint16)


def sheet(rows):
    result = []
    for row in rows:
        entry = {
            k: v
            for k, v in row.items()
            if k not in ("source_path", "source_profile", "monitor_profile")
        }
        path = Path(row.get("source_profile") or "")
        if path.is_file():
            entry["icc_sha256"] = launch.sha(path)
        result.append(entry)
    return result


def run(out, kind, probe=None):
    assert kind in ("tiff", "nef")
    launch.HERE = HERE
    out = out.resolve()
    out.mkdir(parents=True)
    if probe:
        probe = probe.resolve(strict=True)
        launch.PROBE = probe / launch.PROBE.name
        if not (probe / "native").exists():
            shutil.copytree(launch.CLI.parent / "native", probe / "native")
        os.environ["PATH"] = str(launch.CLI.parent) + os.pathsep + os.environ["PATH"]
    side = "rust" if probe else "python"
    with TemporaryDirectory(dir=out.parent) as tmp:
        base = Path(tmp).resolve()
        root = base / "Ensayo"
        fixture(root, True)
        (root / ".lab").touch()
        org = root / "01_ORG"
        photo = org / ("Color.NEF" if kind == "nef" else "Borde.tiff")
        if kind == "tiff":
            tifffile.imwrite(photo, chips(), photometric="rgb", metadata=None)
        else:
            assert launch.sha(NEF) == HASH
            shutil.copyfile(NEF, photo)
        sources = {f: launch.sha(f) for f in org.iterdir() if f.is_file()}
        meta = {"input": sources[photo], "states": {}, "saved": {}}
        if probe:
            meta.update(
                probe=launch.sha(launch.PROBE),
                desktop=launch.sha(Path(os.environ["PROBRAW_NATIVE_GUI"])),
                cli=launch.sha(launch.CLI),
            )
        for stage in ["edit", "cold"]:
            stage_out = out / stage
            stage_out.mkdir()
            work = base / stage
            work.mkdir()
            if stage == "cold":
                (stage_out / ".reabrir").touch()
            states = launch.launch(work, root, stage_out, side)
            for key, value in states.items():
                assert key not in meta["states"]
                value["rows"] = sheet(value["rows"])
                meta["states"][key] = value
            assert all(launch.sha(f) == h for f, h in sources.items())
            path = photo.with_name(photo.name + ".probraw.json")
            doc = json.loads(path.read_bytes())
            data = doc["color_samples"]
            meta["saved"][stage] = {
                "schema": data["schema"],
                "sha256": launch.sha(path),
                "source": doc.get("source", {}).get("sha256"),
                "reference": data["group_reference"],
                "rows": sheet(data["samples"]),
            }
            print(stage, {k: v["markers"] for k, v in states.items()}, flush=True)
        if kind == "nef":
            assert launch.sha(NEF) == HASH
        (out / "resultado.json").write_text(
            json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
        )


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) not in (3, 4):
        raise SystemExit("SALIDA tiff|nef [SONDA]")
    run(
        Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3]) if len(sys.argv) > 3 else None
    )
