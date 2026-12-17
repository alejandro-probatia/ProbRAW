"""Pruebas diferenciales en procesos aislados, sin ventanas visibles."""

import hashlib
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
from PIL import Image, features

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "rust/desktop/tests"), str(ROOT / "src")]
CHART = ROOT / "testdata/charts/synthetic_colorchecker.tiff"
REFERENCE = ROOT / "testdata/references/colorchecker24_reference.json"


def sha(blob):
    return hashlib.sha256(blob).hexdigest()


def content(base):
    return {
        p.relative_to(base).as_posix(): sha(p.read_bytes())
        for p in sorted(base.rglob("*"))
        if p.is_file()
    }


def dump(path, value):
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )


def fixture(base):
    folder = base / "in"
    folder.mkdir()
    with Image.open(CHART) as chart:
        card = chart.convert("RGB")
    card.save(folder / "carta.JPG", quality=95, subsampling=0)
    y, x = np.indices((91, 139), dtype=np.int32)
    rgb = np.stack(
        [(x * 17 + y * 3) % 256, (x * x + y * 5) % 256, (9 * x + y * y) % 256], axis=2
    ).astype("uint8")
    photo = Image.fromarray(rgb)
    photo.save(folder / "Ñ prueba.JpEg", quality=83, subsampling=2, progressive=True)
    photo.convert("L").save(folder / "gris.jpg", quality=95)
    cmyk = np.concatenate(
        [rgb, ((x * 5 + y * 29) % 256).astype("uint8")[..., None]], axis=-1
    )
    Image.frombytes("CMYK", photo.size, cmyk.tobytes()).save(
        folder / "tinta.jpeg", quality=93
    )
    exif = Image.Exif()
    exif[274] = 6
    photo.save(folder / "giro.jpg", quality=91, subsampling=1, exif=exif)
    card.save(folder / "par.png")
    (base / "mal 'ñ.jpg").write_bytes(b"image invalid bytes")
    (base / "corte.jpeg").write_bytes((folder / "carta.JPG").read_bytes()[:-2])
    (base / "resto.jpg").write_bytes((folder / "carta.JPG").read_bytes()[:-1])
    (base / "r.json").write_bytes(b"{}")
    dump(
        base / "s.json",
        {"output_space": "srgb", "output_linear": False, "tone_curve": "srgb"},
    )
    for p in folder.iterdir():
        dump(
            base / (p.stem + ".roi"),
            {
                "path": "in/" + p.name,
                "display_roi": [7, 9, 65, 58],
                "display_dimensions": [720, 480],
                "padding": 4,
                "recipe": {"exposure_compensation": 0.4},
            },
        )
    (base / "malo").mkdir()
    (base / "malo/error.jpg").write_bytes(b"broken")
    (base / "bad.NEF").write_bytes(b"fake")
    mixed = base / "mixto"
    mixed.mkdir()
    shutil.copyfile(folder / "gris.jpg", mixed / "01.JPG")
    shutil.copyfile(base / "malo/error.jpg", mixed / "02.jpeg")
    shutil.copyfile(folder / "par.png", mixed / "03.png")
    for n, p, r in [
        ("fallo", "malo/error.jpg", {}),
        ("no", "missing.jpg", {}),
        ("invalida", "in/carta.JPG", {"wrong": 1}),
        ("nef", "bad.NEF", {}),
        ("nada", "falta.NEF", {}),
        ("simple", "in/carta.JPG", {}),
    ]:
        dump(
            base / (n + ".roi"),
            {"path": p, "display_roi": [0, 3, 111, 12], "recipe": r},
        )
    shutil.copyfile(REFERENCE, base / "reference.json")
    return [p.name for p in sorted(folder.iterdir())]


