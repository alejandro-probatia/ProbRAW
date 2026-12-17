"""Se compila una sonda de consola desechable. Solo se usa con la muestra sintética."""

import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def compile_test(destination):
    root = Path("rust").resolve()
    original = root / "app"
    assert os.name == "nt"
    with tempfile.TemporaryDirectory(prefix=".color-dng-", dir=root) as tmp:
        base = Path(tmp)
        for name in [
            "Cargo.toml",
            "Cargo.lock",
            "build.rs",
            "reference_env.py",
            "rust-anything.json",
        ]:
            shutil.copy2(original / name, base / name)
        shutil.copytree(original / "src", base / "src")
        source = base / "src/params.cpp"
        s = source.read_text("utf8")
        marker = "!saved.ioparams.raw_color || saved.iparams.colors != 3"
        assert s.count(marker) == 1
        # Force the existing second decoder for this calibrated synthetic DNG.
        # The rest of the checks on the CFA, library and matrix still apply.
        source.write_text(
            s.replace(marker, "saved.iparams.colors != 3"),
            encoding="utf8",
            newline="\n",
        )
        env = dict(os.environ, PYO3_PYTHON=sys.executable, CARGO_BUILD_JOBS="6")
        target = destination / "cargo"
        subprocess.run(
            [
                "cargo",
                "build",
                "--release",
                "--offline",
                "--locked",
                "--features",
                "standalone",
                "--manifest-path",
                str(base / "Cargo.toml"),
                "--target-dir",
                str(target),
            ],
            check=True,
            env=env,
        )
        runtime = Path(os.environ["PROBRAW_NATIVE_CLI"]).resolve().parent
        app = destination / "app"
        app.mkdir(exist_ok=True)
        for dll in runtime.glob("*.dll"):
            shutil.copy2(dll, app / dll.name)
        for folder in ["native", "c2pa", "platforms", "imageformats"]:
            if not (app / folder).exists():
                shutil.copytree(runtime / folder, app / folder)
        file = Path("probraw-local.exe")
        shutil.copy2(target / "release" / file, app / file)
        print("Sonda", hashlib.sha256((app / file).read_bytes()).hexdigest())


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O.")
    compile_test(Path(sys.argv[1]).resolve(strict=True))
