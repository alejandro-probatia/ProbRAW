"""Record and replay only reproducible commands. Never modify the project's own recordings."""

import argparse
import json
import os
import shutil
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from casos import cases
from material import ROOT, RUST, autonomous, call, environment

# Keep these seven tests in the direct suite. Runtime paths, clock, file dates
# and available memory vary across processes or across fresh working copies.
VOLATILE = {
    "ext-" + n
    for n in (
        "meta-tiff",
        "meta-dng",
        "meta-signed",
        "check-c2pa",
        "cgats",
        "tune",
        "tune-write",
    )
}


def read(path):
    return json.loads(path.read_bytes())


def invoke(tool, base, key, args, env, expected=0):
    file = base / (key + ".json")
    if "--" not in args:
        args = [*args, "--json"]
    result = call([tool, *args], base / "project", env, timeout=1400)
    with file.open("xb") as f:
        f.write(result.stdout)
    with (base / (key + ".stderr")).open("xb") as f:
        f.write(result.stderr)
    if result.returncode != expected:
        raise RuntimeError(f"Consultar los diagnósticos privados de {key} en {base}")
    return read(file)


def run(cli, material, base, tool):
    specs = cases(material / "project/data")
    assert VOLATILE < {s["name"] for s in specs}
    specs = [s for s in specs if s["name"] not in VOLATILE]
    names = [s["name"] for s in specs]
    count = len(names)
    assert count == 84
    env = environment(material, cli)
    base.mkdir(parents=True)
    inputs = base / "inputs.jsonl"
    with inputs.open("x", encoding="utf-8", newline="\n") as f:
        for s in specs:
            print(json.dumps(s), file=f)
    project = base / "project"
    shutil.copytree(material / "project/data", project / "data")
    print("Grabando la referencia", count, flush=True)
    info = invoke(
        tool,
        base,
        "record",
        [
            "app",
            "record",
            ".",
            "--name",
            "probraw-local",
            "--fresh",
            "data",
            "--no-traps",
            "--inputs",
            str(inputs),
            "--json",
            "--",
            "python",
            "-m",
            "probraw",
        ],
        env,
    )
    assert info["cases"] == info["inputs"] == count and sorted(
        info["recorded"]
    ) == sorted(names)
    assert not any(
        info.get(k)
        for k in (
            "examples",
            "traps",
            "noise",
            "noisy",
            "unstable",
            "timed_out",
            "stale",
            "kept",
            "same_failure",
        )
    )
    store = project / "rust/app-cases/rust-anything.cases.json"
    hashes = read(store)["cases"]
    assert set(hashes) == set(names) and not any(
        item["wild"] for item in hashes.values()
    )
    print("Reproduciendo con el paquete Rust", count, flush=True)
    result = invoke(
        tool,
        base,
        "replay",
        [
            "app",
            "replay",
            ".",
            "--build",
            json.dumps(cli.as_posix(), ensure_ascii=False),
        ],
        autonomous(env),
    )
    assert (
        result["total"] == result["passed"] == count
        and not result["skipped"]
        and not result["failures"]
    )
    assert result["fallback"] == {"cases": 0, "total": count, "rate": 0.0, "names": []}
    print("Trazando los mismos casos en Python", flush=True)
    env["QA_PROBRAW_MODULE"] = str(ROOT / "src/probraw")
    env["PYTHONPATH"] = str(RUST / "contratos") + os.pathsep + str(ROOT / "src")

    def trace(name):
        capture = base / ("trace-" + name + ".json")
        case_env = dict(env, QA_PROBRAW_CAPTURE=str(capture))
        row = invoke(
            tool,
            base,
            name + "-replay",
            [
                "app",
                "replay",
                ".",
                "--case",
                name,
                "--build",
                "python -m registro_probraw",
            ],
            case_env,
        )
        assert (
            row["total"] == row["passed"] == row["selection"]["selected"] == 1
            and not row["skipped"]
            and not row["failures"]
        )
        assert row["selection"]["available"] == count and read(capture)["calls"]
        return name

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert list(pool.map(trace, names)) == names
    assert hashes == read(store)["cases"]
    print(count, "repeticiones nativas y", count, "trazas verificadas", flush=True)


if __name__ == "__main__":
    if not __debug__:
        sys.exit("Esta comprobación requiere aserciones")
    parser = argparse.ArgumentParser()
    parser.add_argument("cli", type=Path)
    parser.add_argument("material", type=Path)
    parser.add_argument("base", type=Path)
    parser.add_argument("--tool", default=shutil.which("rust-anything"))
    args = parser.parse_args()
    if not args.tool:
        parser.error("Falta Rust Anything")
    run(
        args.cli.resolve(strict=True),
        args.material.resolve(strict=True),
        args.base.resolve(),
        args.tool,
    )
