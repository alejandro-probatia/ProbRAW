"""Exercise eight RAW exports in the Qt queue and inspect OpenMP inside each child."""

import importlib.util
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
sys.path[:0] = [str(RUST / "configuracion"), str(RUST), str(RUST.parent / "src")]
from grupos import compilar, lote
from recorridos.material import autonomous, call, environment


def build(folder):
    compilar.sonda.OUT = RUST / "target/qa-cola-hilos"
    compilar.build()
    lote.ejecutar.PROBE = (
        compilar.sonda.OUT
        / "release"
        / ("probraw-desktop.exe" if os.name == "nt" else "probraw-desktop")
    )
    spec = importlib.util.spec_from_file_location("probe", HERE / "sonda.py")
    tools = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tools)
    return tools.probe(folder, queue=True)


def attempt(cli, root, mode):
    home = root / mode
    out = home / "results"
    out.mkdir(parents=True)
    records = home / "limits"
    records.mkdir()
    logfile = home / "rust" / "performance.json"
    env = autonomous(environment(home, cli))
    env.update(
        PROBRAW_PERFORMANCE_CONFIG=str(logfile),
        PROBRAW_NATIVE_THREADS="5",
        PROBRAW_BATCH_NATIVE_THREADS="3",
    )
    tune = call([cli, "tune-performance", "--path", logfile], home, env)
    assert tune.returncode == 0 and not tune.stderr
    config = json.loads(logfile.read_bytes())["policy"]
    assert config["native_threads"] == 5 and config["batch_native_threads"] == 3
    lote.ensure_local_proof_identity(base_dir=home / "identity")
    with (
        patch.object(lote.ejecutar, "CLI", cli),
        patch.dict(os.environ, QA_PROBRAW_QUEUE_DIR=str(records)),
    ):
        run, _ = lote.capture(home, home / "Ensayo", out, "rust", None, 2, True)
    assert list(run["result"]) == list(range(8))
    assert all(item["verified"] for item in run["result"].values())
    measurements = [json.loads(f.read_bytes()) for f in sorted(records.glob("*.json"))]
    print(
        mode,
        len(measurements),
        [(r["openmp"], r["queued"]) for r in measurements],
        flush=True,
    )
    return {"files": run["result"], "reports": measurements}


def main(cli, out):
    with tempfile.TemporaryDirectory(prefix="cola-", dir=out.parent) as temp:
        root = Path(temp).resolve()
        folder = root / "runtime"
        shutil.copytree(cli.parent, folder)
        measured = build(folder)
        results = {
            "cli": lote.sha(cli),
            "desktop": lote.sha(Path(os.environ["PROBRAW_NATIVE_GUI"])),
            "probe": lote.sha(lote.ejecutar.PROBE),
            "measured_cli": lote.sha(measured),
        }
        for name, exe in (("original", cli), ("probe_run", measured)):
            results[name] = attempt(exe, root, name)
        out.write_text(
            json.dumps(results, indent=2) + "\n", encoding="utf-8", newline="\n"
        )
        assert not results["original"]["reports"]
        jobs = results["probe_run"]["reports"]
        assert len([r for r in jobs if r["queued"]]) == 8
        assert all(r["openmp"] == (3 if r["queued"] else 5) for r in jobs)
        for i in range(8):
            for key in ("icc", "samples", "tiff", "verified"):
                assert (
                    results["original"]["files"][i][key]
                    == results["probe_run"]["files"][i][key]
                )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Se necesitan aserciones")
    main(Path(sys.argv[1]).resolve(strict=True), Path(sys.argv[2]).resolve())
