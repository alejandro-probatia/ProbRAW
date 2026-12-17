"""Compare the two native exports with each of the two packaged profiles."""

import json
import sys
from pathlib import Path

import numpy as np
import registrar
import tifffile


def compare(windows, linux, cross_win, cross_linux, stages_win, stages_linux, output):
    results = {}
    for name in registrar.EXPORTS:
        scenes = {}
        data = {}
        for label, path in (
            ("windows", windows),
            ("linux", linux),
            ("windows_ubuntu", cross_win),
            ("linux_windows", cross_linux),
        ):
            p = path / (name + ".tiff")
            proof = registrar.read(path / (p.name + ".probraw.proof.json"))["process"]
            with tifffile.TiffFile(p) as t:
                a = t.pages[0].asarray()
                digest = registrar.sha(t.pages[0].tags[34675].value)
            assert a.shape == (480, 720, 3) and a.dtype == np.uint16
            assert digest == proof["icc_profile_sha256"]
            data[label] = {
                "tiff": registrar.file(p),
                "pixels": registrar.sha(a.tobytes()),
                "icc": digest,
                "recipe": proof["recipe_sha256"],
            }
            scenes[label] = a.astype(np.int32)

        def delta(x, y, scenes=scenes):
            d = np.abs(scenes[x] - scenes[y])
            return {
                "pixels": int(np.count_nonzero(d.any(axis=2))),
                "max": d.max(axis=(0, 1)).tolist(),
                "sum": int(d.sum()),
            }

        for label, root in (("w", stages_win), ("l", stages_linux)):
            record = registrar.read(root / "etapas.json")["scenes"][name]
            for stage, file, ref in (
                ("sensor", "camera", "camera"),
                ("lineal", "out", "image"),
            ):
                path = root / name / "lineal" / (file + ".tiff")
                assert record["lineal"][ref]["file"] == registrar.file(path)
                scenes[label + stage] = tifffile.imread(path).astype(np.int32)

        results[name] = {
            "data": data,
            "comparisons": {
                "sensor": delta("wsensor", "lsensor"),
                "linear": delta("wlineal", "llineal"),
                "default": delta("windows", "linux"),
                "both_windows": delta("windows", "linux_windows"),
                "both_linux": delta("windows_ubuntu", "linux"),
                "windows_local": delta("windows", "windows_ubuntu"),
                "linux_local": delta("linux", "linux_windows"),
            },
        }
        print(name, results[name]["comparisons"]["default"], flush=True)
    with output.open("x", encoding="utf8", newline="\n") as f:
        json.dump(results, f, indent=2)
        f.write("\n")


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 8:
        raise SystemExit(
            "WIN LINUX WIN_CON_ICC_LINUX LINUX_CON_ICC_WIN ETAPAS_W ETAPAS_L SALIDA"
        )
    compare(*(Path(p).resolve() for p in sys.argv[1:]))
