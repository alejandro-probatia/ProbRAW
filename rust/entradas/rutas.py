"""Read identical RAW bytes with different file names in a private folder."""

import argparse
import os
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from entradas.diferencial import CAMERA, ROOT, execute, fingerprint, put


def exercise(cli, exif, out):
    out.mkdir(parents=True)
    records = {
        "cli": fingerprint(cli),
        "exif": fingerprint(exif),
        "input": fingerprint(ROOT / CAMERA),
        "cases": [],
    }
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        base = Path(tmp).resolve()
        work = base / "case"
        work.mkdir()
        (base / "bin").mkdir()
        shutil.copyfile(ROOT / "testdata/recipes/scientific_recipe.yml", work / "r.yml")
        baseline = fingerprint(work / "r.yml")
        path = work / "camera.NEF"
        shutil.copyfile(ROOT / CAMERA, path)
        env = {
            k: v
            for k, v in os.environ.items()
            if not k.startswith(
                ("PROBRAW_", "ICC_", "PYTHON", "RUST_ANYTHING_", "NEXORAW_")
            )
        }
        env.update(
            QT_QPA_PLATFORM="offscreen",
            PROBRAW_NATIVE_ONLY="1",
            ICC_DETERMINISTIC="1",
            PATH=str(base / "bin"),
            PROBRAW_HOME=str(base / "home"),
            PROBRAW_SETTINGS_DIR=str(base / "settings"),
            PROBRAW_ARGYLL_CACHE_DIR=str(base / "cache"),
        )
        for i, (name, with_tags) in enumerate(
            [("camera.NEF", True), ("cámara ñ.NEF", True), ("camera.NEF", False)]
        ):
            if name != path.name:
                path = path.rename(work / name)
            if with_tags:
                env["PROBRAW_TOOL_DIR"] = str(exif.parent)
            else:
                env.pop("PROBRAW_TOOL_DIR", None)
            assert not any(
                shutil.which(x, path=env["PATH"]) for x in ("python", "python3")
            )
            args = ["develop", name, "--recipe", "r.yml", "--out", "out.tiff"]
            row = {"args": args, "with_exif": with_tags}
            for side, binary in (("python", None), ("rust", cli)):
                dest = base / (str(i) + side)
                row[side] = execute(binary, work, env, args, dest)
                assert (
                    fingerprint(path) == records["input"]
                    and fingerprint(work / "r.yml") == baseline
                )
                record = row[side]
                if record["exit"] == 0:
                    assert set(record["files"]) == {"out.tiff"}
                    import json

                    report = json.loads((dest / "stdout").read_bytes())
                    raw = report["develop"]["raw_metadata"]
                    assert (
                        raw["source_file"] == name
                        and raw["input_sha256"] == records["input"]
                    )
                    row[side]["has_dimensions"] = raw["dimensions"] is not None
                else:
                    assert not record["files"]
                    row[side]["error"] = (
                        (dest / "stderr").read_text(encoding="utf-8").strip()[:160]
                    )
                print(
                    i,
                    side,
                    record["exit"],
                    record["files"].get("out.tiff", "")[:12],
                    row[side].get("error", ""),
                    flush=True,
                )
            row["equal"] = row["python"] == row["rust"]
            records["cases"].append(row)
        records["originals"] = True
    assert fingerprint(ROOT / CAMERA) == records["input"]
    put(out / "result.json", records)
    return int(any(not row["equal"] for row in records["cases"]))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--exiftool", type=Path, required=True)
    opts = parser.parse_args()
    raise SystemExit(
        exercise(
            opts.binary.resolve(strict=True),
            opts.exiftool.resolve(strict=True),
            opts.out.resolve(),
        )
    )
