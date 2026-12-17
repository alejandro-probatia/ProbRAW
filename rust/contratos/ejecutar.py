"""Record the reference, replay Rust and instrument a second Python replay in private folders."""

import argparse
import json
import os
import shutil
import subprocess
import sys
from collections import Counter
from pathlib import Path

from vinculos import ROOT, connections, identifiers, read, save, sha, write_bindings

HERE = Path(__file__).resolve().parent


def run(cli, base, tool):
    base.mkdir(parents=True)
    project = base / "project"
    folder = project / "rust/fixtures/images"
    folder.mkdir(parents=True)
    shutil.copyfile(ROOT / "rust/fixtures/images/ramp.tiff", folder / "ramp.tiff")
    inputs = ROOT / "rust/fixtures/cli.jsonl"
    env = {
        k: v
        for k, v in os.environ.items()
        if not k.startswith(
            ("PROBRAW_", "NEXORAW_", "ICC_", "RUST_ANYTHING_", "PYTHON")
        )
    }
    env.update(
        PYTHONPATH=str(ROOT / "src"),
        PYTHONDONTWRITEBYTECODE="1",
        PYTHONIOENCODING="utf-8",
        PYTHONUTF8="1",
        PROBRAW_HOME=str(base / "home"),
        PROBRAW_SETTINGS_DIR=str(base / "ini"),
        PROBRAW_ARGYLL_CACHE_DIR=str(base / "cache"),
        PROBRAW_NATIVE_ONLY="1",
        ICC_DETERMINISTIC="1",
        QT_QPA_PLATFORM="offscreen",
        C2PA_TIMESTAMP_URL="http://127.0.0.1:1/stamp",
    )
    # Retain the virtual environment on platforms where python is a symlink.
    env["PATH"] = str(Path(sys.executable).parent) + os.pathsep + env["PATH"]
    assert shutil.which("python", path=env["PATH"]) is not None

    def invoke(key, args, settings, expected=0):
        with (
            (base / (key + ".json")).open("xb") as log,
            (base / (key + ".stderr")).open("xb") as err,
        ):
            result = subprocess.run(
                [tool, *args, "--json"] if "--" not in args else [tool, *args],
                cwd=project,
                env=settings,
                stdout=log,
                stderr=err,
                timeout=420,
                check=False,
            )
        if result.returncode != expected:
            raise RuntimeError(
                f"Consultar los diagnósticos privados de {key} en {base}"
            )
        return read(base / (key + ".json"))

    print("Grabando las salidas de referencia", flush=True)
    info = invoke(
        "record",
        [
            "app",
            "record",
            ".",
            "--name",
            "probraw-local",
            "--fresh",
            "rust/fixtures/images",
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
    names = [
        json.loads(line)["name"]
        for line in inputs.read_text(encoding="utf-8").splitlines()
    ]
    assert len(set(names)) == info["cases"] == info["inputs"] == 40
    assert sorted(names) == sorted(info["recorded"])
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
    original_cases = read(project / "rust/app-cases/rust-anything.cases.json")["cases"]

    native = env.copy()
    native.pop("PYTHONPATH")
    native["PATH"] = os.pathsep.join(
        folder
        for folder in native["PATH"].split(os.pathsep)
        if folder
        and not any(shutil.which(x, path=folder) for x in ("python", "python3"))
    )
    assert not any(shutil.which(x, path=native["PATH"]) for x in ("python", "python3"))
    print("Reproduciendo los cuarenta casos con la consola autónoma", flush=True)
    # Rust Anything expects one command string. Forward slashes also work on Windows.
    result = invoke(
        "replay",
        [
            "app",
            "replay",
            ".",
            "--build",
            json.dumps(cli.as_posix(), ensure_ascii=False),
        ],
        native,
    )
    assert (
        result["total"] == result["passed"] == 40
        and not result["skipped"]
        and not result["failures"]
    )
    assert result["fallback"] == {"cases": 0, "total": 40, "rate": 0.0, "names": []}

    print("Verificando las llamadas de la referencia", flush=True)
    env["QA_PROBRAW_MODULE"] = str(ROOT / "src/probraw")
    env["PYTHONPATH"] = str(HERE) + os.pathsep + str(ROOT / "src")
    for name in names:
        env["QA_PROBRAW_CAPTURE"] = str(base / ("trace-" + name + ".json"))
        row = invoke(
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
            env,
        )
        assert (
            row["total"] == row["passed"] == row["selection"]["selected"] == 1
            and not row["skipped"]
            and not row["failures"]
        )
        assert (
            row["selection"]["available"] == 40
            and read(base / ("trace-" + name + ".json"))["calls"]
        )
    assert (
        original_cases
        == read(project / "rust/app-cases/rust-anything.cases.json")["cases"]
    )
    # Preserve the user's app-cases directory. Recreate only the inventory's source files.
    for sub in ["src", "scripts", "packaging", "tests", "locales"]:
        for f in (ROOT / sub).rglob("*"):
            if f.is_file() and f.suffix.lower() in (".py", ".ts", ".pyi"):
                dest = project / f.relative_to(ROOT)
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(f, dest)
    for name in ["pyproject.toml", ".gitignore"]:
        if (ROOT / name).is_file():
            shutil.copyfile(ROOT / name, project / name)

    origin = invoke("source", ["obligations", str(ROOT), "--evidence"], env)

    def inventory(label):
        raw = invoke(label, ["obligations", ".", "--evidence"], env)
        status = invoke(label + "-status", ["obligations", ".", "--check"], env, 1)
        assert not status["attested"] and not status["waived"]
        entries = identifiers(raw)
        assert entries.keys() == identifiers(origin).keys()
        missing = {id for id, e in entries.items() if e["state"] == "uncovered"}
        assert missing == {x["id"] for x in status["blocking"]["uncovered"]}
        return raw, missing

    before, absent = inventory("before")
    rows, evidence, sources = connections(base, before)
    path = project / "rust/obligations-bindings.toml"
    write_bindings(path, rows)
    after, remaining = inventory("after")
    table = identifiers(after)
    assert remaining < absent
    assert absent - remaining == {row["obligation"] for row in rows} & absent
    for v in rows:
        rec = table[v["obligation"]]
        assert rec["state"] in ("declared", "matched") and rec["case_count"] > 0
        if rec["state"] == "declared":
            assert rec["rule"] == "binding" and set(rec["cases"]) <= set(v["cases"])
            assert rec["case_count"] == len(v["cases"])
    # The per-user recordings may contain paths or credentials. Publish only test digests,
    # source locations, fixed test names and the bindings generated from this run.
    output = base / "resumen"
    output.mkdir()
    shutil.copyfile(path, output / path.name)
    save(output / "casos.json", evidence)
    data = {
        "cli": sha(cli),
        "inputs": sha(inputs),
        "fixture": sha(folder / "ramp.tiff"),
        "sources": sources,
        "registry": len(table),
        "before": len(absent),
        "after": len(remaining),
        "replay": {
            "native": result["passed"],
            "reference": len(evidence),
            "fallback": result["fallback"]["cases"],
            "wild": sum(bool(v["wild"]) for v in original_cases.values()),
        },
        "bound": dict(Counter(table[k]["family"] for k in absent - remaining)),
        "previous": sorted({v["obligation"] for v in rows} - absent),
        "uncovered": dict(Counter(table[k]["family"] for k in remaining)),
        "check_exit": 1,
    }
    save(output / "resultado.json", data)
    print(
        f"{len(absent) - len(remaining)} nuevas correspondencias. Quedan {len(remaining)} entradas sin cubrir de {len(table)}."
    )
    return 1


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar Python sin -O")
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("binary", type=Path)
    args.add_argument("private", type=Path)
    args.add_argument("--tool", type=Path, default=shutil.which("rust-anything"))
    opts = args.parse_args()
    if not opts.tool:
        args.error("Indicar la ruta de Rust Anything con --tool")
    sys.exit(
        run(
            opts.binary.resolve(strict=True),
            opts.private.resolve(),
            opts.tool.resolve(strict=True),
        )
    )
