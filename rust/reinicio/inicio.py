"""Compare fresh processes using the same Qt INI and a disposable project."""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image
from PySide6 import QtCore

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
sys.path[:0] = [str(RUST), str(RUST.parent / "src")]
from camara.recoger import changes, images

from probraw import session

WINDOWS = os.name == "nt"
EXT = ".exe" if WINDOWS else ""
PROBE = RUST / "target/functional-inicio/release" / ("probraw-desktop" + EXT)
SCREENS = ["sesion", "ajustar", "cola"]
TYPES = [
    "guardar",
    "reiniciar",
    "cruzada",
    "carpeta",
    "perdida",
    "temporal",
    "invalida",
    "antigua",
    "enfoque",
    "paneles",
]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def store(path, data):
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )


def prefs(path):
    return QtCore.QSettings(str(path), QtCore.QSettings.IniFormat)


def read_settings(src, work):
    # A new filename prevents reuse of an in-process QSettings cache.
    if not src.is_file():
        return {}
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        path = Path(tmp) / "lectura.ini"
        shutil.copyfile(src, path)
        config = prefs(path)
        doc = {}
        for k in config.allKeys():
            v = config.value(k)
            if isinstance(v, QtCore.QByteArray):
                doc[k] = hashlib.sha256(bytes(v)).hexdigest()
            elif k == "session/recent_roots":
                doc[k] = json.loads(v)
            elif k in {"view/histogram_clip_witness", "view/image_clip_overlay"}:
                doc[k] = str(v).lower()
            else:
                doc[k] = str(v)
        del config
        return doc


def fixture(home):
    root = home / "Proyecto ñ"
    src = root / "01_ORG"
    names = ["01_Azul.png", "02_Verde.png"]
    session.create_session(
        root,
        name="Óptica y color",
        illumination_notes="D50",
        capture_notes="Serie A",
        queue=[{"source": str(src / file), "status": "pending"} for file in names],
    )
    for n, name in enumerate(names):
        Image.new("RGB", (96, 72), ((n + 1) * 20, 80 + n * 40, 185)).save(src / name)
    (home / "Personal").mkdir()
    (home / ".qa-reinicio").touch()
    return root


def compare_image(folder, name):
    paths = [folder / f"{side}-{name}.png" for side in ("python", "rust")]
    with Image.open(paths[0]) as p, Image.open(paths[1]) as r:
        if p.size != r.size:
            return {
                "dimensions": [list(p.size), list(r.size)],
                "python": sha(paths[0]),
                "rust": sha(paths[1]),
                "pixels": None,
                "dimensions_differ": True,
            }
    return images(folder, name)


