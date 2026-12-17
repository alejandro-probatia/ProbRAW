"""Verify cache invalidation from the real preferences dialog, with synthetic images."""

import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image
from serie import ROOT, digest, images, native_env

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "rust/configuracion"))
import sonda

PROBE = (
    sonda.OUT
    / "release"
    / ("probraw-desktop.exe" if os.name == "nt" else "probraw-desktop")
)


def test(out):
    cli = Path(os.environ["PROBRAW_NATIVE_CLI"]).resolve(strict=True)
    with tempfile.TemporaryDirectory(prefix="ProbRAW caché ") as tmp:
        work = Path(tmp)
        home = work / ".probraw"
        home.mkdir()
        (home / ".qa-private").touch()
        jpg = work / "Foto.jpg"
        jpg.write_bytes(dict(images())["cmyk"])
        with Image.open(jpg) as im:
            for ext in ["png", "tiff"]:
                im.convert("RGB").save(work / ("Foto." + ext))
        before = {p.name: digest(p.read_bytes()) for p in work.glob("Foto.*")}
        cache = home / "ProbRAW/preview-v1/raster-v1"
        cache.mkdir(parents=True)
        other = cache / "mediciones.npy"
        other.write_bytes(b"keep")
        env = native_env(work)
        env.update(
            PROBRAW_NATIVE_CLI=str(cli),
            PROBRAW_HOME=home.as_posix(),
            HOME=work.as_posix(),
            USERPROFILE=work.as_posix(),
            XDG_CACHE_HOME=str(work / "cache"),
            XDG_CONFIG_HOME=str(work / "xdg"),
            LOCALAPPDATA=str(home),
            QT_QPA_PLATFORM="offscreen",
            QT_SCALE_FACTOR="1",
            PROBRAW_PERFORMANCE_CONFIG=str(work / "performance.json"),
            ICC_DETERMINISTIC="1",
            ICC_ENABLE_ROTATION="0",
        )
        if os.name == "nt":
            env.update(
                QT_PLUGIN_PATH=str(cli.parent),
                QT_QPA_PLATFORM_PLUGIN_PATH=str(cli.parent / "platforms"),
            )
        else:
            env.update(
                LD_LIBRARY_PATH=str(cli.parent / "qt/lib"),
                QT_PLUGIN_PATH=str(cli.parent / "qt/plugins"),
                QT_QPA_PLATFORM_PLUGIN_PATH=str(cli.parent / "qt/plugins/platforms"),
            )
        dest = work / "qa"
        dest.mkdir()
        proc = subprocess.run(
            [PROBE, "--check-layout-offscreen", work, "1440x900", dest],
            env=env,
            cwd=work,
            capture_output=True,
            timeout=140,
            check=False,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        assert not proc.returncode, (proc.returncode, proc.stderr[-620:])
        assert before == {n: digest((work / n).read_bytes()) for n in before}
        assert other.read_bytes() == b"keep"
        result = json.loads((dest / "report.json").read_bytes())
        result.update(
            originals=before,
            other_preserved=True,
            cli=digest(cli.read_bytes()),
            probe=digest(PROBE.read_bytes()),
        )
        print(
            {k: v for k, v in result.items() if k not in ("originals", "probe", "cli")}
        )
        with out.open("x", encoding="utf-8", newline="\n") as f:
            json.dump(result, f, indent=2, ensure_ascii=False)
            f.write("\n")
        assert (
            result["cold"] == [False] * 3
            and result["warm"] == result["reuse"] == [True] * 3
        )
        assert result["before"] == result["cancelled"] == result["final"] == 3
        assert result["after"] == 0 and result["regenerated"] == [False] * 3


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O")
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--build", action="store_true")
    args.add_argument("out", nargs="?", type=Path)
    opt = args.parse_args()
    if opt.build:
        sonda.HERE = HERE
        sonda.build()
    if opt.out:
        test(opt.out.resolve())
