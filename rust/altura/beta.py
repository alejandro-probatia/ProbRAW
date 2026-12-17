"""Record the reference geometry independently in a new temporary session."""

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
    launch.HERE = Path(__file__).resolve().parent
    result = launch.launch(work, root, out, "python")
    for key, obs in result.items():
        print(key, obs)
