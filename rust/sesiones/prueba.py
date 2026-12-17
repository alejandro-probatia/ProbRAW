"""Compare session controls and populated queues in isolated Qt windows."""

import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageChops

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT / "src"), str(HERE.parent / "configuracion")]
import sonda

from probraw.session import create_session, session_file_path

WIN = os.name == "nt"
PROBE = sonda.OUT / "release" / ("probraw-desktop.exe" if WIN else "probraw-desktop")
CLI = Path(os.environ["PROBRAW_NATIVE_CLI"]).resolve(strict=True)
STATES = ["abrir", "lista", "guardar", "recuperar", "cola"]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def launch(work, root, out, side):
    user = work / side
    home = user / ".probraw"
    home.mkdir(parents=True)
    (home / ".qa-private").touch()
    env = {
        k: v
        for k, v in os.environ.items()
        if not k.startswith(
            ("PROBRAW_", "NEXORAW_", "QT_", "RUST_ANYTHING_", "LD_", "PYTHON", "ICC_")
        )
    }
    env.update(
        PROBRAW_SETTINGS_DIR=str(user / "settings"),
        PROBRAW_HOME=home.as_posix(),
        USERPROFILE=user.as_posix(),
        HOME=user.as_posix(),
        LOCALAPPDATA=str(home),
        XDG_CACHE_HOME=str(home),
        XDG_CONFIG_HOME=str(user / "xdg"),
        QT_QPA_PLATFORM="offscreen",
        QT_SCALE_FACTOR="1",
        PROBRAW_PERFORMANCE_CONFIG=str(user / "performance.json"),
        NO_PROXY="127.0.0.1,localhost",
        no_proxy="127.0.0.1,localhost",
        ICC_DETERMINISTIC="1",
        ICC_ENABLE_ROTATION="0",
        OPENBLAS_NUM_THREADS="1",
    )
    if side == "python":
        env.update(
            PYTHONPATH=str(ROOT / "src"), PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1"
        )
        cmd = [sys.executable, HERE / "referencia.py", out, root]
    else:
        env.update(
            PROBRAW_NATIVE_CLI=str(CLI),
            PROBRAW_NATIVE_ONLY="1",
            RUST_ANYTHING_FALLBACK_LOG=str(user / "trace"),
        )
        if WIN:
            env.update(
                QT_PLUGIN_PATH=str(CLI.parent),
                QT_QPA_PLATFORM_PLUGIN_PATH=str(CLI.parent / "platforms"),
            )
        else:
            env.update(
                LD_LIBRARY_PATH=str(CLI.parent / "qt/lib"),
                QT_PLUGIN_PATH=str(CLI.parent / "qt/plugins"),
                QT_QPA_PLATFORM_PLUGIN_PATH=str(CLI.parent / "qt/plugins/platforms"),
            )
        cmd = [PROBE, "--check-layout-offscreen", root, "1440x900", out]
    p = subprocess.run(
        cmd,
        check=False,
        cwd=work,
        env=env,
        capture_output=True,
        timeout=420 if (root / ".qa-tiff").exists() else 140,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    assert p.returncode == 0, (side, p.returncode, p.stderr[-950:])
    assert not (user / "trace").exists() or not (user / "trace").stat().st_size
    return json.loads((out / (side + ".json")).read_bytes())


def fixture(root):
    root.mkdir()
    (root / ".qa-session").touch()
    src = root / "01_ORG/Toma ñ"
    src.mkdir(parents=True)
    dest = root / "02_DRV/Sala uno"
    dest.mkdir(parents=True)
    (root / "02_DRV/Exportar ñ").mkdir()
    chart = src / "subcarpeta"
    chart.mkdir()
    (chart / "excluir.nef").write_bytes(b"synthetic")
    (src / "notas.txt").write_text("outside")
    image = Image.new("RGB", (96, 64), (55, 187, 172))
    for file in ("01.TIF", "03.png", "02.JpEg"):
        image.save(src / file)
    image.save(root / "01_ORG/no-seleccionada.jpg")
    config = root / "00_configuraciones"
    config.mkdir()
    recipe = config / "base.yml"
    recipe.write_bytes(b"{}")
    create_session(
        root,
        name="Estudio",
        illumination_notes="D50",
        capture_notes="Primera toma",
        state={
            "batch_input_dir": str(src),
            "batch_output_dir": str(dest),
            "profile_charts_dir": str(src),
            "profile_output_path": str(config / "profiles/Perfil propio.icm"),
            "recipe_path": str(recipe),
            "batch_apply_adjustments": False,
            "tiff_maxworkers": 5,
            "tiff_compression": "zstd",
        },
    )
    return session_file_path(root)


def clean(value, work):
    if isinstance(value, str):
        return value.replace(str(work), "$ROOT").replace(work.as_posix(), "$ROOT")
    if isinstance(value, list):
        return [clean(v, work) for v in value]
    if isinstance(value, dict):
        return {k: clean(v, work) for k, v in value.items()}
    return value


def compare(out):
    out.mkdir(parents=True)
    result = {
        "cli": sha(CLI),
        "probe": sha(PROBE),
        "checks": {},
        "saved": {},
        "screens": {},
    }
    with tempfile.TemporaryDirectory(dir=out.parent, prefix="caso-") as tmp:
        work = Path(tmp).resolve()
        root = work / "Ensayo"
        config = fixture(root)
        initial = config.read_bytes()

        def inputs():
            return {
                p.relative_to(root).as_posix(): sha(p)
                for p in root.rglob("*")
                if p.is_file() and p != config
            }

        known = inputs()
        for side in ("python", "rust"):
            config.write_bytes(initial)
            result["checks"][side] = clean(launch(work, root, out, side), work)
            assert all(
                (root / f).is_file() and sha(root / f) == v for f, v in known.items()
            )
            payload = json.loads(config.read_bytes())
            saved = payload["state"]
            result["saved"][side] = clean(
                {
                    "metadata": {
                        k: payload["metadata"][k]
                        for k in ["name", "capture_notes", "illumination_notes"]
                    },
                    "queue": payload["queue"],
                    "state": {k: saved.get(k) for k in json.loads(initial)["state"]},
                },
                work,
            )
        result["originals"] = known
    for label in STATES:
        values = []
        record = {}
        for side in ("python", "rust"):
            png = out / (side + "-" + label + ".png")
            record[side] = sha(png)
            with Image.open(png) as im:
                values.append(im.convert("RGB"))
        a, b = values
        record["dimensions"] = [list(a.size), list(b.size)]
        if a.size == b.size:
            r, g, blue = ImageChops.difference(a, b).split()
            delta = ImageChops.lighter(r, ImageChops.lighter(g, blue))
            record.update(
                size=list(a.size),
                pixels=sum(delta.histogram()[1:]),
                bounds=delta.getbbox(),
            )
        else:
            record.update(size=None, pixels=-1, bounds=None)
        result["screens"][label] = record
        x, y = [result["checks"][k][label] for k in ("python", "rust")]
        assert x.keys() == y.keys()
        print(label, [k for k in x if x[k] != y[k]], record["pixels"], record["bounds"])
    print("persisted", result["saved"]["rust"] == result["saved"]["python"])
    with (out / "report.json").open("x", encoding="utf-8", newline="\n") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
        f.write("\n")
    return int(
        any(result[k]["python"] != result[k]["rust"] for k in ("saved", "checks"))
        or any(v["pixels"] for v in result["screens"].values())
    )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O")
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("out", type=Path)
    raise SystemExit(compare(args.parse_args().out.resolve()))
