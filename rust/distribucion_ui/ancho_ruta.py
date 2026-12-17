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
    from mandos import diseno

    layout = diseno.layout
    diseno.before = Path(sys.argv[2]).resolve(strict=True)
    diseno.reverse = False
    example = base / "test"
    example.mkdir(parents=True)
    output = base / "shots"
    output.mkdir()
    # Supply both engines with the very same path. All application code stays intact.
    layout.tempfile = SimpleNamespace(
        TemporaryDirectory=lambda **_: nullcontext(str(example)),
        mkdtemp=lambda **_: str(output),
    )
    layout.compare = diseno.compare
    sys.argv[1:] = ["--sizes", "1366x768", "1280x700"]
    layout.main()
    result = {
        "length": len(str(example / "demo")),
        "desktop": hashlib.sha256(layout.EXE.read_bytes()).hexdigest(),
        "sizes": {},
    }
    for folder in output.iterdir():
        data = json.loads((folder / "comparison.json").read_bytes())
        pair = json.loads((folder / "paired.json").read_bytes())
        previous = json.loads((folder / "previa/comparison.json").read_bytes())
        assert data["python"] == pair["beta"] == previous["python"]
        assert pair["after"] == result["desktop"]
        assert all(v["different"] == 0 for v in data["rgb"].values())
        result["sizes"][folder.name] = {
            k: data[k]
            for k in ("requested", "python", "native", "differences", "windows")
        }
        result["sizes"][folder.name]["comparison"] = pair
        result["sizes"][folder.name]["prior"] = previous["windows"]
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
            [
                sys.executable,
                Path(__file__).resolve(),
                folder,
                Path(sys.argv[2]).resolve(strict=True),
                "probe",
            ],
            check=True,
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
    if not __debug__ or len(sys.argv) not in (3, 4):
        raise SystemExit("SALIDA ESCRITORIO_ANTERIOR")
    (case if len(sys.argv) == 4 else run)(Path(sys.argv[1]).resolve())
