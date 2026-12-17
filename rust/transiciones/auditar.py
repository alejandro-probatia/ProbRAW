"""Audit the image contents, the actual native zoom and the two whole windows."""

import argparse
import hashlib
import json
import sys
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from recuperacion.auditar import audit, compare

MODES = {
    1: "limpias",
    2: "sesion",
    3: "ajustes",
    4: "zoom",
    5: "grande",
    6: "detalle",
    7: "raster",
}


def read(path):
    return json.loads(path.read_bytes())


def verify_pixels(path, summary):
    with Image.open(path) as image:
        assert image.size == tuple(summary[:2])
        assert hashlib.sha256(image.convert("RGB").tobytes()).hexdigest() == summary[2]


def measure(folder):
    result = audit(folder)
    for index, plan in enumerate(result["run"]["plan"]):
        phase = folder / str(index)
        pair = {side: read(phase / (side + ".json")) for side in ("python", "rust")}
        for label, _, _ in plan:
            item = result["steps"][label]
            if not pair["python"][label]["rgb"][0]:
                assert not pair["rust"][label]["rgb"][0]
                continue
            for side, data in pair.items():
                state = data[label]
                for tag in ("view", "rgb"):
                    verify_pixels(phase / f"{side}-{label}-{tag}.png", state[tag])
                summary = {
                    key: state[key]
                    for key in (
                        "rgb",
                        "view",
                        "draw",
                        "zoom",
                        "scale",
                        "duration",
                        "histogram",
                        "backup",
                    )
                    if key in state
                }
                if side == "python":
                    summary["input"] = state["input"][1::-1]
                else:
                    summary["input"] = state["sourceSize"]
                item[side] = summary
            item["viewport"] = compare(phase, label + "-view.png")
            item["rgb"] = compare(phase, label + "-rgb.png")
            assert (item["viewport"].get("different") == 0) == (
                item["python"]["view"] == item["rust"]["view"]
            )
            assert (item["rgb"].get("different") == 0) == (
                item["python"]["rgb"] == item["rust"]["rgb"]
            )
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument(
        "--solo-actual",
        action="store_true",
        help="Analizar los siete recorridos sin la versión anterior",
    )
    opts = parser.parse_args()
    opts.out.mkdir(exist_ok=True, parents=True)
    for i, name in MODES.items():
        for prefix, kind in [("base", "antes-"), ("caso", "")]:
            if (i < 4 or opts.solo_actual) and prefix == "base":
                continue
            print(name, prefix, flush=True)
            out = measure(opts.folder / f"{prefix}{i}")
            (opts.out / f"{kind}{name}.json").write_text(
                json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
            )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar Python sin -O")
    main()
