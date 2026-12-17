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

if not __debug__:
    raise SystemExit("Sin -O")
launch.PROBE = RUST / "target/functional-icc/release" / launch.PROBE.name
if "--previous" in sys.argv:
    import zipfile

    archive = Path(sys.argv[sys.argv.index("--previous") + 1])
    assert (
        launch.sha(archive)
        == "1d522c73d2bd3b21a7a8800861d4331fe1a085eeb4236d04701de4f1eb72988a"
    )
    with zipfile.ZipFile(archive) as z:
        data = z.read(
            "rust/rendimiento/results/"
            + ("windows" if os.name == "nt" else "linux")
            + "/packages.json"
        )
    previous = json.loads(data)
    package = next(iter(previous.values()))["run"]
    assert package["cli"] == launch.sha(launch.CLI)
    build = package["desktop"]
else:
    build = launch.sha(Path(os.environ["PROBRAW_NATIVE_GUI"]))
out = Path(sys.argv[1]).resolve()
out.mkdir(parents=True)
with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
    work = Path(tmp).resolve()
    root = work / "Ensayo"
    fixture(root, True)
    (root / ".icc-ui").touch()
    if "--beta" in sys.argv:
        launch.HERE = Path(__file__).resolve().parent
        launch.launch(work, root, out, "python")
    if "--only-beta" in sys.argv:
        sys.exit(0)
    rows = launch.launch(work, root, out, "rust")
    record = {
        "desktop": build,
        "cli": launch.sha(launch.CLI),
        "probe": launch.sha(launch.PROBE),
        "screens": rows,
        "captures": {p.name: launch.sha(p) for p in sorted(out.glob("rust-*.png"))},
    }
    (out / "prueba.json").write_text(
        json.dumps(record, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    for name, panel in rows.items():
        print(name, panel["profile"], panel["long"], len(panel["tab"]))
