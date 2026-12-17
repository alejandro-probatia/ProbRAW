"""Assemble a verified native ProbRAW tree. No installation or network requests."""

import argparse
import os
import platform
import shutil
import stat
import sys
import tempfile
import tomllib
from pathlib import Path

from aislar import EXT, ROOT, WIN, execute, settings, sha

HERE = Path(__file__).resolve().parent
VERSION = tomllib.loads((ROOT / "rust/app/Cargo.toml").read_text(encoding="utf-8"))[
    "package"
]["version"]
DEPS = Path(os.environ.get("PROBRAW_NATIVE_DEPS", ROOT / "rust/target/native-deps"))
MANIFEST = "SHA256SUMS"
PUBLIC = {
    "probraw-local" + EXT: "probraw" + EXT,
    "probraw-desktop" + EXT: "probraw-ui" + EXT,
}
REFERENCE_DOCS = (
    "THIRD_PARTY_LICENSES",
    "LEGAL_COMPLIANCE",
    "AMAZE_GPL3",
    "MANUAL_USUARIO",
    "METODOLOGIA_COLOR_RAW",
    "COLOR_PIPELINE",
    "PERFORMANCE",
    "REPRODUCIBILITY",
    "C2PA_CAI",
    "PROBRAW_PROOF",
)
TOOLS = ("cctiff", "colprof", "xicclu", "icclu", "iccdump")


def require(valid, message):
    if not valid:
        raise RuntimeError(message)


def files(base):
    for path in sorted(base.rglob("*")):
        require(
            not path.is_symlink() and not path.is_junction(),
            f"Enlace inesperado en {path}",
        )
        if path.is_file():
            require(
                path.suffix.lower()
                not in {".py", ".pyd", ".pyc", ".pem", ".pfx", ".key", ".nef", ".cr3"}
                and not path.name.lower().startswith(("python", "libpython")),
                f"Archivo inesperado, {path.name}",
            )
            yield path


def hashes(base):
    return {
        f.relative_to(base).as_posix(): sha(f)
        for f in files(base)
        if f != base / MANIFEST
    }


def seal(base):
    rows = hashes(base)
    (base / MANIFEST).write_text(
        "".join(f"{h}  {n}\n" for n, h in rows.items()), encoding="utf-8", newline="\n"
    )
    return rows


def verify(base):
    rows = {}
    for line in (base / MANIFEST).read_text(encoding="utf-8").splitlines():
        value, name = line.split("  ", 1)
        require(name not in rows, "Ruta duplicada")
        rows[name] = value
    require(rows == hashes(base), "Los archivos no coinciden con el inventario")
    return rows


def copy(src, dest):
    require(src.is_file() and not src.is_symlink(), f"Falta {src}")
    dest.parent.mkdir(exist_ok=True, parents=True)
    shutil.copy2(src, dest)
    require(sha(src) == sha(dest), f"Copia distinta de {src.name}")


def standard_tools(dest):
    # Only the tools consumed by the application, never the entire PATH.
    exe = shutil.which("colprof")
    require(exe, "Falta ArgyllCMS")
    root = Path(exe).resolve().parents[1]
    ref = next(
        (
            d
            for d in (
                root / "ref",
                root / "share/color/argyll/ref",
                root / "share/argyllcms/ref",
            )
            if (d / "ProPhoto.icm").is_file()
        ),
        None,
    )
    require(ref and (ref / "sRGB.icm").is_file(), "Faltan los perfiles de ArgyllCMS")
    for cmd in TOOLS:
        copy(root / "bin" / (cmd + EXT), dest / "tools/argyll/bin" / (cmd + EXT))
    for src in ref.iterdir():
        if src.is_file():
            copy(src, dest / "tools/argyll/ref" / src.name)
    notices = dest / "docs/third_party"
    if WIN:
        for name in ("License.txt", "Readme.txt"):
            copy(root / name, notices / ("ArgyllCMS-" + name))
        exif = shutil.which("exiftool")
        require(exif, "Falta ExifTool")
        # ExifTool's Windows distribution includes its own Perl runtime.
        source = Path(exif).resolve().parent
        target = dest / "tools/exiftool"
        for name in ("exiftool.exe", "README.txt"):
            copy(source / name, target / name)
        require(
            (source / "exiftool_files").is_dir(), "Faltan las bibliotecas de ExifTool"
        )
        for item in files(source / "exiftool_files"):
            copy(item, target / item.relative_to(source))
    else:
        for name in ("argyll", "argyll-ref"):
            copy(
                root / "share/doc" / name / "copyright", notices / (name + "-copyright")
            )


