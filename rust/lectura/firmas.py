"""Repeat independent signatures with identical input, keys and loopback TSA."""

import argparse
import json
import shutil
import sys
import tempfile
from contextlib import chdir
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "revelado"))
from credentials import ALGS, c, c2pa_fixture

TRIALS = ("python1", "rust1", "rust2", "python2")


def execute(folder, algorithm, cli, server):
    seed = folder / "input"
    seed.mkdir()
    env = c.settings(folder)
    env.update(NO_PROXY="127.0.0.1,localhost", no_proxy="127.0.0.1,localhost")
    args = c2pa_fixture(algorithm, seed, env, server.url)
    trace = folder / "calls"
    guard = dict(env, PROBRAW_NATIVE_ONLY="1", RUST_ANYTHING_FALLBACK_LOG=str(trace))
    before = c.paths.snapshot(seed)
    same = folder / "image"
    records = {}
    for label in TRIALS:
        shutil.copytree(seed, same)
        assert before == c.paths.snapshot(same)
        python = label.startswith("python")
        prefix = [sys.executable, "-m", "probraw"] if python else [cli]
        stamps = server.stamps
        started = c.now().replace(microsecond=0)
        run = c.execute([*prefix, *args], same, env if python else guard)
        ended = c.now()
        assert run.returncode == 0 and server.stamps == stamps + 1, (
            algorithm,
            label,
            run.returncode,
        )
        record = c.record(run, same, before)
        manifest = json.loads(run.stdout)
        assert manifest == json.loads(
            (same / "render/batch_manifest.json").read_bytes()
        )
        (item,) = manifest["entries"]
        with chdir(same):
            record["verified"] = c.check_signed(
                "configured", item, cli, guard, (started, ended), False
            )
        record["stamps"] = server.stamps - stamps
        assert before.items() <= c.paths.snapshot(same).items()
        c.wait_for_close(same, folder / label)
        records[label] = record

    assert not trace.read_bytes() and before == c.paths.snapshot(seed)
    assert all(
        r["verified"]["image"] == records["python1"]["verified"]["image"]
        for r in records.values()
    )
    differences = {}
    for a, b in (
        ("python1", "python2"),
        ("rust1", "rust2"),
        ("python1", "rust1"),
        ("python2", "rust2"),
    ):
        x, y = records[a], records[b]
        assert x["outputs"].keys() == y["outputs"].keys()
        changed = {
            key: []
            for key in ("exit", "stdout", "stderr", "stamps")
            if x[key] != y[key]
        }
        for key in x["outputs"]:
            if x["outputs"][key] == y["outputs"][key]:
                continue
            changed[key] = []
            if key.endswith(".json"):
                changed[key] = c.paths.changed_fields(
                    *[json.loads((folder / n / key).read_bytes()) for n in (a, b)]
                ) or [".serialization"]
        differences[a + "-" + b] = changed
    return {
        "records": records,
        "differences": differences,
        "originals_unchanged": True,
        "delegations": 0,
    }


def main(out):
    cli, _, data = c.identity()
    data["tests"] = {}
    with tempfile.TemporaryDirectory(prefix="probraw-repeat-") as directory:
        base = Path(directory)
        with c.authority(base) as server:
            for alg in ALGS:
                with tempfile.TemporaryDirectory(dir=base) as root:
                    result = execute(Path(root), alg, cli, server)
                    data["tests"][alg] = result
                    print(
                        alg,
                        {key: len(row) for key, row in result["differences"].items()},
                        flush=True,
                    )
    assert data["cli_sha256"] == c.sha(cli)
    with out.open("x", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")
    return int(
        any(d for x in data["tests"].values() for d in x["differences"].values())
    )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O")
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("out", type=Path)
    raise SystemExit(main(args.parse_args().out.resolve()))
