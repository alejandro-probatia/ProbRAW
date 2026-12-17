"""Recupera las entradas y salidas de referencia sin volver a generarlas."""

import hashlib
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent


def manifest(platform):
    rows = (
        (HERE / ("casos-" + platform + ".sha256"))
        .read_text(encoding="utf8")
        .splitlines()
    )
    hashes = {}
    for row in rows:
        sha, path = row.split("  ", 1)
        name = path.removeprefix("rust/app-cases/")
        if (
            name == path
            or name in hashes
            or not name
            or any(v in name for v in ("\\", ":"))
            or any(v in ("", ".", "..") for v in name.split("/"))
        ):
            raise ValueError(path)
        hashes[name] = sha
    if len(hashes) != 190:
        raise ValueError("Inventario incompleto")
    return hashes


def unpack(destination, platform=None):
    if platform is None:
        if sys.platform == "win32":
            platform = "windows"
        elif sys.platform.startswith("linux"):
            platform = "linux"
        else:
            raise RuntimeError("Se necesita rust/app-cases de este sistema.")
    if platform not in ("windows", "linux"):
        raise ValueError(platform)
    hashes = manifest(platform)
    destination.mkdir()
    with zipfile.ZipFile(HERE / "casos.zip") as archive:
        for name, sha in hashes.items():
            data = archive.read(sha)
            if hashlib.sha256(data).hexdigest() != sha:
                raise RuntimeError("Huella incorrecta en " + name)
            target = destination / name
            target.parent.mkdir(exist_ok=True, parents=True)
            with target.open("xb") as f:
                f.write(data)
