"""Read an optional camera original through disposable, offscreen sessions."""

import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

from probar import HERE, A, fixture, launch, step


def run(out, old, current):
    launch.HERE = HERE
    os.environ["PATH"] = str(launch.CLI.parent) + os.pathsep + os.environ["PATH"]
    original = HERE.parents[1] / "testdata/raw/batch/AMG_20190709_TRASIEGO_0004.NEF"
    sha = launch.sha(original)
    assert sha == "6fcf5d4079368f7a2ac1c4c9b7638b524bcfe83c8209a2a91d3afed5d12e8cc7"
    out.mkdir(parents=True)
    result = {
        "source": sha,
        "size": original.stat().st_size,
        "cli": launch.sha(launch.CLI),
        "series": {},
    }
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        for kind, probe in (("python", None), ("old", old), ("rust", current)):
            work = Path(tmp) / kind
            root = work / "Ensayo"
            fixture(root, False)
            path = root / "01_ORG" / "Sensor.NEF"
            shutil.copyfile(original, path)
            plan = [
                step("original", photo=path.name),
                step("real", actual=True),
                step("manual", pitch=6.0),
                step("otro", photo=A),
            ]
            (root / ".qa-mtf").write_text(json.dumps(plan), encoding="utf8")
            side = "python" if not probe else "rust"
            if probe:
                launch.PROBE = probe / (
                    "probraw-desktop.exe" if launch.WIN else "probraw-desktop"
                )
                if not (probe / "native").exists():
                    shutil.copytree(launch.CLI.parent / "native", probe / "native")
            dest = work / "capturas"
            dest.mkdir()
            states = launch.launch(work, root, dest, side)
            assert launch.sha(path) == sha == launch.sha(original)
            row = result["series"][kind] = {
                "probe": launch.sha(launch.PROBE) if probe else None,
                "states": {},
            }
            for item in plan:
                label = item["label"]
                v = states[label]
                record = row["states"][label] = {
                    k: v[k]
                    for k in (
                        "source",
                        "value",
                        "origin",
                        "scale",
                        "messages",
                        "pitch",
                        "slider",
                    )
                }
                record["capture"] = launch.sha(dest / (side + "-" + label + ".png"))
                assert not record["messages"]
                print(kind, label, v["source"], v["value"], v["origin"], flush=True)
            (out / "camera.json").write_text(
                json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                encoding="utf8",
                newline="\n",
            )


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 4:
        raise SystemExit("SALIDA CONTROL_ANTERIOR CONTROL_ACTUAL")
    run(*(Path(p).resolve() for p in sys.argv[1:]))
