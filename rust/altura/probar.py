"""Run the isolated keyboard and geometry checks on synthetic files."""

import json
import os
import sys
import tempfile
from pathlib import Path

RUST = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RUST))
from monitor import ejecutar as launch
from panel_mtf.probar import fixture

launch.PROBE = RUST / "target/functional-desktop/release" / launch.PROBE.name
out = Path(sys.argv[1]).resolve()
out.mkdir(parents=True)
with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
    work = Path(tmp).resolve()
    root = work / "Ensayo"
    fixture(root, False)
    (root / ".altura").touch()
    rows = launch.launch(work, root, out, "rust")
    record = {
        "desktop": launch.sha(Path(os.environ["PROBRAW_NATIVE_GUI"])),
        "cli": launch.sha(launch.CLI),
        "probe": launch.sha(launch.PROBE),
        "screens": rows,
        "captures": {p.name: launch.sha(p) for p in sorted(out.glob("rust-*.png"))},
    }
    (out / "prueba.json").write_text(
        json.dumps(record, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    for height, views in rows.items():
        print(
            height,
            views["window"],
            [
                (k, v[:4])
                for k, v in views.items()
                if isinstance(v, list)
                and isinstance(v[0], bool)
                and (not v[0] or not v[1] or v[2:4] != v[4:])
            ],
        )