def documentation(dest):
    docs = dest / "docs"
    for name in ("README", "CHANGELOG"):
        for suffix in (".md", ".es.md"):
            copy(ROOT / (name + suffix), docs / (name + suffix))
    for name in REFERENCE_DOCS:
        for suffix in (".md", ".es.md"):
            file = ROOT / "docs" / (name + suffix)
            if file.is_file():
                copy(file, docs / file.name)
    copy(ROOT / "LICENSE", docs / "LICENSE")
    copy(HERE / "USO.md", dest / "LEEME.md")
    for name in ("LICENSE.md", "README.ijg"):
        copy(
            DEPS / "libjpeg-turbo-3.1.4" / name,
            docs / "third_party" / ("libjpeg-turbo-" + name),
        )
    copy(DEPS / "opencv-4.13.0/LICENSE", docs / "third_party/OpenCV-LICENSE")
    for name in ("probraw-icon.svg", "probraw-icon.png"):
        copy(ROOT / "src/probraw/resources/icons" / name, docs / name)
    if WIN:
        copy(
            ROOT / "src/probraw/resources/icons/probraw-icon.ico",
            docs / "probraw-icon.ico",
        )


def assemble(source, dest):
    release = verify(source)
    require(all(n in release for n in PUBLIC), "Falta alguno de los dos ejecutables")
    require((source / "native/inventory.json").is_file(), "Falta el inventario nativo")
    with tempfile.TemporaryDirectory() as temp:
        home = Path(temp)
        env = settings(home)
        env["RUST_ANYTHING_MODE"] = "old"
        ctrl = execute([source / ("probraw-local" + EXT), "--version"], env, home)
        require(ctrl.returncode == 125, "Se requiere una compilación autónoma")
    dest.mkdir(parents=True)
    for name in release:
        copy(source / name, dest / PUBLIC.get(name, name))
    documentation(dest)
    if WIN or sys.platform == "linux":
        standard_tools(dest)
    result = seal(dest)
    require(
        all(result[b] == release[a] for a, b in PUBLIC.items()),
        "Cambio en los ejecutables",
    )
    return result


def archive(base, out):
    import tarfile
    import zipfile

    rows = verify(base)
    if WIN:
        with zipfile.ZipFile(
            out, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=6
        ) as z:
            for name in sorted([*rows, MANIFEST]):
                z.write(base / name, name)
    else:
        with tarfile.open(out, "x:gz", compresslevel=6) as z:
            for name in sorted([*rows, MANIFEST]):
                f = base / name
                info = tarfile.TarInfo(name)
                info.size = f.stat().st_size
                info.mode = 0o755 if f.stat().st_mode & stat.S_IXUSR else 0o644
                with f.open("rb") as stream:
                    z.addfile(info, stream)
    print(out.name, sha(out), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    source = args.source.resolve(strict=True)
    out = args.output.resolve()
    require(
        not out.exists() and not out.is_relative_to(source),
        "Use una carpeta nueva e independiente",
    )
    if sys.platform == "darwin":
        from macos import bundle

        bundle(source, out)
        return
    require(
        platform.machine().lower() in {"amd64", "x86_64"}
        and (WIN or sys.platform == "linux"),
        "Se requiere Windows x64, Linux x64 o macOS",
    )
    base = out / "ProbRAW"
    rows = assemble(source, base)
    print("Verified", len(rows), "files", flush=True)
    label = "windows-x64" if WIN else "ubuntu-22.04-amd64"
    stem = f"ProbRAW-{VERSION}-rust-{label}"
    archive(base, out / (stem + (".zip" if WIN else ".tar.gz")))
    if WIN:
        from windows import setup

        setup(base, out, stem)
    else:
        from debian import package

        package(base, out)


if __name__ == "__main__":
    main()
