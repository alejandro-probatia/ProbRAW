"""Build the selected static libraries, without a system install or Python runtime."""

import argparse
import hashlib
import os
import shutil
import subprocess
import tarfile
import tempfile
import urllib.request
import sys
import zipfile
from pathlib import Path

BASE = Path(__file__).resolve().parent
JPEG = [
    "-G",
    "Ninja",
    "-DCMAKE_BUILD_TYPE=Release",
    "-DCMAKE_POSITION_INDEPENDENT_CODE=ON",
    "-DENABLE_SHARED=OFF",
    "-DENABLE_STATIC=ON",
    "-DWITH_SIMD=ON",
    "-DREQUIRE_SIMD=ON",
    "-DWITH_JPEG8=ON",
    "-DWITH_TOOLS=OFF",
    "-DWITH_TESTS=OFF",
]
CV = [
    "-G",
    "Ninja",
    "-DCMAKE_BUILD_TYPE=Release",
    "-DCMAKE_POSITION_INDEPENDENT_CODE=ON",
    "-DBUILD_SHARED_LIBS=OFF",
    "-DBUILD_LIST=core,imgproc,imgcodecs,calib3d",
    "-DBUILD_TESTS=OFF",
    "-DBUILD_PERF_TESTS=OFF",
    "-DBUILD_EXAMPLES=OFF",
    "-DBUILD_opencv_apps=OFF",
    "-DBUILD_JAVA=OFF",
    "-DBUILD_opencv_python3=OFF",
    "-DBUILD_opencv_python2=OFF",
    "-DWITH_IPP=OFF",
    "-DWITH_ITT=OFF",
    "-DWITH_OPENCL=OFF",
    "-DWITH_OPENMP=OFF",
    "-DWITH_OPENEXR=OFF",
    "-DWITH_WEBP=OFF",
    "-DWITH_TIFF=OFF",
    "-DWITH_JPEG=OFF",
    "-DWITH_PNG=ON",
    "-DBUILD_PNG=ON",
    "-DBUILD_ZLIB=ON",
    "-DWITH_FFMPEG=OFF",
    "-DWITH_GSTREAMER=OFF",
    "-DWITH_V4L=OFF",
    "-DWITH_GTK=OFF",
    "-DWITH_QT=OFF",
    "-DWITH_EIGEN=OFF",
    "-DWITH_LAPACK=OFF",
    "-DWITH_ADE=OFF",
    "-DWITH_OPENJPEG=OFF",
    "-DWITH_JASPER=OFF",
    "-DWITH_AVIF=OFF",
    "-DWITH_OPENVX=OFF",
    "-DWITH_PROTOBUF=OFF",
    "-DBUILD_opencv_gapi=OFF",
    "-DCPU_DISPATCH=",
    "-DOPENCV_DNN_OPENCL=OFF",
    "-DOPENCV_DOWNLOAD_PATH=cache",
    "-DCMAKE_CXX_FLAGS_RELEASE=-O2",
    "-DCMAKE_C_FLAGS_RELEASE=-O2",
]
DEPS = [
    (
        "libjpeg-turbo",
        "3.1.4",
        "3a581ad5a3060cee69487aae0bc71a1f3be94b89f92215e32b43742ec4a5055c",
        "jpeg",
        JPEG,
        ["--target", "turbojpeg-static"],
    ),
    (
        "opencv",
        "4.13.0",
        "1d40ca017ea51c533cf9fd5cbde5b5fe7ae248291ddf2af99d4c17cf8e13017d",
        "cv",
        CV,
        [],
    ),
]


LIBRAW = {
    "0.18.7": "48df2d804a15596ee1c3ec35a88ab51a4f81526582ca9a88981cfdb3f2128e85",
    "0.22.2": "627928088300ecde6ca91ffd202e189203f04ad61ad12f0fe9dc57b9a7a0fb3c",
}


def raw_color_files(folder, offline):
    """Only the newer LibRaw calibration reader and its runtime are bundled."""
    wheel = "rawpy-0.28.0-cp312-cp312-win_amd64.whl"
    expected = "52174204641ef54bb5ad139d0a7032e72f71e256ed85b1de4c8853116fe23eb4"
    archive = folder / wheel
    if not archive.is_file():
        if offline:
            raise FileNotFoundError(archive)
        with tempfile.TemporaryDirectory(dir=folder) as tmp:
            subprocess.run([
                sys.executable, "-m", "pip", "download", "--no-deps",
                "--disable-pip-version-check", "--only-binary=:all:", "--dest", tmp,
                "--platform", "win_amd64", "--python-version", "312", "--abi", "cp312",
                "--implementation", "cp", "rawpy==0.28.0"
            ], check=True)
            (Path(tmp) / wheel).rename(archive)
    if hashlib.sha256(archive.read_bytes()).hexdigest() != expected:
        raise ValueError("Paquete de LibRaw 0.22.2 no reconocido")
    dest = folder / "raw_color"
    dest.mkdir(exist_ok=True)
    with zipfile.ZipFile(archive) as z:
        for name in (
            "rawpy/raw_r.dll", "rawpy/vcomp140.dll",
            "rawpy-0.28.0.dist-info/licenses/LICENSE",
            "rawpy-0.28.0.dist-info/licenses/LICENSE.LibRaw",
        ):
            file = dest / Path(name).name
            contents = z.read(name)
            if file.exists():
                if file.read_bytes() != contents:
                    raise ValueError(f"Componente de color modificado {file}")
            else:
                file.write_bytes(contents)


