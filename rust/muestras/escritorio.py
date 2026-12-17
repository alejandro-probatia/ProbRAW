"""Run the standalone desktop's Rust tests beside the verified native libraries."""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", type=Path)
    parser.add_argument(
        "--nef", action="store_true", help="Include the private RAW integration test"
    )
    args = parser.parse_args()
    package = args.package.resolve(strict=True)
    records = subprocess.check_output(
        [
            "cargo",
            "test",
            "--no-run",
            "--manifest-path",
            "rust/desktop/Cargo.toml",
            "--locked",
            "--release",
            "--offline",
            "--features",
            "standalone",
            "--message-format=json-render-diagnostics",
        ],
        cwd=ROOT,
        text=True,
        encoding="utf-8",
    )
    tests = [
        Path(j["executable"])
        for line in records.splitlines()
        if (j := json.loads(line)).get("executable")
        and j["profile"]["test"]
        and j["target"]["name"] == "probraw-desktop"
    ]
    if len(tests) != 1:
        raise RuntimeError("Se esperaba un ejecutable de pruebas de escritorio")
    with tempfile.TemporaryDirectory(prefix="probraw-standalone-") as base:
        folder = Path(base)
        for line in (package / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
            sha, name = line.split("  ", 1)
            if not name.startswith("native/"):
                continue
            dst = folder / name
            if ".." in Path(name).parts or not dst.resolve().is_relative_to(
                folder.resolve()
            ):
                raise ValueError(name)
            dst.parent.mkdir(exist_ok=True, parents=True)
            shutil.copyfile(package / name, dst)
            with dst.open("rb") as stream:
                if hashlib.file_digest(stream, "sha256").hexdigest() != sha:
                    raise ValueError(f"Biblioteca distinta en {name}")
        exe = shutil.copy2(tests[0], folder)
        env = dict(
            os.environ,
            QT_QPA_PLATFORM="offscreen",
            PROBRAW_NATIVE_ONLY="1",
            PROBRAW_HOME=str(folder / "home"),
            PROBRAW_SETTINGS_DIR=str(folder / "settings"),
        )
        result = subprocess.run(
            [exe, *(["--include-ignored"] if args.nef else [])],
            cwd=folder,
            env=env,
            check=False,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            encoding="utf-8",
            errors="replace",
        )
        print(result.stdout)
        result.check_returncode()
        if "test result: ok." not in result.stdout:
            raise RuntimeError("No se recibió el resultado de las pruebas de Rust")


if __name__ == "__main__":
    main()
