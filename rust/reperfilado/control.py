"""Run successful cases again with Python using only the observed Rust instants."""

import shutil
import sys
from pathlib import Path

from probar import REPEAT, edit, fixture, read, result, save, sha

CASES = (
    "alias",
    "alias24",
    "lab-text",
    "wb-ones",
    "wb-color",
    "same",
    "training",
    "holdout",
    "recipe",
    "parallel",
    "minimal",
    "custom",
    "legacy-beta",
    "legacy-rust",
)


def compare(root, name, previous, cli):
    case = root / name
    native = case / "native"
    reference = case / "input"
    native.mkdir(parents=True)
    env = fixture.settings(case)
    env.update(
        PROBRAW_ARGYLL_CACHE_DIR=str(root / "cache"),
        PROBRAW_ARGYLL_COLPROF_CACHE="yes",
        OPENBLAS_NUM_THREADS="1",
        OMP_NUM_THREADS="1",
        C2PA_TIMESTAMP_URL="http://127.0.0.1:1/stamp",
    )
    trace = case / "delegations"
    guard = dict(env, PROBRAW_NATIVE_ONLY="1", RUST_ANYTHING_FALLBACK_LOG=str(trace))
    args = fixture.setup(native, "custom_paths" if name == "custom" else "held_out")
    (native / "preserve.txt").write_bytes(b"Not part of the profile workflow")
    row = {"args": args}
    if name in REPEAT:
        legacy = [sys.executable, "-m", "probraw"]
        seed = {"legacy-beta": legacy, "legacy-rust": [previous]}.get(name, [cli])
        row["seed"] = result(
            seed, args, native, env if seed == legacy else guard, cli, case, "seed"
        )
        assert row["seed"]["code"] == 0
    edit(case, native, name, args)
    shutil.copytree(native, reference)
    before = fixture.paths.snapshot(native)
    assert before == fixture.paths.snapshot(reference)
    start = fixture.now().replace(microsecond=0)
    rust = row["rust"] = result([cli], args, native, guard, cli, case, "rust")
    end = fixture.now()
    assert rust["code"] == 0 and trace.read_bytes() == b""
    command = [
        sys.executable,
        str(Path(fixture.__file__).resolve()),
        "--control",
        str(case),
        start.isoformat(),
        end.isoformat(),
    ]
    beta = row["python"] = result(command, args, reference, env, cli, case, "python")
    assert beta["code"] == 0
    assert rust["proof"] == beta["proof"]
    assert sha(native / "camera.icc") == sha(reference / "camera.icc")
    row["reports"] = fixture.paths.changed_fields(
        read(case / "rust.stdout"), read(case / "python.stdout")
    )
    row["differences"] = sorted(k for k in rust if rust[k] != beta[k])
    row["files"] = sorted(
        k
        for k in rust["writes"].keys() | beta["writes"].keys()
        if rust["writes"].get(k) != beta["writes"].get(k)
    )
    snapshots = [fixture.paths.snapshot(d) for d in (native, reference)]
    for k, v in before.items():
        if k in ("base.yml", "ref.json") or k.startswith(("targets/", "charts/")):
            assert all(data[k] == v for data in snapshots)
    print(name, row["differences"], len(row["files"]), flush=True)
    return row


def main(old, cli, output):
    output.mkdir(parents=True)
    cases = {name: compare(output, name, old, cli) for name in CASES}
    save(
        output / "control.json",
        {"current": sha(cli), "previous": sha(old), "cases": cases},
    )


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 4:
        raise SystemExit("CONSOLA_ANTERIOR CONSOLA DIRECTORIO")
    main(*(Path(k).resolve() for k in sys.argv[1:]))
