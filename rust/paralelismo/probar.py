"""Compare real signed batches at identical paths. Keep the clock control separate."""

import argparse
import hashlib
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from recorridos.material import ROOT, autonomous, call, environment


def scenarios():
    # Keep CPU and memory thresholds deterministic where possible. The
    # default cases deliberately inspect the actual hardware as well.
    hot = {
        "PROBRAW_BATCH_NATIVE_THREADS": "1",
        "PROBRAW_BATCH_WORKER_RAM_MB": "1",
        "PROBRAW_BATCH_MEMORY_RESERVE_MB": "1",
    }
    yield from (
        ("default", [], {}),
        ("auto", ["--workers", "0"], hot),
        ("serial", ["--workers", "1"], hot),
        ("two", ["--workers", "2"], hot),
        ("negative", ["--workers", "-1"], hot),
        ("env-two", [], {**hot, "PROBRAW_BATCH_WORKERS": "2"}),
        ("env-auto", [], {**hot, "PROBRAW_BATCH_WORKERS": "auto"}),
        ("env-bad", [], {**hot, "PROBRAW_BATCH_WORKERS": "bad"}),
        ("override", ["--workers", "0"], {**hot, "PROBRAW_BATCH_WORKERS": "1"}),
        ("native-cap", [], {**hot, "PROBRAW_BATCH_NATIVE_THREADS": "2048"}),
        ("limited", [], {**hot, "PROBRAW_BATCH_WORKER_RAM_MB": "9999999"}),
        ("reserve", [], {**hot, "PROBRAW_BATCH_MEMORY_RESERVE_MB": "9999999"}),
        (
            "override-ram",
            [],
            {
                **hot,
                "PROBRAW_BATCH_MEMORY_RESERVE_MB": "9999999",
                "PROBRAW_BATCH_WORKERS": "3",
            },
        ),
        ("tiff", ["--tiff-workers", "4"], hot),
        ("env-tiff", [], {**hot, "PROBRAW_TIFF_MAXWORKERS": "7"}),
        ("tiff-zero", ["--tiff-workers", "0"], {**hot, "PROBRAW_TIFF_MAXWORKERS": "7"}),
        ("uncompressed", [], hot),
        ("policy", [], hot),
        ("raw", ["--workers", "0"], hot),
        ("broken", [], hot),
        ("broken-first", ["--workers", "0"], hot),
        ("broken-serial", ["--workers", "1"], hot),
        ("broken-env", [], {**hot, "PROBRAW_BATCH_WORKERS": "1"}),
        ("broken-low", [], {**hot, "PROBRAW_BATCH_MEMORY_RESERVE_MB": "9999999"}),
    )


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def snapshot(path):
    return {
        p.relative_to(path).as_posix(): sha(p)
        for p in sorted(path.rglob("*"))
        if p.is_file()
    }


def save(path, data):
    with path.open("x", encoding="utf-8", newline="\n") as f:
        print(json.dumps(data, ensure_ascii=False, indent=2), file=f)


def prepare(folder, name, env):
    originals = folder / "original"
    originals.mkdir(parents=True)
    (folder / "recipe.json").write_bytes(
        b'{"profiling_mode":false,"output_linear":false,"output_space":"srgb","tone_curve":"srgb","use_cache":false}'
    )
    raw = name.startswith(("raw", "broken"))
    if raw:
        from functional.closure.sensor import make_dng

        make_dng(originals / "a.dng")
        for stem in ("b", "c"):
            shutil.copyfile(originals / "a.dng", originals / (stem + ".dng"))
        if name.startswith("broken"):
            (originals / ("a.dng" if name == "broken-first" else "b.dng")).write_bytes(
                b"not-a-dng"
            )
    else:
        for stem in ("a", "b", "c"):
            shutil.copyfile(
                ROOT / "rust/fixtures/images/ramp.tiff", originals / (stem + ".tiff")
            )
    if name == "policy":
        cmd = [
            sys.executable,
            "-m",
            "probraw",
            "tune-performance",
            "--path",
            "policy.json",
            "--quiet",
        ]
        r = call(cmd, folder, env)
        assert r.returncode == 0
        data = json.loads((folder / "policy.json").read_bytes())
        data["policy"]["batch_worker_cap"] = 2
        (folder / "policy.json").write_text(json.dumps(data), encoding="utf-8")
        env["PROBRAW_PERFORMANCE_CONFIG"] = "policy.json"


