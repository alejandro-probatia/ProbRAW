"""Repeat the small window checks changing only the name of the temporary directory."""

import hashlib
import json
import subprocess
import sys
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace

RUST = Path(__file__).resolve().parents[1]


def case(base):
    sys.path.insert(0, str(RUST))
    from altura import ventana

    layout = ventana.layout
    example = base / "test"
    example.mkdir(parents=True)
    output = base / "shots"
    output.mkdir()
    # Supply both engines with the very same path. All application code stays intact.
    layout.tempfile = SimpleNamespace(
        TemporaryDirectory=lambda **_: nullcontext(str(example)),
        mkdtemp=lambda **_: str(output),
    )
    layout.compare = ventana.compare
    sys.argv[1:] = ["--sizes", "1366x768", "1280x700"]
    layout.main()
    result = {
        "length": len(str(example / "demo")),
        "desktop": hashlib.sha256(layout.EXE.read_bytes()).hexdigest(),
        "sizes": {},
    }
    for folder in output.iterdir():
        data = json.loads((folder / "comparison.json").read_bytes())
        assert all(v["different"] == 0 for v in data["rgb"].values())
        result["sizes"][folder.name] = {
            k: data[k]
            for k in ("requested", "python", "native", "differences", "windows")
        }
    (base / "review.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf8", newline="\n"
    )


def run(base):
    base.mkdir(parents=True)
    result = {}
    for label, token in [
        ("short", "s"),
        ("thin", "i" * 36),
        ("wide", "W" * 36),
        ("long", "W" * 70),
    ]:
        folder = base / token
        subprocess.run(
            [sys.executable, Path(__file__).resolve(), folder, "probe"], check=True
        )
        data = result[label] = json.loads((folder / "review.json").read_bytes())
        print(
            label,
            data["length"],
            [(key, len(v["differences"])) for key, v in data["sizes"].items()],
            flush=True,
        )
    (base / "paths.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf8", newline="\n"
    )


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) not in (2, 3):
        raise SystemExit("SALIDA")
    (case if len(sys.argv) == 3 else run)(Path(sys.argv[1]).resolve())
