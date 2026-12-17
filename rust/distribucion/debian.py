"""Package the Jammy runtime. No root privileges or installation required."""

import os
import platform
import shutil
import subprocess
import tempfile
from pathlib import Path

from ensamblar import VERSION, copy, files, require, sha, verify

DESKTOP = """[Desktop Entry]
Type=Application
Name=ProbRAW
GenericName=RAW color profiling
GenericName[es]=Perfilado de color RAW
Comment=Reproducible RAW processing and session ICC profiling
Comment[es]=Revelado RAW y perfiles ICC de sesión
Exec=probraw-ui
Icon=probraw
Terminal=false
Categories=Graphics;Photography;
"""

CONTROL = f"""Package: probraw
Version: {VERSION}~rust1
Section: graphics
Priority: optional
Architecture: amd64
Maintainer: Comunidad AEICF <release@probraw.local>
Description: ProbRAW RAW processing and session ICC profiles
 Desktop application and command line interface for image analysis.
"""


def icons(base, share):
    from PIL import Image

    theme = share / "icons/hicolor"
    copy(base / "docs/probraw-icon.svg", theme / "scalable/apps/probraw.svg")
    with Image.open(base / "docs/probraw-icon.png") as original:
        image = original.convert("RGBA")
        for size in (16, 32, 48, 64, 128, 256, 512):
            target = theme / f"{size}x{size}/apps/probraw.png"
            target.parent.mkdir(parents=True)
            image.resize((size, size), Image.Resampling.LANCZOS).save(target)
    copy(theme / "256x256/apps/probraw.png", share / "pixmaps/probraw.png")


def dependencies(root, app):
    # Use dpkg's symbol versions from the build host. Private libraries
    # have no Debian shlibs entries, so also check all runtime links directly.
    libs = [app / p for p in ("qt/lib", "native/numpy.libs", "native/rawpy.libs")]
    elfs = []
    env = {**os.environ, "LC_ALL": "C", "LD_LIBRARY_PATH": str(libs[0])}
    for path in files(app):
        with path.open("rb") as f:
            if f.read(4) != b"\x7fELF":
                continue
        links = subprocess.check_output(["ldd", path], text=True, env=env)
        require("not found" not in links, f"Falta una dependencia de {path}")
        elfs.append(path.relative_to(root))
    control = root / "debian/control"
    control.parent.mkdir()
    control.write_text("Source: probraw\n\n" + CONTROL, encoding="utf-8")
    command = [
        "dpkg-shlibdeps",
        "-O",
        "--ignore-missing-info",
        "--warnings=0",
        *(f"-l{p}" for p in libs),
        *elfs,
    ]
    result = subprocess.run(
        command,
        cwd=root,
        capture_output=True,
        check=False,
        text=True,
        env={**env, "LD_LIBRARY_PATH": ""},
    )
    require(result.returncode == 0, result.stderr)
    line = next(
        s for s in result.stdout.splitlines() if s.startswith("shlibs:Depends=")
    )
    deps = line.split("=", 1)[1].split(", ")
    require(
        all(
            any(d.split()[0] == n for d in deps)
            for n in ("libc6", "libstdc++6", "libtiff5", "libjpeg8", "libxcb1")
        ),
        "Faltan dependencias",
    )
    for extra in (
        "libimage-exiftool-perl",
        "liblcms2-2",
        "libssl3",
        "hicolor-icon-theme",
    ):
        if not any(d.split()[0] == extra for d in deps):
            deps.append(extra)
    print(len(elfs), "ELF,", len(deps), "dependencies", flush=True)
    return ", ".join(sorted(deps))


def package(base, out):
    release = platform.freedesktop_os_release()
    require(
        (release["ID"], release["VERSION_ID"]) == ("ubuntu", "22.04"),
        "Compilar en Ubuntu 22.04",
    )
    target = out / f"probraw_{VERSION}~rust1_amd64.deb"
    require(not target.exists(), "Ya existe el paquete")
    with tempfile.TemporaryDirectory(dir=out) as temp:
        root = Path(temp)
        tree = root / "pkg"
        metadata = tree / "DEBIAN"
        metadata.mkdir(parents=True)
        app = tree / "opt/probraw"
        shutil.copytree(base, app)
        bin_dir = tree / "usr/bin"
        bin_dir.mkdir(parents=True)
        for prog in ("probraw", "probraw-ui"):
            (bin_dir / prog).symlink_to("../../opt/probraw/" + prog)
        share = tree / "usr/share"
        icons(base, share)
        desktop = share / "applications/probraw.desktop"
        desktop.parent.mkdir()
        desktop.write_text(DESKTOP, encoding="utf-8")
        if shutil.which("desktop-file-validate"):
            subprocess.run(["desktop-file-validate", desktop], check=True)
        copy(base / "docs/LICENSE", share / "doc/probraw/copyright")
        copy(base / "LEEME.md", share / "doc/probraw/README.md")
        deps = dependencies(root, app)
        size = subprocess.check_output(["du", "-sk", tree], text=True).split()[0]
        (metadata / "control").write_text(
            CONTROL + f"Depends: {deps}\nInstalled-Size: {size}\n", encoding="utf-8"
        )
        subprocess.run(
            ["dpkg-deb", "--root-owner-group", "-Zxz", "-z6", "--build", tree, target],
            check=True,
        )
        extracted = root / "unpacked"
        subprocess.run(["dpkg-deb", "-x", target, extracted], check=True)
        require(
            verify(extracted / "opt/probraw") == verify(base),
            "Archivos distintos tras la extracción",
        )
        for prog in ("probraw", "probraw-ui"):
            require(
                (extracted / "usr/bin" / prog).resolve(strict=True)
                == extracted / "opt/probraw" / prog,
                "Enlace incorrecto",
            )
    print(target.name, sha(target), flush=True)