def observe(path, side, cmd, env, folder, inputs):
    work = path / "work"
    shutil.copytree(folder, work)
    r = call(cmd, work, env, timeout=200)
    assert r.returncode in (0, 2, 125), (side, r.returncode, r.stderr[-250:])
    files = snapshot(work)
    assert all(files.get(k) == v for k, v in inputs.items())
    summary = {
        "exit": r.returncode,
        "files": {k: v for k, v in files.items() if k not in inputs},
    }
    for key in ("stdout", "stderr"):
        buf = getattr(r, key)
        (path / (side + "." + key)).write_bytes(buf)
        summary[key] = hashlib.sha256(buf).hexdigest()
    stamps = {}
    workers = {}
    for file in sorted((work / "output").glob("*.proof.json")):
        proof = json.loads(file.read_bytes())
        name = file.name.split(".")[0]
        stamps[name] = {"proof": proof["generated_at_utc"]}
        extra = work / "original" / (name + ".dng.probraw.json")
        if extra.is_file():
            stamps[name]["sidecar"] = json.loads(extra.read_bytes())["updated_at"]
        ctx = proof["process"]["render_settings"]["context"]
        workers[name] = ctx.get("tiff_maxworkers")
    summary["tiff_workers"] = workers
    work.rename(path / side)
    return summary, stamps


def trial(cli, base, folder, key, pub, spec, deps):
    name, extra, settings = spec
    path = base / name
    path.mkdir()
    env = environment(base, cli)
    env.update(settings)
    if deps is not None:
        env["PYTHONPATH"] = str(deps) + os.pathsep + env["PYTHONPATH"]
        env["MPLBACKEND"] = "Agg"
        env["MPLCONFIGDIR"] = str(base / "matplotlib-cache")
    env.update(OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1")
    source = folder / name
    prepare(source, name, env)
    # Provision the same ICC for each reader. On Windows two Python workers
    # can otherwise race while copying the profile into an empty directory.
    profile = source / "output/_profiles/sRGB.icm"
    profile.parent.mkdir(parents=True)
    shutil.copyfile(cli.parent / "tools/argyll/ref/sRGB.icm", profile)
    inputs = snapshot(source)
    native = autonomous(env)
    args = [
        "batch-develop",
        "original",
        "--out",
        "output",
        "--recipe",
        "recipe.json",
        "--no-c2pa",
        "--proof-key",
        str(key),
        "--proof-public-key",
        str(pub),
        "--tiff-compression",
        "none" if name == "uncompressed" else "zip",
        *extra,
    ]
    direct, times = observe(path, "rust", [cli, *args], native, source, inputs)
    ref, _ = observe(
        path, "python", [sys.executable, "-m", "probraw", *args], env, source, inputs
    )
    assert ref["exit"] == (2 if name.startswith("broken") else 0), (name, ref)
    save(path / "times.json", times)
    control, _ = observe(
        path,
        "control",
        [sys.executable, HERE / "reloj.py", path / "times.json", *args],
        env,
        source,
        inputs,
    )
    assert control["exit"] == ref["exit"]
    verified = []
    for stem in times:
        image = f"output/{stem}.tiff"
        check = call(
            [
                cli,
                "verify-proof",
                image + ".probraw.proof.json",
                "--tiff",
                image,
                "--raw",
                str(
                    next(
                        p
                        for p in (path / "rust/original").glob(stem + ".*")
                        if p.suffix in (".dng", ".tiff")
                    ).relative_to(path / "rust")
                ),
                "--public-key",
                pub,
            ],
            path / "rust",
            native,
        )
        assert check.returncode == 0 and json.loads(check.stdout)["status"] == "ok", (
            stem,
            check.stderr[-140:],
        )
        verified.append(stem)
    print(
        name,
        ref["tiff_workers"],
        direct["tiff_workers"],
        "exact",
        direct == ref,
        "control",
        control == direct,
        flush=True,
    )
    return {
        "args": extra,
        "env": settings,
        "inputs": inputs,
        "python": ref,
        "rust": direct,
        "control": control,
        "verified": verified,
    }


def main(cli, dest, names, deps):
    from probraw.provenance.probraw_proof import generate_ed25519_identity

    assert not names or set(names) <= {k for k, _, _ in scenarios()}
    dest.mkdir(parents=True)
    public = dest / "test.pub"
    with tempfile.TemporaryDirectory(dir=dest) as stage:
        staging = Path(stage)
        secret = staging / "test.key"
        generate_ed25519_identity(private_key_path=secret, public_key_path=public)
        report = {}
        for spec in scenarios():
            if names and spec[0] not in names:
                continue
            row = trial(cli, dest, staging, secret, public, spec, deps)
            save(dest / spec[0] / "result.json", row)
            report[spec[0]] = row
    save(
        dest / "batch.json",
        {"cli": sha(cli), "public_key": sha(public), "cases": report},
    )
    return int(any(v["python"] != v["rust"] for v in report.values()))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar Python sin -O")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("cli", type=Path)
    p.add_argument("dest", type=Path)
    p.add_argument("names", nargs="*")
    p.add_argument(
        "--python-dependencies",
        type=Path,
        help="Optional isolated dependencies for Python subprocesses",
    )
    opts = p.parse_args()
    sys.exit(
        main(
            opts.cli.resolve(strict=True),
            opts.dest.resolve(),
            opts.names,
            opts.python_dependencies.resolve(strict=True)
            if opts.python_dependencies
            else None,
        )
    )
