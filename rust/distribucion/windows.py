"""Build the per-user Windows installer. Never install on the build host."""

import os
import shutil
import subprocess
from pathlib import Path

from ensamblar import HERE, VERSION, require, sha, verify


def setup(base, out, stem):
    compiler = (
        shutil.which("ISCC")
        or Path(os.environ["LOCALAPPDATA"]) / "Programs/Inno Setup 6/ISCC.exe"
    )
    require(Path(compiler).is_file(), "Falta el compilador Inno Setup 6")
    name = stem + "-Setup"
    path = out / (name + ".exe")
    require(not path.exists(), "Ya existe el instalador")
    before = verify(base)
    subprocess.run(
        [
            compiler,
            "/Q",
            f"/DAppBuildDir={base}",
            f"/DOutputDir={out}",
            f"/DOutputBase={name}",
            f"/DAppVersion={VERSION}",
            HERE / "probraw.iss",
        ],
        check=True,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    require(verify(base) == before, "Cambio en los archivos del instalador")
    print(path.name, sha(path), flush=True)
