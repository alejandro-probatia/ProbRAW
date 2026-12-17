"""Verify sibling CLI discovery by a packaged, uninstrumented Qt executable."""

import importlib.util
import json
import os
import platform
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from battery import NEF
from prepare import RUST, check_manifest, sha

spec = importlib.util.spec_from_file_location(
    "qt_test", RUST / "desktop/tests/verify.py"
)
test = importlib.util.module_from_spec(spec)
spec.loader.exec_module(test)
original_env = test.gui_env


def without_overrides(directory):
    env = original_env(directory)
    for key in list(env):
        if key.startswith(("PYTHON", "RUST_ANYTHING_", "PYO3_")) or key in {
            "PROBRAW_NATIVE_GUI",
            "PROBRAW_NATIVE_CLI",
            "PROBRAW_STANDARD_ICC_DIR",
        }:
            env.pop(key)
    if os.name == "nt":
        env.pop("QT_PLUGIN_PATH", None)
        env.pop("QT_QPA_PLATFORM_PLUGIN_PATH", None)
        env["PATH"] = os.pathsep.join(
            p for p in env["PATH"].split(os.pathsep) if p and "\\qt\\" not in p.lower()
        )
    return env


def main(package, result):
    count = check_manifest(package)
    test.EXE = package / ("probraw-desktop" + test.EXT)
    test.gui_env = without_overrides
    with tempfile.TemporaryDirectory() as tmp:
        if test.verify("package-nef", NEF, Path(tmp)):
            raise SystemExit("El resultado del paquete difiere de Python")
    assert check_manifest(package) == count
    data = {
        "platform": platform.system(),
        "manifest_sha256": sha(package / "SHA256SUMS"),
        "package_files": count,
        "input_sha256": sha(NEF),
        "native_cli_override": False,
        "matched": ["original.rgb", "ajustada.rgb", "ajustes.json", "resultado.tiff"],
    }
    with result.open("x", encoding="utf8", newline="\n") as file:
        json.dump(data, file, indent=2)
        file.write("\n")


if __name__ == "__main__":
    if sys.flags.optimize:
        raise SystemExit("Ejecutar sin -O")
    main(Path(sys.argv[1]).resolve(strict=True), Path(sys.argv[2]))
