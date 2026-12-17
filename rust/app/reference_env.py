"""Read the available reference libraries at build time, independently of the CLI cases."""
import argparse
import hashlib
import io
import json
import locale
import importlib.metadata
import os
import platform
from pathlib import Path
import sys
import unicodedata
import warnings
import rawpy
import tifffile

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
warnings.filterwarnings("ignore", message='.*"Matplotlib" related API features are not available.*')
from probraw.reporting import gather_run_context
from probraw.raw.pipeline import rawpy_feature_flags
from probraw.version import __version__

# argparse changed its quoting of the choices list between Python patch versions.
parser = argparse.ArgumentParser(exit_on_error=False)
parser.add_argument("value", choices=["one", "two"])
try:
    parser.parse_args(["unavailable"])
except argparse.ArgumentError as exc:
    print(int("'one'" in str(exc)))
print(json.dumps(gather_run_context(__version__)["dependencies"]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import native_libraries

# Use the same ordered library list in development and in a relocatable build.
try:
    selected = list(native_libraries.libraries())
except (OSError, RuntimeError):
    if "CARGO_FEATURE_STANDALONE" in os.environ:
        raise
    selected = []
for role in ("raw", "blas", "calibration"):
    print(next((str(file.resolve()) for kind, file, _ in selected if kind == role), ""))

if sys.platform == "darwin" and selected:
    from plataformas.mac_deps import validated_raw

    raw = next(file for kind, file, _ in selected if kind == "raw")
    deps = Path(os.environ.get("PROBRAW_NATIVE_DEPS", Path(__file__).resolve().parents[1] / "target/native-deps"))
    pin = validated_raw(raw, deps, platform.machine(), str(rawpy.__version__), rawpy.libraw_version)
    (Path(os.environ["OUT_DIR"]) / "raw-abi.sha256").write_text(pin, encoding="ascii")

# Build the actual little-endian uncompressed IFD with the original writer.
# Only the header is used. Rust supplies dimensions, byte count and all pixels.
stream = io.BytesIO()
tifffile.imwrite(stream, shape=(1, 1, 3), dtype="<u2", metadata=None, photometric="rgb")
stream.seek(0)
with tifffile.TiffFile(stream) as tif:
    offset = tif.pages[0].dataoffsets[0]
    (Path(os.environ["OUT_DIR"]) / "rgb16.header").write_bytes(stream.getvalue()[:offset])
    (Path(os.environ["OUT_DIR"]) / "tiff-software.txt").write_text(
        tif.pages[0].tags["Software"].value, encoding="utf-8")

tools = dict(executable=str(Path(sys.executable).resolve()),
             rawpy_flags=rawpy_feature_flags(), encoding=locale.getencoding(),
             rawpy_version=str(rawpy.__version__), libraw_version=str(rawpy.libraw_version),
             machine=platform.machine(), platform=platform.platform(),
             sys_platform=sys.platform)
try:
    from PySide6 import QtCore
    tools["qt_runtime"] = QtCore.qVersion()
    tools["pyside6"] = importlib.metadata.version("PySide6")
except (ImportError, OSError, importlib.metadata.PackageNotFoundError):
    pass
try:
    import PIL
    from PIL import ImageCms
    tools["pillow"] = PIL.__version__
    tools["littlecms"] = str(ImageCms.core.littlecms_version)
except (ImportError, OSError, AttributeError):
    pass
try:
    import c2pa
    import mimetypes
    tools["c2pa"] = dict(version=importlib.metadata.version("c2pa-python"),
                         module_path=str(Path(c2pa.__file__).resolve()),
                         symbols=[name for name in dir(c2pa) if not name.startswith("_")])
    # The pinned SDK wrappers obtain these from the platform MIME registry.
    # Keep the host's actual values, including unsupported extensions.
    if tools["c2pa"]["version"] == "0.32.3":
        tools["c2pa"]["reader_mimes"] = sorted(c2pa.Reader.get_supported_mime_types())
    tools["c2pa"]["raw_mimes"] = {
        ext: mimetypes.guess_type("image." + ext)[0]
        for ext in ("nef", "arw", "cr2", "cr3", "raw", "raf", "pef", "rw2", "orf", "json")
    }
    for filename in ("c2pa_c.dll", "libc2pa_c.so", "libc2pa_c.dylib"):
        library = Path(c2pa.__file__).resolve().parent / "libs" / filename
        if library.is_file() and hasattr(c2pa, "sdk_version"):
            with library.open("rb") as stream:
                checksum = hashlib.file_digest(stream, "sha256").hexdigest()
            tools["c2pa"].update(sdk_version=str(c2pa.sdk_version()),
                                lib_path=str(library.resolve()), lib_sha256=checksum)
            break
except (ImportError, OSError, importlib.metadata.PackageNotFoundError):
    pass
# Only development builds may consult the interpreter's own installation.
# Standalone packages must be relocatable, including check-tools/check-c2pa.
if "CARGO_FEATURE_STANDALONE" in os.environ:
    tools.pop("executable", None)
    if "c2pa" in tools:
        tools["c2pa"].pop("module_path", None)
        if "lib_path" in tools["c2pa"]:
            tools["c2pa"]["lib_path"] = Path(tools["c2pa"]["lib_path"]).name

(Path(os.environ["OUT_DIR"]) / "tools-environment.json").write_text(
    json.dumps(tools), encoding="utf-8"
)

# Export localized usage strings together with the action declarations.
# No invocation, case recording, example or input file is read here.
from probraw.cli import build_parser

os.environ["COLUMNS"] = "80"
root = build_parser()
# argparse changed the order of ambiguity checks and the handling of "--"
# before a subcommand across maintenance versions. Probe both capabilities
# without invoking any ProbRAW action.
separator = argparse.ArgumentParser(exit_on_error=False)
separator.add_subparsers(dest="command").add_parser("example")
try:
    strip_separator = separator.parse_known_args(["--", "example"])[0].command == "example"
except argparse.ArgumentError:
    strip_separator = False
# Embed help as static UTF-8. Index only changes in wrapping so that a
# normal invocation never has to parse the whole catalog of formatted text.
catalog = bytearray()


def layouts(parser):
    os.environ["COLUMNS"] = "4096"
    widest = max(len(line) for line in parser.format_help().splitlines()) + 2
    previous = None
    offsets = []
    for width in range(1, widest + 1):
        os.environ["COLUMNS"] = str(width)
        usage = parser.format_usage().encode()
        message = parser.format_help().encode()
        if (usage, message) != previous:
            previous = (usage, message)
            start = len(catalog)
            if message.startswith(usage):
                catalog.extend(message)
                help_start = start
            else:
                catalog.extend(usage)
                help_start = len(catalog)
                catalog.extend(message)
            offsets.append([width, start, start + len(usage), help_start, len(catalog)])
    os.environ["COLUMNS"] = "80"
    return offsets


commands = {
    # Decimal blocks for this reference version. Rust performs conversion locally.
    "decimal_zeros": [
        cp for cp in range(sys.maxunicode + 1) if unicodedata.decimal(chr(cp), None) == 0
    ],
    "max_int_digits": sys.get_int_max_str_digits(),
    "early_ambiguity": not isinstance(root._parse_optional("--help"), list),
    "strip_separator": strip_separator,
    "root": dict(layouts=layouts(root), prog=root.prog,
                 actions=[dict(name="--version")]),
}
for name, command in root._subparsers._group_actions[0].choices.items():
    actions = [
        dict(name=arg.option_strings[0] if arg.option_strings else arg.dest,
             count=arg.nargs if arg.nargs is not None else 1, required=arg.required,
             choices=arg.choices, kind=arg.type.__name__ if arg.type else None,
             accepts_options=bool(arg.nargs and "O" in command._get_nargs_pattern(arg)))
        for arg in command._actions if arg.dest != "help"
    ]
    commands[name] = dict(prog=command.prog, layouts=layouts(command), actions=actions)
(Path(os.environ["OUT_DIR"]) / "cli-help.txt").write_bytes(catalog)
(Path(os.environ["OUT_DIR"]) / "cli.json").write_text(json.dumps(commands), encoding="utf-8")

# The manifest is embedded in the binary. The installed package needs no
# Python process to identify or locate the matching native libraries.
entries = [
    dict(kind=kind, path=path, sha256=native_libraries.digest(file))
    for kind, file, path in selected
]
(Path(os.environ["OUT_DIR"]) / "libraries.json").write_text(json.dumps(entries), encoding="utf-8")
