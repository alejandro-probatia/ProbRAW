"""Time both versions of the real filmstrip on Windows, sequentially on the same input."""
import argparse
import json
import os
from pathlib import Path

import medir


def run(session, original, current, original_probe):
    latest_probe = medir.launch.PROBE
    for index, prior in enumerate((True, False, False, True), 1):
        app = original if prior else current
        medir.launch.PROBE = original_probe if prior else latest_probe
        medir.launch.CLI = (app / "probraw-local.exe").resolve(strict=True)
        os.environ.update(
            PROBRAW_NATIVE_GUI=str(app / "probraw-desktop.exe"),
            PROBRAW_NATIVE_CLI=str(medir.launch.CLI),
            QT_PLUGIN_PATH=str(app),
            QT_QPA_PLATFORM_PLUGIN_PATH=str(app / "platforms"),
        )
        output = session / str(index)
        medir.run(output, "rust", "abrir")
        result = json.loads((output / "rust-abrir.json").read_bytes())
        p, r = (result["states"][s] for s in ("primera", "real"))
        print(index, p["first"], p["ready"], r["ready"], flush=True)


if __name__ == "__main__":
    if not __debug__ or os.name != "nt":
        raise SystemExit("Control de Windows, sin -O")
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("session", "original", "current", "original_probe"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    run(*(p.resolve() for p in vars(args).values()))
