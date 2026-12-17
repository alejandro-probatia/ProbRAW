"""Record actual disk writes separately from the Qt dialogs and both event logs."""

import argparse
import hashlib
import json
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from recuperacion.auditar import compare


def digest(data):
    return hashlib.sha256(data).hexdigest()


def written(file):
    if not file.exists():
        return None
    data = file.read_bytes()
    item = {"bytes": digest(data)}
    if data.startswith(b"\x89PNG"):
        with Image.open(file) as im:
            assert im.format == "PNG"
            rgb = im.convert("RGB")
            item["rgb"] = [*rgb.size, digest(rgb.tobytes())]
            ok, png = cv2.imencode(".png", np.asarray(rgb)[:, :, ::-1])
            assert ok
            item["opencv"] = digest(png.tobytes())
    return item


def audit(folder):
    result = json.loads((folder / "ensayo.json").read_bytes())
    # Only the disposable fixtures, not a local user's history, are in scope.
    result["windows"] = {}
    for step in result["plan"]:
        label = step["label"]
        result["windows"][label] = compare(folder, label + ".png")
        for side in ("python", "rust"):
            state = result[side]["states"][label]
            for field in ("log", "monitor"):
                state[field] = [
                    line
                    for line in state[field].splitlines()
                    if "Vista previa guardada" in line
                ]
            if "via" not in step:
                continue
            for kind in ("selected", "actual"):
                state[kind] = written(folder / f"{side}-{label}-{kind}.bin")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument(
        "--previous",
        type=Path,
        help="Directory containing base-* runs of the preceding version",
    )
    args = parser.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)
    for name in ("dialogo", "edicion", "destino", "rapida"):
        obj = {"current": audit(args.folder / ("caso-" + name))}
        if name != "rapida" and args.previous:
            obj["previous"] = audit(args.previous / ("base-" + name))
        if name in ("rapida", "edicion") and args.previous:
            obj["before_zoom"] = audit(args.previous / ("escala-" + name))
        text = json.dumps(obj, ensure_ascii=False, indent=2) + "\n"
        assert not any(
            token in text
            for token in (
                "Users\\",
                "/home/",
                "REPOSITORIOS",
                "AppData",
                "/mnt/",
                "/tmp/",
            )
        )
        (args.out / (name + ".json")).write_text(text, encoding="utf-8", newline="\n")
        print(name, len(obj["current"]["windows"]), "pares de ventanas")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O")
    main()