def schedule(files):
    for name in files:
        stem = Path(name).stem
        yield (
            "imagen-" + stem,
            [
                "develop",
                "in/" + name,
                "--recipe",
                "r.json",
                "--out",
                stem + ".tif",
                "--audit-linear",
                stem + "-lineal.tiff",
            ],
        )
        yield "mtf-" + stem, ["mtf-roi-worker", stem + ".roi", stem + ".npz"]
    for name in ["mal 'ñ.jpg", "corte.jpeg", "resto.jpg"]:
        yield (
            "error-" + name,
            ["develop", name, "--recipe", "r.json", "--out", "bad.tif"],
        )
    for p in ["carta.JPG", "par.png"]:
        ext = Path(p).suffix
        for auto in [False, True]:
            prefix = ("auto" if auto else "manual") + ext
            yield (
                "detectar-" + prefix,
                [
                    "detect-chart",
                    "in/" + p,
                    "--out",
                    prefix + ".json",
                    "--preview",
                    prefix + ".png",
                ]
                + (
                    []
                    if auto
                    else ["--manual-corners", "0,0", "719,0", "719,479", "0,479"]
                ),
            )
            yield (
                "muestrear-" + prefix,
                [
                    "sample-chart",
                    "in/" + p,
                    "--detection",
                    prefix + ".json",
                    "--reference",
                    "reference.json",
                    "--out",
                    prefix + ".samples.json",
                ],
            )
    yield "error-carta", ["detect-chart", "malo/error.jpg", "--out", "mal.json"]
    yield "error-ausente", ["detect-chart", "ausente.jpg", "--out", "mal.json"]
    yield (
        "error-relativa",
        ["develop", "./malo/error.jpg", "--recipe", "r.json", "--out", "bad.tif"],
    )
    for roi in ["fallo", "no", "invalida", "nef", "nada", "simple"]:
        yield (
            ("error-mtf-" if roi != "simple" else "mtf-") + roi,
            ["mtf-roi-worker", roi + ".roi", "result.npz"],
        )
    for folder in ("malo", "mixto"):
        yield (
            "error-lote-" + folder,
            [
                "batch-develop",
                folder,
                "--out",
                "error-lote-" + folder,
                "--workers",
                "1",
                "--no-c2pa",
                "--recipe",
                "s.json",
            ],
        )
    yield "info-sin-exiftool", ["raw-info", "in/carta.JPG"]
    yield "info", ["raw-info", "in/carta.JPG"]
    yield (
        "lote-sin-exiftool",
        [
            "batch-develop",
            "in",
            "--recipe",
            "s.json",
            "--out",
            "lote-sin-exiftool",
            "--workers",
            "2",
            "--no-c2pa",
        ],
    )
    yield "metadatos", ["metadata", "in/carta.JPG", "--no-c2pa"]
    yield (
        "lote",
        [
            "batch-develop",
            "in",
            "--recipe",
            "s.json",
            "--out",
            "lote",
            "--workers",
            "2",
            "--no-c2pa",
        ],
    )


def clock_reference(argv):
    # Un único trabajo por cliente permite suministrar la hora de la firma
    # correspondiente a cada imagen en el orden de entrada.
    from probraw.cli import main
    from probraw.provenance import probraw_proof

    times = iter(json.loads(os.environ["PAIR_SIGNATURE_TIMES"]))

    class ReferenceClock:
        @staticmethod
        def now(tz):
            return datetime.fromisoformat(next(times)).astimezone(tz)

    probraw_proof.datetime = ReferenceClock
    code = main(argv)
    if next(times, None) is not None:
        raise RuntimeError("Quedan horas sin utilizar")
    return code


