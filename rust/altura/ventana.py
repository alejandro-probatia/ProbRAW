"""Record the requested height separately from the beta's effective window size."""

import hashlib
import json
import subprocess
import sys
from pathlib import Path

from PIL import Image

RUST = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RUST / "desktop/tests"))
import layout

paired = layout.compare


def compare(folder, demo, env, dimensions, rects, planes):
    with Image.open(folder / "python0.png") as ref:
        same_size = f"{ref.width}x{ref.height}"
    if dimensions != same_size:
        # Run in the same disposable session with the same Qt environment.
        small = folder / "compact"
        small.mkdir()
        run = subprocess.run(
            [
                str(layout.EXE.resolve()),
                "--check-layout-offscreen",
                str(demo),
                dimensions,
                str(small),
            ],
            cwd=small,
            env=env,
            check=False,
            capture_output=True,
            timeout=120,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        if run.returncode:
            raise RuntimeError((run.returncode, run.stderr[-600:]))
        size = list(map(int, dimensions.split("x")))
        native = json.loads((small / "native.json").read_bytes())
        assert native.keys() == rects.keys()
        result = {
            "requested": dimensions,
            "reference": same_size,
            "native": native,
            "images": {},
            "signals": {},
        }
        for key in ("0", "1", "2", "3", "5", "6", "7"):
            file = small / f"native{key}.png"
            with Image.open(file) as got:
                assert list(got.size) == size
            result["images"][key] = hashlib.sha256(file.read_bytes()).hexdigest()
        for name, plane in planes.items():
            with Image.open(small / f"{name}.png") as im:
                data = im.convert("RGB").tobytes()
            assert data == plane.tobytes()
            result["signals"][name] = hashlib.sha256(data).hexdigest()
        (small / "result.json").write_text(
            json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n"
        )
    paired(folder, demo, env, same_size, rects, planes, collect=True)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Sin -O")
    layout.compare = compare
    layout.main()