def launch(work, home, out, side, step, settings, cli, clock=None):
    env = {
        k: v
        for k, v in os.environ.items()
        if not k.startswith(
            ("PROBRAW_", "NEXORAW_", "QT_", "RUST_ANYTHING_", "LD_", "PYTHON", "ICC_")
        )
    }
    env.pop("QA_CONTROL_TIME", None)
    if clock:
        env["QA_CONTROL_TIME"] = clock
    local = work / step / ("control" if clock else side)
    assert local.is_relative_to(work) and (home / ".qa-reinicio").is_file()
    local.mkdir(parents=True)
    env.update(
        QA_STEP=step,
        QA_OUT=str(out),
        USERPROFILE=str(home),
        HOME=str(home),
        APPDATA=str(local),
        LOCALAPPDATA=str(local),
        XDG_CACHE_HOME=str(local),
        XDG_CONFIG_HOME=str(local),
        PROBRAW_HOME=str(local / ".probraw"),
        PROBRAW_SETTINGS_DIR=str(settings),
        PROBRAW_PERFORMANCE_CONFIG=str(local / "performance.json"),
        TMP=str(work / "temp"),
        TEMP=str(work / "temp"),
        TMPDIR=str(work / "temp"),
        QT_QPA_PLATFORM="offscreen",
        QT_SCALE_FACTOR="1",
        PROBRAW_NATIVE_ONLY="1",
        RUST_ANYTHING_FALLBACK_LOG=str(local / "trace"),
        ICC_DETERMINISTIC="1",
        OPENBLAS_NUM_THREADS="1",
        C2PA_TIMESTAMP_URL="http://127.0.0.1:1/stamp",
    )
    if side == "python":
        env.update(
            PYTHONPATH=str(RUST.parent / "src"),
            PYTHONDONTWRITEBYTECODE="1",
            PYTHONUTF8="1",
        )
        cmd = [sys.executable, HERE / "referencia.py"]
    else:
        env.update(PROBRAW_NATIVE_CLI=str(cli))
        if WINDOWS:
            env.update(
                PATH=str(cli.parent) + os.pathsep + env["PATH"],
                QT_PLUGIN_PATH=str(cli.parent),
                QT_QPA_PLATFORM_PLUGIN_PATH=str(cli.parent / "platforms"),
            )
        else:
            env.update(
                LD_LIBRARY_PATH=str(cli.parent / "qt/lib"),
                QT_PLUGIN_PATH=str(cli.parent / "qt/plugins"),
                QT_QPA_PLATFORM_PLUGIN_PATH=str(cli.parent / "qt/plugins/platforms"),
            )
        cmd = [PROBE]
    p = subprocess.run(
        cmd,
        cwd=work,
        env=env,
        check=False,
        capture_output=True,
        timeout=60,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    assert p.returncode == 0, (side, step, p.returncode, p.stderr[-1350:])
    assert not (local / "trace").exists() or not (local / "trace").stat().st_size
    return json.loads((out / (side + ".json")).read_bytes())


def clean(v, work):
    if isinstance(v, str):
        return v.replace(str(work), "$ROOT").replace(work.as_posix(), "$ROOT")
    if isinstance(v, list):
        return [clean(item, work) for item in v]
    if isinstance(v, dict):
        return {k: clean(item, work) for k, item in v.items()}
    return v


def run(out, steps):
    cli = Path(os.environ["PROBRAW_NATIVE_CLI"]).resolve(strict=True)
    gui = Path(os.environ["PROBRAW_NATIVE_GUI"]).resolve(strict=True)
    out.mkdir(parents=True)
    result = {"cli": sha(cli), "desktop": sha(gui), "probe": sha(PROBE), "cases": {}}
    with tempfile.TemporaryDirectory(dir=out.parent, prefix="inicio-") as tmp:
        work = Path(tmp).resolve()
        home = work / "Cuenta"
        root = fixture(home)
        tmpdir = work / "temp"
        tmpdir.mkdir()
        originals = {p: sha(p) for p in (root / "01_ORG").iterdir()}
        manifest = session.session_file_path(root)
        initial = manifest.read_bytes()
        cache = root / "00_configuraciones/work/cache/thumbnails"
        assert cache.resolve().is_relative_to(root)

        def prepare_cache(step, side, writer=None):
            # All data live below this temporary root. Preserve the cache for
            # each launch, including the other program's cold-start output.
            if cache.exists():
                cache.rename(work / (step + "-" + side + "-previous"))
            if writer:
                shutil.copytree(work / ("cache-" + writer), cache)

        def tiles():
            result = {}
            for p in sorted(cache.glob("*/*.png")):
                with Image.open(p) as im:
                    result[p.relative_to(cache).as_posix()] = [
                        list(im.size),
                        hashlib.sha256(im.convert("RGB").tobytes()).hexdigest(),
                    ]
            return result

        prefs_dir = work / "ajustes"
        pref = prefs_dir / "ProbRAW/ProbRAW.ini"
        legacy = pref.with_name("Desktop.ini")
        pref.parent.mkdir(parents=True)
        for step in steps:
            directory = out / step
            directory.mkdir()
            case = {}
            docs = {}
            for side in ("python", "rust"):
                for file in (pref, legacy):
                    file.unlink(missing_ok=True)
                manifest.write_bytes(initial)
                writer = None
                if step in ("reiniciar", "cruzada"):
                    writer = (
                        side
                        if step == "reiniciar"
                        else ("rust" if side == "python" else "python")
                    )
                    saved = out / "guardar"
                    for file in (pref, legacy):
                        copy = saved / (writer + "-" + file.name)
                        if copy.exists():
                            shutil.copyfile(copy, file)
                    manifest.write_bytes(
                        (saved / (writer + "-session.json")).read_bytes()
                    )
                elif step == "paneles":
                    saved = out / "enfoque"
                    shutil.copyfile(saved / (side + "-" + pref.name), pref)
                elif step != "guardar":
                    cfg = prefs(pref)
                    folder = home / "Personal"
                    prior = home / "No existe"
                    if step == "perdida":
                        folder = home / "Descartada"
                    if step == "temporal":
                        prior = tmpdir / "proyecto"
                        if not prior.exists():
                            session.create_session(prior, name="Temporal")
                        folder = tmpdir
                    if step == "invalida":
                        prior = home / "Ilegible"
                        bad = prior / "00_configuraciones/session.json"
                        bad.parent.mkdir(parents=True, exist_ok=True)
                        bad.write_bytes(b"{")
                    if step == "antigua":
                        prior = root
                        folder = root
                        data = json.loads(initial)
                        data["state"]["tiff_maxworkers"] = 3
                        store(manifest, data)
                    cfg.setValue("browser/last_dir", str(folder))
                    cfg.setValue("session/last_root", str(prior))
                    cfg.setValue("layout/version", 4)
                    cfg.setValue("layout/raw_splitter", QtCore.QByteArray(b"invalid"))
                    cfg.setValue(
                        "view/thumbnail_size", "mal" if step == "perdida" else "250"
                    )
                    cfg.setValue("view/histogram_clip_witness", "false")
                    cfg.setValue("view/image_clip_overlay", "yes")
                    cfg.sync()
                    assert cfg.status() == QtCore.QSettings.NoError
                    del cfg
                prepare_cache(step, side, writer)
                if side == "python":
                    input_settings = {
                        p: p.read_bytes() for p in (pref, legacy) if p.is_file()
                    }
                    input_session = manifest.read_bytes()
                    input_writer = writer
                start = sha(manifest)
                original_tiles = tiles()
                state = launch(work, home, directory, side, step, prefs_dir, cli)
                assert all(sha(file) == digest for file, digest in originals.items())
                if step == "invalida":
                    assert bad.read_bytes() == b"{"
                for file in (pref, legacy, manifest):
                    if file.exists():
                        shutil.copyfile(file, directory / (side + "-" + file.name))
                docs[side] = json.loads(manifest.read_bytes())
                if step == "guardar":
                    shutil.copytree(cache, work / ("cache-" + side))
                case[side] = {
                    "state": state,
                    "settings": read_settings(pref, work),
                    "ini": sha(pref),
                    "initial": start,
                    "before": original_tiles,
                    "after": tiles(),
                    "workers": docs[side].get("state", {}).get("tiff_maxworkers"),
                    "session": sha(manifest),
                }
            case["screens"] = {key: compare_image(directory, key) for key in SCREENS}
            case["session_differences"] = list(changes(docs["python"], docs["rust"]))
            if step in ("guardar", "reiniciar", "cruzada", "antigua"):
                # Re-run the unmodified Python UI, substituting only the
                # reference clock. The originals above remain untouched.
                prepare_cache(step, "control", input_writer)
                for file in (pref, legacy):
                    file.unlink(missing_ok=True)
                for file, raw in input_settings.items():
                    file.write_bytes(raw)
                manifest.write_bytes(input_session)
                assert (
                    sha(manifest) == case["python"]["initial"]
                    and tiles() == case["python"]["before"]
                )
                ctrl = directory / "control"
                ctrl.mkdir()
                observed = launch(
                    work,
                    home,
                    ctrl,
                    "python",
                    step,
                    prefs_dir,
                    cli,
                    docs["rust"]["metadata"]["updated_at"],
                )
                shutil.copyfile(manifest, ctrl / "python-session.json")
                case["control"] = {
                    "session": sha(manifest),
                    "state": observed == case["python"]["state"],
                    "settings": read_settings(pref, work) == case["python"]["settings"],
                    "ini": sha(pref),
                    "tiles": tiles() == case["python"]["after"],
                }
            for name in ("state", "settings", "before", "after"):
                case[name + "_differences"] = list(
                    changes(case["python"][name], case["rust"][name])
                )
            result["cases"][step] = clean(case, work)
            store(out / "inicio.json", result)
            print(
                step,
                "RGB",
                [v["pixels"] for v in case["screens"].values()],
                "states",
                case["state_differences"],
                "settings",
                case["settings_differences"],
                "session",
                case["session_differences"][:8],
                "ini",
                case["python"]["ini"] == case["rust"]["ini"],
                "tiles",
                len(case["after_differences"]),
                "clock",
                case.get("control", {}).get("session") == case["rust"]["session"]
                if "control" in case
                else "-",
                flush=True,
            )
    return int(
        any(
            c["python"] != c["rust"]
            or any(s["pixels"] != 0 for s in c["screens"].values())
            for c in result["cases"].values()
        )
    )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O")
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("out", type=Path)
    args.add_argument("--steps", nargs="+", choices=TYPES, default=TYPES)
    parsed = args.parse_args()
    raise SystemExit(run(parsed.out.resolve(), parsed.steps))
