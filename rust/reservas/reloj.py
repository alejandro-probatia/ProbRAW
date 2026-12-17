"""Control for batches with the same planned destinations in both programs."""

import json
import os
import sys
import tempfile
from datetime import datetime
from functools import partial
from pathlib import Path

import probar


def replay(job, stamps):
    from probraw.profile import export
    from probraw.provenance import probraw_proof

    stamp = stamps[job[1].name]

    class Clock:
        @staticmethod
        def now(tz):
            return datetime.fromisoformat(stamp).astimezone(tz)

    probraw_proof.datetime = Clock
    return getattr(export, "_probraw_test_original", export._process_batch_develop_job)(
        job
    )


def fields(first, second, path=""):
    if (
        isinstance(first, dict)
        and isinstance(second, dict)
        and list(first) == list(second)
    ):
        return [f for k in first for f in fields(first[k], second[k], path + "." + k)]
    if (
        isinstance(first, list)
        and isinstance(second, list)
        and len(first) == len(second)
    ):
        return [
            f
            for a, b in zip(first, second, strict=True)
            for f in fields(a, b, path + "[]")
        ]
    return [] if first == second else [path]


def differences(a, b, dirs, logs):
    result = {}
    for name in ("stdout", "stderr", *a["files"]):
        if name in logs[0]:
            left, right = [rec[name] for rec in logs]
        else:
            left, right = [(p / name).read_bytes() for p in dirs]
        if left == right:
            continue
        if name == "stderr":
            assert not right and b"ColourUsageWarning" in left and b"Matplotlib" in left
            assert all(
                b"ColourUsageWarning" in v
                or b"colour-science.org/installation-guide" in v
                or v.strip() == b"warn(*args, **kwargs)"
                for v in left.splitlines()
            )
            result[name] = ["Matplotlib"]
        else:
            assert name == "stdout" or name.endswith(".json")
            changed = fields(json.loads(left), json.loads(right))
            assert changed
            result[name] = changed
    assert set(a["files"]) == set(b["files"])
    return result


def compare(cli, out):
    from probraw.provenance.probraw_proof import generate_ed25519_identity

    out.mkdir(parents=True)
    env = probar.environment(out, cli)
    native = probar.autonomous(env)
    data = {"cli": probar.sha(cli), "cases": {}}
    with tempfile.TemporaryDirectory(dir=out) as scratch:
        base = Path(scratch)
        key, pub = base / "test.key", base / "test.pub"
        generate_ed25519_identity(private_key_path=key, public_key_path=pub)
        trials = ["lote", "tiff", "auditoria", "simultaneos"]
        if os.name != "nt":
            trials.append("simultaneos-caso")
        for k in trials:
            cases = data["cases"][k] = {}
            logs = {}
            clock = base / (k + ".json")
            for mode, command in (
                ("python", [sys.executable, "-m", "probraw"]),
                ("rust", [cli]),
                (
                    "replay",
                    [sys.executable, Path(__file__).resolve(), "--replay", clock],
                ),
            ):
                folder = base / k / mode
                probar.setup(folder, k, cli)
                before = probar.snapshot(folder)
                assert cases.setdefault("inputs", before) == before
                p = probar.call(
                    [*command, *probar.args(k, key, pub)],
                    folder,
                    native if mode == "rust" else env,
                )
                assert p.returncode == 0, (k, mode, p.stderr[-350:])
                manifest = json.loads((folder / "out/batch_manifest.json").read_bytes())
                assert manifest == json.loads(p.stdout)
                after = probar.snapshot(folder)
                assert all(after[n] == h for n, h in before.items())
                files = {n: h for n, h in after.items() if n not in before}
                logs[mode] = {"stdout": p.stdout, "stderr": p.stderr}
                cases[mode] = {
                    "stdout": probar.digest(p.stdout),
                    "stderr": probar.digest(p.stderr),
                    "files": files,
                    "status": p.returncode,
                }
                stamps = {
                    Path(e["source_raw"]).name: json.loads(
                        (folder / e["proof_path"]).read_bytes()
                    )["generated_at_utc"]
                    for e in manifest["entries"]
                }
                if mode == "rust":
                    probar.save(clock, stamps)
                cases[mode]["times"] = stamps
            for side in ("python", "replay"):
                cases[side + "_diff"] = differences(
                    cases[side],
                    cases["rust"],
                    (base / k / side, base / k / "rust"),
                    (logs[side], logs["rust"]),
                )
            assert cases["replay"]["times"] == cases["rust"]["times"]
            print(k, list(cases["python_diff"]), list(cases["replay_diff"]), flush=True)
            probar.save(out / "reloj.json", data)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Sin -O")
    if sys.argv[1] == "--replay":
        from probraw import cli
        from probraw.profile import export

        export._probraw_test_original = export._process_batch_develop_job
        export._process_batch_develop_job = partial(
            replay, stamps=json.loads(Path(sys.argv[2]).read_bytes())
        )
        raise SystemExit(cli.main(sys.argv[3:]))
    compare(Path(sys.argv[1]).resolve(strict=True), Path(sys.argv[2]).resolve())