def raw_headers(folder, offline):
    """Extract just the versioned public headers. Leave the installed SDK alone."""
    for version, expected in LIBRAW.items():
        name = f"LibRaw-{version}"
        archive = folder / f"{name}.tar.gz"
        with tempfile.TemporaryDirectory(dir=folder) as temp:
            if not archive.is_file():
                if offline:
                    raise FileNotFoundError(archive)
                path = Path(temp) / archive.name
                url = f"https://codeload.github.com/LibRaw/LibRaw/tar.gz/refs/tags/{version}"
                with urllib.request.urlopen(url, timeout=90) as stream, path.open("xb") as out:
                    shutil.copyfileobj(stream, out)
                path.rename(archive)
            with archive.open("rb") as stream:
                if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
                    raise ValueError(f"SHA-256 incorrecto para {archive}")
            target = folder / name / "libraw"
            target.mkdir(parents=True, exist_ok=True)
            with tarfile.open(archive) as source:
                headers = [m for m in source.getmembers() if m.isfile()
                           and m.name.startswith(name+"/libraw/") and m.name.endswith(".h")]
                for header in headers:
                    dest = target / Path(header.name).name
                    data = source.extractfile(header).read()
                    if not dest.exists():
                        dest.write_bytes(data)
                    elif dest.read_bytes() != data:
                        raise ValueError(f"Cabecera LibRaw modificada {dest}")


def fft_headers(folder, offline):
    """Use only the native pocketfft header and license from the reference release."""
    archive = folder / "numpy-2.4.6.tar.gz"
    expected = "f3a3570c4a2a16746ac2c31a7c7c7b0c186b95ce902e33db6f28094ed7387dda"
    url = ("https://files.pythonhosted.org/packages/d0/ad/"
           "fed0499ce6a338d2a03ebae59cd15093910c8875328855781952abf6c2fe/numpy-2.4.6.tar.gz")
    with tempfile.TemporaryDirectory(dir=folder) as temp:
        path = archive
        if not path.is_file():
            if offline:
                raise FileNotFoundError(path)
            path = Path(temp) / archive.name
            with urllib.request.urlopen(url, timeout=90) as stream, path.open("xb") as dest:
                shutil.copyfileobj(stream, dest)
        with path.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
                raise ValueError(f"SHA-256 incorrecto para {path}")
        if path != archive:
            path.rename(archive)
        dest = folder / "pocketfft"
        dest.mkdir(exist_ok=True)
        with tarfile.open(archive) as data:
            for name in ("pocketfft_hdronly.h", "LICENSE.md"):
                raw = data.extractfile("numpy-2.4.6/numpy/fft/pocketfft/" + name).read()
                if not (dest / name).is_file() or (dest / name).read_bytes() != raw:
                    tmp = Path(temp) / name
                    tmp.write_bytes(raw)
                    tmp.replace(dest / name)


def prepare(folder, jobs, offline):
    folder.mkdir(parents=True, exist_ok=True)
    raw_headers(folder,offline)
    if sys.platform == "win32":
        raw_color_files(folder, offline)
    fft_headers(folder, offline)
    for name, version, expected, build, options, targets in DEPS:
        source = folder / (name + "-" + version)
        archive = folder / (name + ".tar.gz")
        url = f"https://codeload.github.com/{name}/{name}/tar.gz/refs/tags/{version}"
        with tempfile.TemporaryDirectory(dir=folder) as temp:
            work = Path(temp)
            if not archive.is_file():
                if offline:
                    raise FileNotFoundError(archive)
                incoming = work / archive.name
                with (
                    urllib.request.urlopen(url, timeout=120) as response,
                    incoming.open("xb") as output,
                ):
                    shutil.copyfileobj(response, output)
                incoming.rename(archive)
            with archive.open("rb") as data:
                digest = hashlib.file_digest(data, "sha256").hexdigest()
            if digest != expected:
                raise ValueError(f"SHA-256 incorrecto para {archive}")
            if not source.exists():
                with tarfile.open(archive) as data:
                    data.extractall(work, filter="data")
                (work / source.name).rename(source)
        env = os.environ.copy()
        if os.name == "nt":
            env.setdefault("CC", "gcc")
            env.setdefault("CXX", "g++")
        subprocess.run(
            ["cmake", "-S", source.name, "-B", build, *options],
            env=env,
            cwd=folder,
            check=True,
        )
        subprocess.run(
            ["cmake", "--build", build, *targets, "-j", str(jobs)],
            env=env,
            cwd=folder,
            check=True,
        )
    print("PROBRAW_NATIVE_DEPS=" + str(folder))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--jobs", type=int, default=6)
    parser.add_argument(
        "--folder",
        type=Path,
        default=Path(
            os.environ.get("PROBRAW_NATIVE_DEPS", BASE / "target/native-deps")
        ),
    )
    opt = parser.parse_args()
    if opt.jobs < 1:
        parser.error("Se necesita al menos un trabajador")
    prepare(opt.folder.resolve(), opt.jobs, opt.offline)
