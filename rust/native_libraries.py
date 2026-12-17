"""Select the native dependencies for both the Cargo manifest and the local package."""

import hashlib
from importlib import metadata
import json
import os
from pathlib import Path
import shutil
import sys


def mac_libraries(raw, numpy_dir):
    """Keep the original @loader_path directories of the selected wheels."""
    # The CPython binding in rawpy 0.28 loads the versioned soname. Its
    # unversioned sibling can have a different signature in the same wheel.
    libraw = raw / "libraw_r.25.dylib"
    if not libraw.is_file():
        raise RuntimeError("Se necesita rawpy 0.28.0 con LibRaw 0.22.2 incluido")
    blas = numpy_dir / ".dylibs" / "libscipy_openblas64_.dylib"
    if not blas.is_file():
        raise RuntimeError(
            "Se necesita NumPy con OpenBLAS ILP64. Preparar el entorno con "
            "rust/plataformas/mac_deps.py para usar la misma biblioteca en los dos programas."
        )
    yield "raw", libraw, "rawpy/" + libraw.name
    for module, directory in (("rawpy", raw), ("numpy", numpy_dir)):
        folder = directory / ".dylibs"
        for file in sorted(folder.glob("*.dylib")):
            if file.is_file():
                yield (
                    "blas" if file == blas else "dependency",
                    file,
                    f"{module}/.dylibs/{file.name}",
                )


def color_folder():
    base = os.environ.get("PROBRAW_NATIVE_DEPS")
    return (Path(base) if base else Path(__file__).resolve().parent / "target/native-deps") / "raw_color"


def libraries():
    import numpy
    import rawpy

    raw = Path(rawpy.__file__).resolve().parent
    numpy_dir = Path(numpy.__file__).resolve().parent
    if sys.platform == "darwin":
        yield from mac_libraries(raw, numpy_dir)
        return
    la = numpy_dir.parent / "numpy.libs"
    # Preserve the wheel's $ORIGIN layout for hashed ELF dependencies.
    for name in ("raw_r.dll", "libraw_r.so"):
        source = raw / name
        if source.is_file():
            yield "raw", source, f"rawpy/{name}"
            break
    else:
        raise RuntimeError("No se encontró la biblioteca nativa de LibRaw")
    if sys.platform == "win32" and tuple(rawpy.libraw_version) == (0, 18, 7):
        for kind, name, expected in [
            ("calibration", "raw_r.dll", "a3fd9dbe6a86d4e069e897026242b8e1abb5636d7ba651612a9631c92022053d"),
            ("dependency", "vcomp140.dll", "55aba23cdcd6484fbb06f4155b8ca75adfce7a881f10afd0c49457165e677164"),
        ]:
            path = color_folder() / name
            if not path.is_file() or digest(path) != expected:
                raise RuntimeError("Preparar LibRaw para color con python rust/build_native_deps.py")
            yield kind, path, f"raw_color/{name}"
    found = False
    for folder in (raw.parent / "rawpy.libs", la):
        for file in sorted(folder.glob("*")):
            if file.is_file() and (
                file.suffix.lower() in (".dll", ".dylib", ".so") or ".so." in file.name
            ):
                entry = file.name.startswith("libscipy_openblas64_")
                found |= entry
                yield (
                    "blas" if entry else "dependency",
                    file,
                    f"{folder.name}/{file.name}",
                )
    if not found:
        raise RuntimeError("No se encontró la biblioteca de OpenBLAS ILP64")


def digest(file):
    with file.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def manifest():
    return [
        {"kind": kind, "path": name, "sha256": digest(source)}
        for kind, source, name in libraries()
    ]


def bundle(folder):
    base = folder / "native"
    for _, source, name in libraries():
        target = base / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
        if digest(target) != digest(source):
            raise RuntimeError(f"No se pudo verificar {name}")
    notices = base / "notices"
    notices.mkdir()
    if (base / "raw_color").is_dir():
        target = notices / "raw_color"
        target.mkdir()
        for name in ("LICENSE", "LICENSE.LibRaw"):
            shutil.copyfile(color_folder() / name, target / name)
    for module in ("numpy", "rawpy"):
        for package in metadata.packages_distributions()[module]:
            dist = metadata.distribution(package)
            for path in dist.files or []:
                if path.name.upper().startswith(
                    ("LICENSE", "COPYING", "NOTICE")
                ) and ".dist-info" in str(path):
                    target = notices / package / Path(*path.parts[1:])
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(dist.locate_file(path), target)
    (base / "inventory.json").write_text(
        json.dumps(manifest(), indent=2) + "\n", encoding="utf-8"
    )