def invoke(label, cmd, env, directory, logs):
    before = content(directory)
    if label == "metadatos" and os.name == "nt":
        # NTFS may refresh LastAccessTime on read. Give ExifTool the same
        # input timestamp for each process, before reading any output.
        source = directory / "in/carta.JPG"
        os.utime(source, ns=(1797336000000000000, source.stat().st_mtime_ns))
    p = subprocess.run(
        cmd,
        cwd=directory,
        capture_output=True,
        check=False,
        env=env,
        timeout=100,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    files = content(directory)
    changes = {
        k: files.get(k)
        for k in sorted(files.keys() | before.keys())
        if files.get(k) != before.get(k)
    }
    for stream in ("stdout", "stderr"):
        (logs / (label + "." + stream)).write_bytes(getattr(p, stream))
    result = {
        "code": p.returncode,
        "stdout": sha(p.stdout),
        "stderr": sha(p.stderr),
        "files": changes,
    }
    if p.returncode and not label.startswith("error-"):
        print(label, p.returncode, p.stderr[:150], flush=True)
    return result


def pair(label, a, b):
    diff = [k for k in ("code", "stdout", "stderr") if a[k] != b[k]]
    diff += sorted(
        k
        for k in a["files"].keys() | b["files"].keys()
        if a["files"].get(k) != b["files"].get(k)
    )
    print(label, "OK" if not diff else diff, flush=True)
    return {"python": a, "rust": b, "differences": diff}


def main():
    import verify

    target = Path(sys.argv[1]).resolve()
    target.mkdir(parents=True)
    seed = target / "seed"
    seed.mkdir()
    files = fixture(seed)
    inputs = content(seed)
    cli = Path(os.environ["PROBRAW_NATIVE_CLI"]).resolve(strict=True)
    gui = Path(os.environ["PROBRAW_NATIVE_GUI"]).resolve(strict=True)
    data = {
        "cli": sha(cli.read_bytes()),
        "desktop": sha(gui.read_bytes()),
        "libjpeg_turbo": features.version_feature("libjpeg_turbo"),
        "inputs": inputs,
        "commands": {},
        "editor": {},
    }
    env = dict(
        os.environ,
        PYTHONPATH=str(ROOT / "src"),
        PYTHONDONTWRITEBYTECODE="1",
        PYTHONUTF8="1",
        PROBRAW_HOME=str(target / "app"),
        PROBRAW_SETTINGS_DIR=str(target / "settings"),
        PROBRAW_PERFORMANCE_CONFIG=str(target / "performance.json"),
        PROBRAW_NATIVE_ONLY="1",
        QT_QPA_PLATFORM="offscreen",
        ICC_DETERMINISTIC="1",
        ICC_ENABLE_ROTATION="0",
        OPENBLAS_NUM_THREADS="1",
    )
    for k in tuple(env):
        if k.startswith("RUST_ANYTHING_") or k in ("LD_PRELOAD", "FAKETIME"):
            env.pop(k, None)
    bare = verify.gui_env(target)["PATH"]
    for exe in ("python", "python3"):
        bare = os.pathsep.join(
            d for d in bare.split(os.pathsep) if d and not shutil.which(exe, path=d)
        )
        if shutil.which(exe, path=bare):
            raise RuntimeError("Intérprete en PATH")
    if (
        os.name != "nt"
        and shutil.which("exiftool")
        and not shutil.which("exiftool", path=bare)
    ):
        tools = target / "tools"
        tools.mkdir()
        (tools / "exiftool").symlink_to(shutil.which("exiftool"))
        bare = str(tools) + os.pathsep + bare
    no_exif = os.pathsep.join(
        d for d in bare.split(os.pathsep) if not shutil.which("exiftool", path=d)
    )
    locations = {}

    def run(kind, label, args, times=None):
        folder, logs = locations[kind]
        if kind == "rust":
            launch = [cli]
            config = dict(env, PATH=bare)
            config.pop("PYTHONPATH", None)
        elif times is None:
            launch = [sys.executable, "-m", "probraw.cli"]
            config = env
        else:
            launch = [sys.executable, Path(__file__).resolve(), "--clock"]
            config = dict(env, PAIR_SIGNATURE_TIMES=json.dumps(times))
        if label.endswith("-sin-exiftool"):
            config = dict(config, PATH=no_exif)
        return invoke(label, launch + args, config, folder, logs)

    for client in ("python", "rust", "control"):
        locations[client] = (target / client, target / ("log-" + client))
        shutil.copytree(seed, target / client, copy_function=os.link)
        (target / ("log-" + client)).mkdir()
    for label, args in schedule(files):
        a, b = (run(k, label, args) for k in ("python", "rust"))
        data["commands"][label] = pair(label, a, b)
        if label.startswith("error-lote-"):
            for kind, item in [("python", a), ("rust", b)]:
                folder = target / kind / label
                item["directories"] = sorted(
                    p.relative_to(folder).as_posix()
                    for p in folder.rglob("*")
                    if p.is_dir()
                )
            if a["directories"] != b["directories"]:
                data["commands"][label]["differences"].append("directories")
            if label.endswith("-mixto") and b["code"] == 2:
                proof = target / "rust" / label / "01.tiff.probraw.proof.json"
                times = [json.loads(proof.read_bytes())["generated_at_utc"]]
                control = run("control", label, args, times)
                data.setdefault("control", {})[label] = pair(
                    label + "-control", control, b
                )
        if label.startswith("lote") and b["code"] == 0:
            batch = target / "rust" / label
            times = []
            for entry in json.loads((batch / "batch_manifest.json").read_bytes())[
                "entries"
            ]:
                times.append(
                    json.loads((batch.parent / entry["proof_path"]).read_bytes())[
                        "generated_at_utc"
                    ]
                )
            single = args.copy()
            single[single.index("--workers") + 1] = "1"
            control = run("control", label, single, times)
            data.setdefault("control", {})[label] = pair(label + "-control", control, b)
    for client, (folder, _) in locations.items():
        current = content(folder)
        if any(current.get(name) != digest for name, digest in inputs.items()):
            raise AssertionError("El proceso modificó los originales")
    dump(target / "result.json", data)
    for name in files:
        for balance in [False, True]:
            case = name + ("-wb" if balance else "")
            dest = target / ("editor-" + case)
            dest.mkdir()
            errors = verify.verify(case, seed / "in" / name, dest, balance=balance)
            data["editor"][case] = {
                "errors": errors,
                "files": {
                    f: sha((dest / f).read_bytes())
                    for f in (
                        "original.rgb",
                        "ajustada.rgb",
                        "ajustes.json",
                        "resultado.tiff",
                    )
                },
            }
            dump(target / "result.json", data)
    return int(
        any(row["differences"] for row in data["commands"].values())
        or any(row["errors"] for row in data["editor"].values())
        or not data.get("control")
        or len(data["control"]) != 3
        or any(row["differences"] for row in data["control"].values())
    )


if __name__ == "__main__":
    raise SystemExit(
        clock_reference(sys.argv[2:]) if sys.argv[1:2] == ["--clock"] else main()
    )
