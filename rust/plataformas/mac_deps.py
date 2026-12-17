"""Prepare pinned CPython 3.12 inputs for a native ProbRAW build on macOS.

The selected NumPy distributions use ILP64 OpenBLAS on both architectures.
No Python wheel or local development path is loaded by the shipped CLI.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
import zipfile

HEADER = "294f6d0c904d017d4b047fd30890e16dbd4a6b7665911b5aa1b99df7bde0aa20"
RAW_ARM = "b8e2afb84f367813cdb467580aecb88264c145ca141708ea3ef51654816ea1eb"
INTEL_SOURCE = "3176c865b786dfec4e54251759f98e5a00733035f1f256e8c09909c59b5353d2"
RAW_PATH = "rawpy/libraw_r.25.dylib"
PINS = {
    "arm64": {
        "rawpy-0.28.0-cp312-cp312-macosx_11_0_arm64.whl": "60e4c82d2dbce6ae20f95d0894bcacf355d32b783cd017c374c800dfc4a0d9b3",
        "numpy-2.4.6-cp312-cp312-macosx_11_0_arm64.whl": "ebfb099f8dcf083deef3ac1ca4c1503f387cf76296fcb3816b66f5ecb5f54fdb",
        "c2pa_python-0.39.1-py3-none-macosx_11_0_arm64.whl": "0a10ef685952865a6343952248ef5ad6e2f37f1f6a1bde89fb118b6411f0398e",
    },
    "x86_64": {
        "rawpy-0.28.0.tar.gz": INTEL_SOURCE,
        "numpy-2.4.6-cp312-cp312-macosx_10_13_x86_64.whl": "001fbb8e08d942dd57599e781f2472269ee7f2755fae407b4f67b2f0b17da3f1",
        "c2pa_python-0.39.1-py3-none-macosx_10_9_x86_64.whl": "9a7534d2b6e6febad2c08ac17ae151ccaa612d69044c9bdfb90069473857d8b0",
    },
}


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def verified(path, expected):
    require(digest(path) == expected, f"SHA-256 incorrecto para {path}")
    return path


def fetch(folder, arch, offline):
    """Fetch only the distributions picked here. Never choose by latest version."""
    folder.mkdir(parents=True, exist_ok=True)
    for name, pin in PINS[arch].items():
        target = folder / name
        if not target.is_file():
            if offline:
                raise FileNotFoundError(target)
            project, version = name.removesuffix(".tar.gz").split("-")[:2]
            index = f"https://pypi.org/pypi/{project.replace('_', '-')}/{version}/json"
            with urllib.request.urlopen(index, timeout=30) as response:
                [entry] = [
                    row
                    for row in json.load(response)["urls"]
                    if row["filename"] == name
                ]
            require(entry["digests"]["sha256"] == pin, name)
            with tempfile.TemporaryDirectory(dir=folder) as temp:
                part = Path(temp) / name
                with (
                    urllib.request.urlopen(entry["url"], timeout=120) as src,
                    part.open("xb") as out,
                ):
                    shutil.copyfileobj(src, out)
                verified(part, pin).rename(target)
        verified(target, pin)
    if arch == "x86_64":
        with tarfile.open(folder / "rawpy-0.28.0.tar.gz") as arc:
            header = arc.extractfile(
                "rawpy-0.28.0/external/LibRaw/libraw/libraw_types.h"
            ).read()
            require(
                hashlib.sha256(header).hexdigest() == HEADER,
                "Cabecera del archivo fuente de LibRaw",
            )
    return [folder / name for name in PINS[arch]]


def intel_raw(folder):
    """Only build on the Intel host. Record the exact result for the ABI gate."""
    require(
        sys.platform == "darwin"
        and platform.machine() == "x86_64"
        and sys.version_info[:2] == (3, 12),
        "Se necesita CPython 3.12 para macOS Intel",
    )
    source = verified(folder / "rawpy-0.28.0.tar.gz", INTEL_SOURCE)
    receipt = folder / "intel-abi.json"
    if receipt.exists():
        record = json.loads(receipt.read_bytes())
        name = record["wheel"]
        require(
            Path(name).name == name and name.startswith("rawpy-0.28.0-"),
            "Nombre de paquete incorrecto",
        )
        return verified(folder / name, record["wheel_sha256"])
    env = dict(os.environ, RAWPY_USE_SYSTEM_LIBRAW="0", ARCHFLAGS="-arch x86_64")
    with tempfile.TemporaryDirectory(dir=folder) as temp:
        dest = Path(temp)
        subprocess.run(
            [
                sys.executable,
                "-m",
                "pip",
                "wheel",
                "--no-deps",
                "--no-cache-dir",
                "--wheel-dir",
                str(dest),
                str(source),
            ],
            env=env,
            check=True,
        )
        [built] = dest.glob("rawpy-*.whl")
        repaired = dest / "repaired"
        subprocess.run(
            [
                "delocate-wheel",
                "--require-archs",
                "x86_64",
                "-w",
                str(repaired),
                str(built),
            ],
            env=env,
            check=True,
        )
        [wheel] = repaired.glob("rawpy-*.whl")
        with zipfile.ZipFile(wheel) as z:
            lib = hashlib.sha256(z.read(RAW_PATH)).hexdigest()
        record = dict(
            source_sha256=INTEL_SOURCE,
            header_sha256=HEADER,
            raw_sha256=lib,
            wheel=wheel.name,
            wheel_sha256=digest(wheel),
        )
        target = folder / wheel.name
        require(not target.exists(), f"El destino ya existe {target}")
        wheel.rename(target)
        receipt.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    return target


def validated_raw(raw, deps, machine, wrapper, version):
    """Pin the exact native file against the selected headers before compiling Rust."""
    require(
        wrapper == "0.28.0" and tuple(version) == (0, 22, 2),
        "Versión de LibRaw o rawpy incompatible",
    )
    require(
        raw.name == Path(RAW_PATH).name and machine in PINS,
        "Arquitectura o biblioteca incompatible",
    )
    verified(deps / "LibRaw-0.22.2/libraw/libraw_types.h", HEADER)
    pin = RAW_ARM
    if machine == "x86_64":
        folder = deps / "macos-x86_64"
        record = json.loads((folder / "intel-abi.json").read_bytes())
        require(
            record["source_sha256"] == INTEL_SOURCE
            and record["header_sha256"] == HEADER,
            "Origen de LibRaw",
        )
        verified(folder / "rawpy-0.28.0.tar.gz", INTEL_SOURCE)
        name = record["wheel"]
        require(
            Path(name).name == name and name.startswith("rawpy-0.28.0-"),
            "Nombre de paquete incorrecto",
        )
        with zipfile.ZipFile(verified(folder / name, record["wheel_sha256"])) as z:
            pin = hashlib.sha256(z.read(RAW_PATH)).hexdigest()
        require(pin == record["raw_sha256"], "Biblioteca de la compilación Intel")
    verified(raw, pin)
    return pin


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--arch", choices=tuple(PINS), default=platform.machine())
    parser.add_argument(
        "--deps",
        type=Path,
        default=Path(
            os.environ.get(
                "PROBRAW_NATIVE_DEPS",
                Path(__file__).resolve().parents[1] / "target/native-deps",
            )
        ),
    )
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--build-intel", action="store_true")
    options = parser.parse_args()
    require(options.arch in PINS, "Indicar --arch arm64 o --arch x86_64")
    folder = options.deps.resolve() / ("macos-" + options.arch)
    chosen = fetch(folder, options.arch, options.offline)
    if options.build_intel:
        require(options.arch == "x86_64", "--build-intel requiere --arch x86_64")
        chosen[0] = intel_raw(folder)
    for file in chosen:
        print(file)


if __name__ == "__main__":
    main()
