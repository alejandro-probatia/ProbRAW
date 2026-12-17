"""Compare the beta, the earlier standalone build and the release on fresh DNG copies."""

import hashlib
import json
import shutil
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image

RUST = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RUST / "recorridos"))
from material import autonomous, call, environment


def cases():
    auto = {"white_balance_mode": "auto"}
    combo = {"denoise": "mild", "libraw_auto_bright": True}
    return {
        "fijo": {},
        "camara": {"white_balance_mode": "camera_metadata"},
        "auto": auto,
        "alias": {"white_balance_mode": "auto_wb"},
        "libraw": {"white_balance_mode": "libraw_auto"},
        "mixto": {"white_balance_mode": "  AuTo_Wb  "},
        "yml": {"white_balance_mode": " LibRAW_Auto "},
        "auto-normal": {**auto, "profiling_mode": False},
        "alias-normal": {"white_balance_mode": "auto_wb", "profiling_mode": False},
        "libraw-normal": {"white_balance_mode": "libraw_auto", "profiling_mode": False},
        "auto-otros": {**combo, **auto},
        "alias-otros": {**combo, "white_balance_mode": "auto_wb"},
        "libraw-otros": {**combo, "white_balance_mode": "libraw_auto"},
        "tres": {"wb_multipliers": [1.125, 1.0, 0.875]},
        "texto": {"wb_multipliers": ["1.125", "1", "8.75e-1"]},
        "cuatro": {"wb_multipliers": [1.125, 1.0, 0.875, 1.0]},
        "texto-yml": {"wb_multipliers": ["1.125", 1.0, 0.875, " 1.0 "]},
        "mezcla": {"wb_multipliers": [1.125, "1", 0.875]},
        "sin-modo": {"white_balance_mode": ""},
        "desconocido": {"white_balance_mode": "ausente"},
        "daylight": {"white_balance_mode": "daylight"},
        "sin-valores": {"wb_multipliers": []},
        "incompleto": {"wb_multipliers": [1, 2]},
        "cero": {"wb_multipliers": [1, 1, 1, 0]},
        "exceso": {"wb_multipliers": [1, 1, 1, 1, 2]},
        "no-numero": {"wb_multipliers": [1, "bad", 1]},
        "negro": {"black_level_mode": "camara"},
        "nivel": {"black_level_mode": "fixed:mal"},
        "blanco": {"black_level_mode": "white:-1"},
        "cache": {"use_cache": True, "wb_multipliers": [1.125, 1.0, 0.875]},
        "cache-texto": {"use_cache": True, "wb_multipliers": ["1.125", "1", "8.75e-1"]},
    }


def sha(data):
    return hashlib.sha256(data).hexdigest()


def files(folder):
    return {
        f.relative_to(folder).as_posix(): sha(f.read_bytes())
        for f in sorted(folder.rglob("*"))
        if f.is_file()
    }


def recipe_bytes(name, recipe):
    if name in ("yml", "texto-yml"):
        import yaml

        return "receta.yml", yaml.safe_dump(recipe, sort_keys=False).encode()
    return "receta.json", json.dumps(recipe).encode()


def run(previous, current, base, output):
    output.mkdir(parents=True)
    dng = base / "project/data/sensor/chart.dng"
    original = sha(dng.read_bytes())
    report = {
        "cli": {
            "before": sha(previous.read_bytes()),
            "current": sha(current.read_bytes()),
        },
        "dng": original,
    }
    env = environment(base, current)
    engines = {
        "python": ([sys.executable, "-m", "probraw"], env),
        "before": ([previous], autonomous(environment(base, previous))),
        "current": ([current], autonomous(env)),
    }

    def series(item):
        name, recipe = item
        doc, content = recipe_bytes(name, recipe)
        args = [
            "develop",
            "carta.dng",
            "--recipe",
            doc,
            "--audit-linear",
            "lineal.tiff",
            "--out",
            "final.tiff",
            "--cache-dir",
            "cache",
        ]
        data = {"recipe": recipe, "args": args}
        for engine, (cmd, settings) in engines.items():
            with tempfile.TemporaryDirectory(dir=output) as tmp:
                folder = Path(tmp)
                shutil.copyfile(dng, folder / "carta.dng")
                (folder / doc).write_bytes(content)
                before = files(folder)
                record = data[engine] = {}
                for i in range(2 if recipe.get("use_cache") else 1):
                    p = call([*cmd, *args], folder, settings)
                    after = files(folder)
                    assert all(after[k] == v for k, v in before.items())
                    row = {
                        "code": p.returncode,
                        "stdout": sha(p.stdout),
                        "stderr": sha(p.stderr),
                        "message": p.stderr.decode("utf8"),
                        "files": {k: v for k, v in after.items() if k not in before},
                    }
                    if p.returncode == 0:
                        out = json.loads(p.stdout)
                        fields = out["develop"]
                        assert fields["recipe"]["white_balance_mode"] == recipe.get(
                            "white_balance_mode", "fixed"
                        )
                        assert fields["recipe"]["wb_multipliers"] == recipe.get(
                            "wb_multipliers", [1.0] * 4
                        )
                        for f in ("lineal.tiff", "final.tiff"):
                            with Image.open(folder / f) as image:
                                assert image.tag_v2[258] == (16, 16, 16)
                                row["size"] = list(image.size)
                        row["guard"] = fields["scientific_guard"]
                        # Keep raw equality above. Diagnose a difference in this field separately.
                        del fields["scientific_guard"]
                        row["other_fields"] = sha(
                            json.dumps(out, ensure_ascii=False).encode()
                        )
                        for f in ("lineal.tiff", "final.tiff"):
                            (folder / f).unlink()
                    record["first" if not i else "repeat"] = row
        print(
            name, [(side, data[side]["first"]["code"]) for side in engines], flush=True
        )
        return name, data

    with ThreadPoolExecutor(max_workers=3) as pool:
        report["cases"] = dict(pool.map(series, cases().items()))
    assert original == sha(dng.read_bytes())
    (output / "recetas.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf8",
        newline="\n",
    )


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 5:
        raise SystemExit("CLI_ANTERIOR CLI_ACTUAL MATERIAL SALIDA_NUEVA")
    run(*(Path(s).resolve() for s in sys.argv[1:]))
