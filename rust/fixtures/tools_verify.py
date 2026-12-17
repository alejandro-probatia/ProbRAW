"""Run native tools and display discovery against probraw.cli.main, byte for byte."""
from contextlib import chdir, redirect_stderr, redirect_stdout
from io import StringIO
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

from PIL import ImageCms
from probraw.cli import main

HERE = Path(__file__).resolve().parent
NATIVE = Path(sys.argv[1]).resolve(strict=True)
WIN = os.name == "nt"
FLAGS = subprocess.CREATE_NO_WINDOW if WIN else 0
EXE = ".exe" if WIN else ""


def check(args, *, unsupported=False):
    """Use the same current folder, cache location and command paths on both sides."""
    with TemporaryDirectory(dir=Path.cwd(), prefix="output ") as temp, chdir(temp), patch.dict(
        os.environ, XDG_CACHE_HOME=str(Path.cwd() / "caché"), PROBRAW_NATIVE_ONLY="1"
    ):
        with redirect_stdout(StringIO(newline=None)) as out, redirect_stderr(StringIO(newline=None)) as err:
            code = main(args)
        expected = (code, *(s.getvalue().replace("\n", os.linesep).encode() for s in (out, err)))
        reference = snapshot()
        for file in sorted(Path.cwd().rglob("*"), key=lambda p: len(p.parts), reverse=True):
            file.unlink() if file.is_file() else file.rmdir()
        result = subprocess.run([NATIVE, *args], capture_output=True, timeout=60, creationflags=FLAGS)
        actual = result.returncode, result.stdout, result.stderr
        if unsupported:
            assert b"UnicodeDecodeError" in expected[2], expected[2]
            assert result.returncode == 125 and not result.stdout, actual
            assert not snapshot(), "unsupported probe wrote an output"
            print("unsupported", *args, "Windows CPython reader thread")
            return
        for channel, a, b in zip(["exit", "stdout", "stderr"], expected, actual):
            if a != b:
                pos = 0
                if isinstance(a, bytes):
                    pos = next((i for i, pair in enumerate(zip(a, b)) if pair[0] != pair[1]), min(len(a), len(b)))
                    a, b = (s[max(0, pos-50):pos+130] for s in (a, b))
                raise AssertionError((args, channel, pos, a, b))
        assert reference == snapshot(), (args, "files")
    print("ok", *args)


def snapshot():
    return {path.as_posix(): path.read_bytes() if path.is_file() else None for path in Path(".").rglob("*")}


def verify(root):
    probe = root / f"test-probe{EXE}"
    subprocess.run(["rustc", "--edition=2024", HERE / "tools_probe.rs", "-o", probe], check=True, creationflags=FLAGS)
    tools = root / "tools ñ"
    path = root / "test PATH"
    profiles = root / "perfiles"
    ref = root / "argyll" / "ref"
    for folder in (tools, path, profiles, ref):
        folder.mkdir(parents=True)

    def install(folder, name):
        shutil.copy2(probe, folder / (name + EXE))

    t, d = "check-tools", "check-display-profile"
    report = ["--out", "sub dir/estado ñ.json"]
    check([t, "--strict", *report])
    check([d, *report])
    with patch.dict(os.environ, PATH="", PROBRAW_TOOL_DIR=f"  {tools}  ",
                    PROBRAW_STANDARD_ICC_DIR=str(profiles), PROBRAW_ARGYLL_REF_DIR=str(ref),
                    WINDIR=str(root / "windir")):
        check([t, "--strict"])
        check([t, "--out=truncated.json"])
        check([t, "--ou", "."])
        for name in ("colprof", "icclu", "cctiff", "exiftool"):
            install(tools, name)
        check([t, "--s", *report])
        (profiles / "AdobeRGB1998.icc").write_bytes(bytes(127))
        (ref / "ClayRGB1998.icm").write_bytes(bytes(128))
        (profiles / "ProPhoto.icm").write_bytes(bytes(255))
        icc = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
        other = profiles / "monitor ñ.icc"
        other.write_bytes(icc)
        check([t, "--strict", *report])
        nested = profiles / "nested"
        nested.mkdir()
        (nested / "sRGB.icc").write_bytes(icc)
        (nested / "Adobe RGB 1998.icc").write_bytes(bytes(135))
        install(tools, "xicclu")
        check([t, "--out=first", "--out=final", "--strict"])
        with patch.dict(os.environ, PROBE_INVALID="1"):
            check([t, *report], unsupported=WIN)
        for command in ("colprof", "xicclu", "cctiff", "exiftool"):
            install(path, command)
        os.environ["PATH"] = str(path)
        check([t, "--strict"])
        os.environ["PROBRAW_TOOL_DIR"] = ""
        check([t, *report])
        if sys.platform.startswith(("linux", "freebsd", "openbsd", "netbsd")):
            os.environ.update(PATH=str(tools), DISPLAY="")
            check([d])
            install(tools, "xprop")
            for payload in ("255,", "-1," * 133, "256," * 128,
                            ",".join(map(str, icc + b"tail")), "0," * 129):
                with patch.dict(os.environ, DISPLAY=":0", PROBE_XPROP=payload):
                    check([d, *report])
            install(tools, "colormgr")
            for first, fallback in [(other, ""), ("", other), ("", "")]:
                with patch.dict(os.environ, PROBE_PRIMARY=str(first), PROBE_FALLBACK=str(fallback),
                                PROBE_OTHER=str(profiles / "ProPhoto.icm")):
                    check([d, *report])


if __name__ == "__main__":
    with TemporaryDirectory(prefix="probraw-tools-") as folder, chdir(folder):
        verify(Path.cwd())

