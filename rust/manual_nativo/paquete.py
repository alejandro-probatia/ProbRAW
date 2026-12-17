"""Build the current packages using the existing native builder and updated user guides."""

import argparse
import os
import platform
import shutil
import sys
from pathlib import Path

from documentos import ROOT, changes, check

sys.path.insert(0, str(ROOT / "rust/distribucion"))
from ensamblar import TOOLS, VERSION, WIN, archive, assemble, require, seal, verify


def linux_modes(tree):
    # Only the finished distribution is public. Keep the build directory,
    # user profiles and original compiler output at their private modes.
    programs = {
        "probraw",
        "probraw-ui",
        *("tools/argyll/bin/" + name for name in TOOLS),
    }
    for item in (tree, *tree.rglob("*")):
        require(not item.is_symlink(), "Enlace en el directorio de distribución")
        if item.is_dir():
            item.chmod(0o755)
        else:
            item.chmod(
                0o755 if item.relative_to(tree).as_posix() in programs else 0o644
            )
    require(all((tree / name).is_file() for name in programs), "Programas incompletos")


def linux_package(app, out):
    from debian import package

    # dpkg-deb requires searchable metadata directories. Do not inherit
    # a private 0077 umask into the public package tree.
    previous = os.umask(0o022)
    try:
        package(app, out)
    finally:
        os.umask(previous)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument(
        "--assembled",
        action="store_true",
        help="Usar una distribución ya montada con inventario verificado",
    )
    opt = parser.parse_args()
    source = opt.source.resolve(strict=True)
    out = opt.output.resolve()
    require(
        not out.exists() and not out.is_relative_to(source),
        "Utilice una ruta independiente y nueva",
    )
    require(
        platform.machine().lower() in {"amd64", "x86_64"}
        and (WIN or sys.platform == "linux"),
        "Formato para Windows x64 o Ubuntu amd64",
    )
    system = "windows" if WIN else "linux"
    app = out / "ProbRAW"
    edits = changes(system)
    out.mkdir(parents=True)
    if opt.assembled:
        before = verify(source)
        require(
            all(
                name + (".exe" if WIN else "") in before
                for name in ("probraw", "probraw-ui")
            ),
            "Faltan los ejecutables nativos",
        )
        shutil.copytree(source, app)
        require(verify(app) == before, "Copia incompleta")
    else:
        before = assemble(source, app)
    for name, content in edits.items():
        path = app / name
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_bytes(content)
    after = seal(app)
    if not WIN:
        linux_modes(app)
    require(
        {k: v for k, v in after.items() if k not in edits}
        == {k: v for k, v in before.items() if k not in edits},
        "Cambios fuera de las guías",
    )
    print(system, len(after), check(system, after), flush=True)
    label = "windows-x64" if WIN else "ubuntu-22.04-amd64"
    stem = f"ProbRAW-{VERSION}-rust-{label}"
    archive(app, out / (stem + (".zip" if WIN else ".tar.gz")))
    if WIN:
        from windows import setup

        setup(app, out, stem)
    else:
        linux_package(app, out)
    require(verify(app) == after, "La aplicación cambió al empaquetar")


if __name__ == "__main__":
    main()
