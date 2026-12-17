"""Compile and verify a machine-local pair of ProbRAW binaries. No installation."""
import argparse
import hashlib
from pathlib import Path
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
WIN = os.name == "nt"
EXT = ".exe" if WIN else ""


def bundle_sdk(folder):
    """Ship the C ABI that both executables pin by SDK version and digest."""
    import c2pa
    import importlib.metadata

    pair = (importlib.metadata.version("c2pa-python"), str(c2pa.sdk_version()))
    if pair not in {("0.32.3", "0.80.0"), ("0.39.1", "0.92.4")}:
        raise SystemExit(f"Unsupported C2PA ABI {pair}")
    library = Path(c2pa.__file__).resolve().parent / "libs"
    name = {"win32": "c2pa_c.dll", "darwin": "libc2pa_c.dylib"}.get(sys.platform, "libc2pa_c.so")
    dest = folder / "c2pa"
    dest.mkdir()
    shutil.copy2(library / name, dest / name)
    shutil.copyfile(ROOT / "rust/c2pa-io/LICENSE-APACHE", dest / "LICENSE-APACHE")
    (dest / "NOTICE").write_text(
        f"C2PA C FFI and c2pa-rs {pair[1]} · c2pa-python {pair[0]}\n"
        "Content Authenticity Initiative contributors\n"
        "https://github.com/contentauth/c2pa-rs\n"
        "https://github.com/contentauth/c2pa-python\n"
        "MIT OR Apache-2.0\n", encoding="utf-8", newline="\n"
    )


def release_hashes(folder):
    manifest = folder / "SHA256SUMS"
    rows = []
    for file in sorted(folder.rglob("*")):
        if file.is_file() and file != manifest:
            with file.open("rb") as stream:
                digest = hashlib.file_digest(stream, "sha256").hexdigest()
            rows.append(f"{digest}  {file.relative_to(folder).as_posix()}\n")
    manifest.write_text("".join(rows), encoding="utf-8", newline="\n")


def run(*args, env, quiet=False):
    proc = subprocess.run(args, cwd=ROOT, env=env, capture_output=True,
                          creationflags=subprocess.CREATE_NO_WINDOW if WIN else 0)
    if not quiet or proc.returncode:
        print(proc.stdout.decode("utf-8", errors="replace"), end="", flush=True)
    if proc.returncode:
        print(proc.stderr.decode("utf-8", errors="replace"), file=sys.stderr)
    proc.check_returncode()
    return proc.stdout.decode("utf-8").strip() if quiet else None


