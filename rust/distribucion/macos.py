"""Local macOS bundle. Build and verify on the target Mac with native Qt 6."""

import json
import os
import platform
import plistlib
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from aislar import ROOT, execute, settings, sha
from ensamblar import VERSION, assemble, copy, require, seal, verify


def plist(minimum):
    return {
        "CFBundlePackageType": "APPL",
        "CFBundleName": "ProbRAW",
        "CFBundleDisplayName": "ProbRAW",
        "CFBundleIdentifier": os.environ.get(
            "PROBRAW_MACOS_BUNDLE_IDENTIFIER", "org.aeicf.probraw"
        ),
        "CFBundleExecutable": "probraw-ui",
        "CFBundleVersion": VERSION,
        "CFBundleShortVersionString": VERSION,
        "CFBundleIconFile": "probraw.icns",
        "NSHighResolutionCapable": True,
        "NSPrincipalClass": "NSApplication",
        "LSMinimumSystemVersion": minimum,
    }


def output(*args):
    return subprocess.check_output(args, text=True).strip()


def icon(src, work, resources):
    folder = work / "probraw.iconset"
    folder.mkdir()
    for size in (16, 32, 128, 256, 512):
        for scale in (1, 2):
            pixels = str(size * scale)
            name = f"icon_{size}x{size}" + ("@2x" if scale == 2 else "") + ".png"
            output("sips", "-z", pixels, pixels, src, "--out", folder / name)
    output("iconutil", "-c", "icns", folder, "-o", resources / "probraw.icns")


def minimum_os(paths):
    versions = [(12, 0)]
    for path in paths:
        commands = output("otool", "-l", path)
        values = re.findall(r"\bminos\s+(\d+(?:\.\d+){0,2})", commands)
        require(values, f"No se reconoce el destino de {path.name}")
        versions.extend(tuple(map(int, v.split("."))) for v in values)
    return ".".join(str(n) for n in max(versions))


def inspect(app, home):
    contents = app / "Contents"
    programs = contents / "MacOS"
    info = plistlib.loads((contents / "Info.plist").read_bytes())
    gui = programs / info["CFBundleExecutable"]
    cli = programs / "probraw"
    require(
        (contents / "Resources" / info["CFBundleIconFile"]).is_file(), "Falta el icono"
    )
    for f in app.rglob("*"):
        if f.is_symlink():
            require(
                f.resolve(strict=True).is_relative_to(app),
                "Enlace externo en el paquete",
            )
    for f in (gui, cli):
        for line in output("otool", "-L", f).splitlines()[1:]:
            require(
                line.strip().startswith(
                    (
                        "@rpath/",
                        "@executable_path/",
                        "@loader_path/",
                        "/System/Library/",
                        "/usr/lib/",
                    )
                ),
                line,
            )
        for path in re.findall(r"\bpath (.*) \(offset \d+\)", output("otool", "-l", f)):
            require(
                path.startswith(
                    (
                        "@executable_path/",
                        "@loader_path/",
                        "/usr/lib/",
                        "/System/Library/",
                    )
                ),
                path,
            )
    env = {
        k: v for k, v in settings(home).items() if not k.startswith(("DYLD_", "QML"))
    }
    env.update(PATH="/usr/bin:/bin", DYLD_PRINT_LIBRARIES="1")
    for args in (["--version"], ["check-c2pa"]):
        result = execute([cli, *args], env, home)
        require(result.returncode == 0, result.stderr[-320:])
        if args[0] == "check-c2pa":
            status = json.loads(result.stdout)
            require(
                status["available"]
                and Path(status["module_path"]).resolve().parent == programs / "c2pa",
                "C2PA externo",
            )
    dest = home / "editor"
    dest.mkdir()
    result = execute(
        [
            gui,
            "--check-offscreen",
            ROOT / "testdata/charts/synthetic_colorchecker.tiff",
            ROOT / "testdata/recipes/scientific_recipe.yml",
            dest,
        ],
        env,
        home,
    )
    require(
        result.returncode == 0 and (dest / "resultado.tiff").is_file(),
        result.stderr[-320:],
    )
    loaded = [
        line
        for line in result.stderr.decode(errors="replace").splitlines()
        if ".framework/Versions/" in line and "/Qt" in line
    ]
    require(
        loaded and all("/ProbRAW.app/Contents/Frameworks/" in line for line in loaded),
        "Qt se ha cargado fuera de la aplicación",
    )
    return verify(programs)


def bundle(source, out):
    arch = platform.machine()
    require(
        sys.platform == "darwin" and arch in ("arm64", "x86_64"),
        "Se requiere un Mac con Qt 6",
    )
    qmake = os.environ.get("QMAKE") or shutil.which("qmake6") or shutil.which("qmake")
    require(qmake, "Falta qmake")
    qt = Path(output(qmake, "-query", "QT_INSTALL_LIBS"))
    deploy = Path(output(qmake, "-query", "QT_INSTALL_BINS")) / "macdeployqt"
    require(
        (qt / "QtWidgets.framework").is_dir() and deploy.is_file(),
        "Se requieren los frameworks de Qt 6",
    )
    app = out / "ProbRAW.app"
    contents = app / "Contents"
    resources = contents / "Resources"
    programs = contents / "MacOS"
    gui = programs / "probraw-ui"
    resources.mkdir(parents=True)
    with tempfile.TemporaryDirectory(dir=out) as temp:
        work = Path(temp).resolve()
        stage = work / "stage"
        original = assemble(source, stage)
        minimum = minimum_os(
            [stage / "probraw", stage / "probraw-ui", qt / "QtCore.framework/QtCore"]
        )
        (contents / "Info.plist").write_bytes(plistlib.dumps(plist(minimum)))
        icon(stage / "docs/probraw-icon.png", work, resources)
        copy(stage / "probraw-ui", gui)
        # Only Qt and the desktop may be rewritten. Never re-sign the pinned SDK.
        plugins = Path(output(qmake, "-query", "QT_INSTALL_PLUGINS"))
        offscreen = contents / "PlugIns/platforms/libqoffscreen.dylib"
        copy(plugins / "platforms" / offscreen.name, offscreen)
        subprocess.run(
            [deploy, app, "-no-strip", f"-executable={offscreen}"], check=True
        )
        load_commands = output("otool", "-l", gui)
        if f"path {qt} (offset " in load_commands:
            subprocess.run(["install_name_tool", "-delete_rpath", qt, gui], check=True)
            subprocess.run(
                ["codesign", "--force", "--sign", "-", "--timestamp=none", gui],
                check=True,
            )
        for name in original:
            if name != "probraw-ui":
                copy(stage / name, programs / name)
        rows = seal(programs)
        require(
            all(rows[n] == h for n, h in original.items() if n != "probraw-ui"),
            "Cambió una biblioteca",
        )
        name = f"ProbRAW-{VERSION}-rust-macos-{arch}.zip"
        dest = work / name
        subprocess.run(["ditto", "-c", "-k", "--keepParent", app, dest], check=True)
        unpacked = work / "Revisión ñ"
        unpacked.mkdir()
        subprocess.run(["ditto", "-x", "-k", dest, unpacked], check=True)
        require(
            rows == inspect(unpacked / "ProbRAW.app", work),
            "Archivos diferentes después de la extracción",
        )
        dest.rename(out / name)
        print(name, sha(out / name), flush=True)
