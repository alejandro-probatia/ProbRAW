"""Cross-read demosaics and distinguish genuine reuse from a second decode."""

import json, sys, tempfile, os
from pathlib import Path
import numpy as np
from tifffile import imread

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "validation"))
import auto as a

CASES = [
    "reuse",
    "exposure",
    "algorithm",
    "corrupt",
    "sentinel",
    "wb",
    "changed_source",
    "disabled",
    "srgb",
    "unlimited",
    "adjusted",
    "chromatic",
    "prophoto",
    "adobe",
]


def trial(folder, name, cli, first):
    work = folder / "input"
    work.mkdir()
    raw = work / "foto 1.dng"
    a.make_dng(raw)
    env = a.settings(folder)
    env.update(OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1")
    if name == "unlimited":
        env["PROBRAW_DEMOSAIC_CACHE_MAX_GB"] = "0"
    log = folder / "fallback.log"
    guard = dict(env, PROBRAW_NATIVE_ONLY="1", RUST_ANYTHING_FALLBACK_LOG=str(log))
    cache = work / "datos"
    cache.mkdir()
    other = cache / "demosaic/aa/unrelated.npy"
    other.parent.mkdir(parents=True)
    other.write_bytes(b"keep")
    recipe = dict(use_cache=True)
    if name in {"srgb", "prophoto", "adobe"}:
        recipe.update(
            profiling_mode=False,
            output_linear=False,
            output_space={
                "srgb": "srgb",
                "adobe": "adobe_rgb",
                "prophoto": "prophoto_rgb",
            }[name],
        )
    if name == "adjusted":
        recipe.update(
            demosaic_edge_quality=2,
            four_color_rgb=True,
            false_color_suppression_steps=1,
            black_level_mode="fixed:180",
        )
    if name == "chromatic":
        recipe.update(
            libraw_chromatic_aberration_red=1.003,
            libraw_chromatic_aberration_blue=0.994,
            libraw_exp_shift=1.1,
            libraw_gamma_power=1.2,
        )

    def entries():
        return {
            file.relative_to(cache).as_posix(): a.sha(file)
            for file in sorted(cache.glob("demosaic/*/*.npy"))
            if file != other
        }

    def execute(engine):
        target = work / "out.tiff"
        config = work / "recipe.json"
        config.write_text(json.dumps(recipe), encoding="utf-8")
        args = [
            "develop",
            raw.name,
            "--recipe",
            config.name,
            "--out",
            target.name,
            "--cache-dir=datos",
        ]
        before = a.sha(raw)
        exe = [cli] if engine == "rust" else [sys.executable, "-m", "probraw"]
        run = a.execute([*exe, *args], work, guard if engine == "rust" else env)
        assert before == a.sha(raw) and other.read_bytes() == b"keep"
        if run.returncode != 0:
            raise ValueError((name, engine, run.returncode, run.stderr[-135:]))
        import hashlib

        info = {
            "exit": run.returncode,
            "stdout": hashlib.sha256(run.stdout).hexdigest(),
            "stderr": hashlib.sha256(run.stderr).hexdigest(),
            "cache": entries(),
            "tiff": a.sha(target),
            "input": before,
        }
        if name == "sentinel":
            info["black"] = not bool(np.any(imread(target)))
        target.unlink()
        return info

    seed = execute(first)
    assert len(seed["cache"]) == (2 if name in {"srgb", "adobe", "prophoto"} else 1)
    if name == "exposure":
        recipe.update(exposure_compensation=0.75)
    if name == "algorithm":
        recipe.update(demosaic_algorithm="ahd")
    if name == "wb":
        recipe.update(wb_multipliers=[1.6, 1.0, 1.4, 1.0])
    if name == "disabled":
        recipe["use_cache"] = False
    if name == "changed_source":
        with raw.open("ab") as f:
            f.write(b"synthetic extra bytes")
    for f in seed["cache"]:
        file = cache / f
        if name == "corrupt":
            file.write_bytes(b"truncated")
        if name == "sentinel":
            arr = np.load(file, allow_pickle=False)
            np.save(file, np.zeros_like(arr), allow_pickle=False)
        os.utime(file, (978307200, 978307200))
    other_engine = "python" if first == "rust" else "rust"
    next_run = execute(other_engine)
    touched = sum((cache / f).stat().st_mtime > 978307202 for f in seed["cache"])
    should_reuse = name not in {"algorithm", "wb", "disabled", "changed_source"}
    assert touched == (len(seed["cache"]) if should_reuse else 0), (
        name,
        first,
        touched,
    )
    if name == "sentinel":
        assert not seed["black"] and next_run["black"]
    if name == "exposure":
        assert seed["tiff"] != next_run["tiff"]
    if name in {"algorithm", "wb", "changed_source"}:
        assert len(next_run["cache"]) == 2
    if name not in {
        "exposure",
        "algorithm",
        "wb",
        "disabled",
        "changed_source",
        "sentinel",
    }:
        assert seed == next_run, (name, first, seed, next_run)
    assert not log.read_bytes() and not list(cache.rglob("*.tmp"))
    return {
        "seed": seed,
        "next": next_run,
        "touched": touched,
        "delegations": 0,
        "originals_unchanged": True,
    }


def main(folder, names):
    folder.mkdir(parents=True, exist_ok=False)
    cli, _, data = a.identity()
    data["tests"] = {}
    for name in names:
        pair = {}
        for system in ("python", "rust"):
            with tempfile.TemporaryDirectory(dir=folder) as temp:
                pair[system] = trial(Path(temp), name, cli, system)
        assert pair["python"] == pair["rust"], (
            name,
            [k for k in pair["python"] if pair["python"][k] != pair["rust"][k]],
        )
        data["tests"][name] = pair
        print(
            name,
            len(pair["rust"]["next"]["cache"]),
            pair["rust"]["touched"],
            flush=True,
        )
        (folder / "cross.json").write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
            newline="\n",
        )
    assert a.sha(cli) == data["cli_sha256"]


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Sin -O")
    main(Path(sys.argv[1]).resolve(), sys.argv[2:] or CASES)
