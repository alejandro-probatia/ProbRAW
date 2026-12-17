"""Run the NEF through each implementation in isolation and compare all outputs."""
from pathlib import Path
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
import difflib

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "testdata/raw/batch/AMG_20190709_TRASIEGO_0004.NEF"
RECIPE = ROOT / "testdata/recipes/scientific_recipe.yml"
BIN = Path(os.getenv("PROBRAW_NATIVE_CLI", ROOT / "rust/app/target/debug" /
                     ("probraw-local.exe" if os.name == "nt" else "probraw-local")))


def digest(file):
    with file.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main():
    with tempfile.TemporaryDirectory(prefix="probraw-raw-") as folder:
        work = Path(folder)
        env = {k: v for k,v in os.environ.items() if not k.startswith(("PROBRAW_","RUST_ANYTHING_","ICC_","NEXORAW_"))}
        env.update(ICC_DETERMINISTIC="1", PROBRAW_HOME=folder, PYTHONUTF8="1", PYTHONPATH=str(ROOT/"src"))
        native = dict(env, RUST_ANYTHING_FALLBACK_LOG=str(work/"fallback.log"),
                      PROBRAW_NATIVE_ONLY="1")
        # The CLI must run with no Python executable on the search path.
        for name in ("exiftool","git"):
            exe = shutil.which(name)
            if exe and not Path(exe).is_absolute():
                raise RuntimeError(exe)
        native["PATH"] = os.pathsep.join(d for d in env["PATH"].split(os.pathsep)
                                         if d and not shutil.which("python", path=d))
        if shutil.which("python", path=native["PATH"]):
            raise RuntimeError("Unexpected python executable in isolated PATH")
        print("No python command in native PATH")
        for args in [["raw-info",RAW],["develop",RAW,"--recipe",RECIPE,"--out","out.tif","--audit-linear","audit.tif"]]:
            ref=subprocess.run([sys.executable,"-m","probraw",*args],env=env,cwd=work,capture_output=True,check=True)
            files={}
            for name in ("out.tif","audit.tif"):
                p=work/name
                if p.exists():
                    files[name]=digest(p)
                    p.unlink()
            got=subprocess.run([BIN,*args],env=native,cwd=work,capture_output=True)
            if got.returncode or got.stdout != ref.stdout or got.stderr != ref.stderr:
                print(got.returncode,got.stderr[:300])
                print("".join(difflib.unified_diff(ref.stdout.decode().splitlines(True),
                    got.stdout.decode().splitlines(True)))[:1800])
                raise SystemExit("Run did not match reference")
            if (work/"fallback.log").read_bytes():
                raise SystemExit("Native test delegated to original")
            for name, expected in files.items():
                if digest(work/name)!=expected:
                    raise SystemExit(f"Different output {name}")
            print(args[0],"matches stdout, stderr, exit and files without Python",files)


if __name__ == "__main__":
    main()
