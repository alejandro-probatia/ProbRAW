"""Bundle the reference Qt libraries for Linux. There is no Python launcher."""

from importlib.metadata import version
from importlib.util import find_spec
import os
from pathlib import Path
import re
import shutil
import subprocess

FAMILIES = (
    "iconengines",
    "imageformats",
    "networkinformation",
    "platforminputcontexts",
    "platformthemes",
    "tls",
    "wayland-decoration-client",
    "wayland-graphics-integration-client",
    "wayland-shell-integration",
    "xcbglintegrations",
)
PLATFORMS = ("libqoffscreen.so", "libqxcb.so", "libqwayland.so")


def tool(*command):
    env = {
        k: v
        for k, v in os.environ.items()
        if not k.startswith(("QT_", "LD_", "PYTHON"))
    }
    return subprocess.check_output(command, env=dict(env, LC_ALL="C"), text=True)


def needed(binary):
    return set(re.findall(r"\(NEEDED\).*?\[(.*?)\]", tool("readelf", "-d", binary)))


def validate(out):
    root = (out / "qt").resolve()
    for path in [out / "probraw-desktop", *sorted((root / "plugins").rglob("*.so"))]:
        links = tool("ldd", path)
        if "not found" in links or "libpython" in links:
            raise RuntimeError(f"Enlace incompleto de {path.name}\n{links}")
        for name, location in re.findall(
            r"^\s*(lib(?:Qt6|icu)\S+) => (\S+)", links, re.M
        ):
            expected = root / "lib" / name
            if not expected.is_file() or Path(location).resolve() != expected:
                raise RuntimeError(f"{path.name} carga {location} fuera del paquete")


def deploy(out):
    spec = find_spec("PySide6")
    if not spec or not spec.origin:
        raise RuntimeError("Se necesita el Qt de referencia de PySide6")
    sdk = Path(spec.origin).resolve().parent / "Qt"
    root = out / "qt"
    (root / "lib").mkdir(parents=True)
    (out / "qt.conf").write_text(
        "[Paths]\nPrefix = qt\nLibraries = lib\nPlugins = plugins\nTranslations = translations\n",
        encoding="utf-8",
    )
    plugins = sdk / "plugins"
    sources = [plugins / "platforms" / name for name in PLATFORMS]
    for group in FAMILIES:
        sources.extend(sorted((plugins / group).glob("*.so")))
    binaries = [out / "probraw-desktop"]
    for path in sources:
        # The Widgets desktop does not embed a QML virtual keyboard or PDF viewer.
        if path.name in ("libqtvirtualkeyboardplugin.so", "libqpdf.so"):
            continue
        dest = root / path.relative_to(sdk)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, dest)
        binaries.append(dest)
    # Resolve DT_NEEDED transitively, preserving the wheel's $ORIGIN layout.
    while binaries:
        for lib in sorted(needed(binaries.pop())):
            if not lib.startswith(("libQt6", "libicu")):
                continue
            if Path(lib).name != lib:
                raise ValueError(lib)
            target = root / "lib" / lib
            if not target.exists():
                shutil.copy2(sdk / "lib" / lib, target)
                binaries.append(target)
    translations = root / "translations"
    translations.mkdir()
    for name in ("qt_es.qm", "qtbase_es.qm", "qt_en.qm", "qtbase_en.qm"):
        file = sdk / "translations" / name
        if file.is_file():
            shutil.copy2(file, translations / name)
    notices = root / "notices"
    notices.mkdir()
    for name in ("LGPL-3", "GPL-3"):
        shutil.copyfile(
            Path("/usr/share/common-licenses") / name, notices / (name + ".txt")
        )
    (notices / "ORIGEN.txt").write_text(
        f"Qt {version('PySide6-Essentials')} · The Qt Company Ltd. y colaboradores\n"
        "Bibliotecas dinámicas de los paquetes oficiales de Qt para Python.\n"
        "https://download.qt.io/official_releases/qt/\n"
        "https://doc.qt.io/qt-6/licenses-used-in-qt.html\n"
        "ICU · Unicode, Inc. y colaboradores\nhttps://github.com/unicode-org/icu\n",
        encoding="utf-8",
    )
    validate(out)
