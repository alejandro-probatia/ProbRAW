"""Run a comparison against the beta or the separately compiled test binary."""

import os
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from unidades import probar

if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 3 or sys.argv[2] not in ("python", "rust"):
        raise SystemExit("SALIDA python|rust")
    probar.HERE = HERE
    scale = os.environ.get("QA_DISPLAY_SCALE", "1")
    assert scale in {"1", "1.25", "1.5", "2"}
    run = subprocess.run

    def invoke(*args, **kwargs):
        # Only the DPI changes. The launcher still supplies isolated
        # preferences and trace guards, and no windows reach the desktop.
        env = kwargs["env"]
        assert env["QT_QPA_PLATFORM"] == "offscreen"
        env["QT_SCALE_FACTOR"] = env["QA_DISPLAY_SCALE"] = scale
        return run(*args, **kwargs)

    with patch.object(probar.launch.subprocess, "run", invoke):
        probar.run(Path(sys.argv[1]), sys.argv[2])