def verify_jpeg(folder):
    """Old scalar builds produce different pixels on recoverable JPEG streams."""
    header = folder / "jconfig.h"
    definitions = {}
    if header.is_file():
        for line in header.read_text(encoding="utf-8").splitlines():
            fields = line.split()
            if len(fields) == 3 and fields[0] == "#define":
                definitions[fields[1]] = fields[2]
    required = {
        "JPEG_LIB_VERSION": "80",
        "LIBJPEG_TURBO_VERSION": "3.1.4",
        "WITH_SIMD": "1",
    }
    missing = [k for k, value in required.items() if definitions.get(k) != value]
    if missing:
        raise SystemExit(
            f"{header} incompatible ({', '.join(missing)}). "
            "Recompile con python rust/build_native_deps.py y elija el directorio "
            "resultante en PROBRAW_JPEG_BUILD."
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--nef", action="store_true", help="also test the full-resolution NEF")
    parser.add_argument("--debug", action="store_true")
    parser.add_argument("--bundle-qt",action="store_true",help="Linux: stage the same Qt runtime as the Python reference")

    parser.add_argument("--standalone", action="store_true", help="omit the Python fallback from the packaged CLI")
    parser.add_argument("--cli-sha256", help="reuse the tested CLI in target only if its digest matches")
    parser.add_argument("--cli-source", type=Path, help="reuse a specific CLI from an earlier build with --cli-sha256")
    opts = parser.parse_args()
    if opts.nef and not (ROOT / "testdata/raw/batch/AMG_20190709_TRASIEGO_0004.NEF").is_file():
        parser.error("--nef requiere el NEF original en testdata/raw/batch/AMG_20190709_TRASIEGO_0004.NEF")
    if opts.cli_source and not opts.cli_sha256:
        parser.error("--cli-source requires --cli-sha256")
    if opts.bundle_qt and sys.platform != "linux":
        parser.error("--bundle-qt solo se admite para Linux")
    mode = "debug" if opts.debug else "release"
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("ICC_", "PROBRAW_", "NEXORAW_", "RUST_ANYTHING_", "QT_PLUGIN_"))}
    env.pop("CARGO_TARGET_DIR", None)
    deps = Path(os.environ.get("PROBRAW_NATIVE_DEPS", ROOT / "rust/target/native-deps")).resolve()
    jpeg = Path(os.environ.get("PROBRAW_JPEG_BUILD", deps / "jpeg")).resolve()
    env["PROBRAW_JPEG_BUILD"] = str(jpeg)
    if not (jpeg / "libturbojpeg.a").is_file() or not (deps / "cv/lib").is_dir():
        raise SystemExit("Build the native JPEG and chart libraries first with python rust/build_native_deps.py")
    if opts.standalone:
        verify_jpeg(jpeg)
    if "PROBRAW_PILLOW_MAJOR" in os.environ:
        major = os.environ["PROBRAW_PILLOW_MAJOR"]
        if not major.isascii() or not major.isdigit() or not 1 <= int(major) <= 999:
            parser.error("PROBRAW_PILLOW_MAJOR debe indicar la versión mayor de Pillow")
        env["PROBRAW_PILLOW_MAJOR"] = major
    from build_native_deps import fft_headers
    fft_headers(deps, offline=True)
    env["PROBRAW_NATIVE_DEPS"] = str(deps)
    if os.environ.get("PROBRAW_NATIVE_QT_LIB_DIR"):
        env["PROBRAW_NATIVE_QT_LIB_DIR"] = os.environ["PROBRAW_NATIVE_QT_LIB_DIR"]
    if "PROBRAW_QT_COMPILER" in os.environ:
        env["PROBRAW_QT_COMPILER"] = os.environ["PROBRAW_QT_COMPILER"]
    env.pop("QT_QPA_PLATFORM_PLUGIN_PATH", None)
    env.update(PYO3_PYTHON=sys.executable, PYTHONPATH=str(ROOT / "src"), PYTHONUTF8="1",
               PYTHONDONTWRITEBYTECODE="1", QT_QPA_PLATFORM="offscreen", ICC_DETERMINISTIC="1")
    qmake = env.get("QMAKE") or shutil.which("qmake6") or shutil.which("qmake")
    if not qmake:
        raise SystemExit("Set QMAKE to the Qt 6 qmake executable")
    qt = Path(run(qmake, "-query", "QT_INSTALL_BINS", env=env, quiet=True))
    sdk = dict(env, QMAKE=qmake)
    paths = [qt]
    if sdk.get("PROBRAW_QT_COMPILER"):
        paths.append(Path(sdk["PROBRAW_QT_COMPILER"]))
    sdk["PATH"] = os.pathsep.join([*(str(p) for p in paths), env["PATH"]])
    base = ROOT / "rust/target"
    base.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="probraw-build-") as home:
        for variables in (env, sdk):
            variables["PROBRAW_HOME"] = home
        out = Path(tempfile.mkdtemp(prefix=f"local-{mode}-", dir=base))
        for crate, name, variables in [("app", "probraw-local", env), ("desktop", "probraw-desktop", sdk)]:
            root = ROOT / "rust" / crate
            reuse = crate == "app" and opts.cli_sha256
            if not reuse:
                run("cargo", "build", "--locked", "--manifest-path", root / "Cargo.toml",
                    *([] if opts.debug else ["--release"]),
                    *(["--features","standalone"] if opts.standalone else []), env=variables)
            source = root / "target" / mode / (name + EXT)
            if reuse and opts.cli_source:
                source = opts.cli_source
            target = shutil.copy2(source, out / (name + EXT))
            if reuse:
                with open(target, "rb") as stream:
                    if hashlib.file_digest(stream, "sha256").hexdigest() != opts.cli_sha256.lower():
                        raise SystemExit("The prebuilt CLI does not match the requested SHA-256")
        bundle_sdk(out)
        from native_libraries import bundle
        bundle(out)
        shutil.copyfile(deps / "pocketfft/LICENSE.md", out / "native/notices/pocketfft-LICENSE.md")
        cli, gui = (out / (n + EXT) for n in ("probraw-local", "probraw-desktop"))
        plugins = Path(run(qmake, "-query", "QT_INSTALL_PLUGINS", env=sdk, quiet=True))
        if WIN:
            run(qt / "windeployqt.exe", "--release", "--no-translations", "--no-compiler-runtime",
                "--dir", out, gui, env=sdk)
            compiler = Path(shutil.which("g++.exe", path=sdk["PATH"])).parent
            for dll in ("libgcc_s_seh-1.dll", "libstdc++-6.dll", "libwinpthread-1.dll"):
                shutil.copy2(compiler / dll, out)
            for name in ("qoffscreen.dll", "qwindows.dll"):
                (out / "platforms").mkdir(exist_ok=True)
                shutil.copy2(plugins / "platforms" / name, out / "platforms")
        elif opts.bundle_qt:
            from plataformas.linux_qt import deploy
            deploy(out)
            # Test the relocatable runtime, never the Qt installation used by qmake.
            for key in ("LD_LIBRARY_PATH","PROBRAW_NATIVE_QT_LIB_DIR","QT_PLUGIN_PATH","QT_QPA_PLATFORM_PLUGIN_PATH"):
                env.pop(key,None)
        else:
            env["QT_PLUGIN_PATH"] = str(plugins)
            env["QT_QPA_PLATFORM_PLUGIN_PATH"] = str(plugins / "platforms")
        env.update(PROBRAW_NATIVE_CLI=str(cli), PROBRAW_NATIVE_GUI=str(gui), PROBRAW_NATIVE_ONLY="1")
        run(sys.executable, "rust/fixtures/check_native.py", cli, env=env)
        run(sys.executable, "rust/desktop/tests/verify.py", "--balance", *(["--nef"] if opts.nef else []), env=env)
        run(sys.executable, "rust/desktop/tests/inspector.py", env=env)
        run(sys.executable, "rust/desktop/tests/sessions.py", env=env)
        if opts.standalone:
            run(sys.executable, "rust/revelado/independent.py", cli,
                *(["--nef"] if opts.nef else []), env=env)
        else:
            run(sys.executable, "rust/fixtures/check_release.py", cli, env=env)
        release_hashes(out)
        print(f"Verified local build in {out}")


if __name__ == "__main__":
    main()
