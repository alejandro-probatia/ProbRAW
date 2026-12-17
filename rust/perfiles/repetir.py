"""Replay a completed batch or profile on private copies at identical paths.
Record the unmodified reference run separately from the time-controlled one.
"""

import argparse
import hashlib
import json
import shutil
import sys
from functools import partial
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "validation"), str(HERE.parent / "lotes")]
import auto as a
import cache as batch

from probraw.profile import export

original_job = export._process_batch_develop_job


def timed_job(job, stamps):
    # The original uses a process pool, including spawn on Windows. The
    # manifest order gives each process the clock of the corresponding RAW.
    class Clock:
        @staticmethod
        def now(tz):
            return a.datetime.fromisoformat(stamps[job[0]]).astimezone(tz)

    a.proof.datetime = Clock
    return original_job(job)


CASES = (
    "batch",
    "batch-image",
    "history",
    "nexoraw",
    "iccraw",
    "versions",
    "raw_target",
    "held_out",
    "mixed",
    "custom_paths",
    "builder",
    "nocache",
    "python-seed",
    "rejection",
    "parallel",
    "new-profile",
    "edited-report",
    "stricter",
    "relaxed",
    "nef",
)


def settings(root):
    env = a.settings(root)
    env.update(
        PROBRAW_ARGYLL_CACHE_DIR=str(root / "argyll"),
        PROBRAW_ARGYLL_COLPROF_CACHE="yes",
        OMP_NUM_THREADS="1",
        OPENBLAS_NUM_THREADS="1",
    )
    return env


def write(file, value):
    file.write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )


def invoke_reference_with_times(times, args):
    # This interpreter is only the additional Python control. The original CLI
    # run and the standalone executable never see a substituted clock.
    class Clock:
        @staticmethod
        def now(tz):
            return a.datetime.fromisoformat(times["proof"].pop(0)).astimezone(tz)

    if len(times["proof"]) > 1:
        export._process_batch_develop_job = partial(
            timed_job, stamps=tuple(times["proof"])
        )
        times["proof"].clear()
    else:
        a.proof.datetime = Clock
    a.workflow._utc_now_iso = lambda: times["status"].pop(0)
    a.sidecar._utc_now_iso = lambda: times["sidecar"].pop(0)
    code = a.oracle(args)
    assert not any(times.values()), times
    return code


def fixture(name, work):
    if name in ("stricter", "relaxed"):
        args = a.setup(work, "held_out")
        if name == "relaxed":
            args += ["--qa-mean-deltae2000-max", "0.1"]
        return args
    if name == "nef":
        from battery import NEF

        a.paths.prepare(work)
        (work / "raw").mkdir()
        from probraw.core.models import Recipe

        source = work / "raw/copy.NEF"
        shutil.copy2(NEF, source)
        # Reconstruct an existing document without requiring a local editor session.
        a.sidecar.write_raw_sidecar(
            source,
            recipe=Recipe(),
            adjustment_profiles={"detail": {"id": "D-01", "name": "Detalle"}},
        )
        return next(x.copy() for t, x, _ in a.paths.plan(True) if t == "batch-nef")
    if name in (
        "raw_target",
        "held_out",
        "mixed",
        "custom_paths",
        "builder",
        "nocache",
        "rejection",
        "new-profile",
        "edited-report",
    ):
        kind = {
            "rejection": "training_rejection",
            "builder": "raw_target",
            "nocache": "raw_target",
            "new-profile": "raw_target",
            "edited-report": "raw_target",
        }.get(name, name)
        return a.setup(work, kind)
    if name == "parallel":
        a.paths.prepare(work)
        shutil.copyfile(work / "targets/a.tiff", work / "targets/b.tiff")
        return next(x.copy() for t, x, _ in a.paths.plan(False) if t == "parallel")
    return batch.setup("batch-image" if name == "batch-image" else "batch", work)


def amend(name, work, args):
    # Simulate the editor having stored optional blocks between two exports.
    if name in ("history", "nexoraw", "iccraw"):
        current = work / "targets/test 1.dng.probraw.json"
        value = a.read(current)
        value.update(
            mtf_analysis={"id": "MTF", "slopes": [-1.25, 2.4]},
            color_samples={"samples": [{"id": "blanco", "x": 14}]},
            adjustment_profiles={
                "detail": {
                    "name": "Medición",
                    "id": "a",
                    "kind": "",
                    "discard": "other",
                },
                "icc": {"id": "b", "name": "Carta", "kind": "icc"},
            },
        )
        if name == "history":
            value["outputs"] = [{"index": i} for i in range(58)]
            write(current, value)
            for legacy in ("nexoraw", "iccraw"):
                write(
                    current.with_name("test 1.dng." + legacy + ".json"),
                    dict(value, outputs=[]),
                )
        else:
            value["schema"] = value["schema"].replace("probraw", name)
            current.rename(current.with_name("test 1.dng." + name + ".json"))
            write(current.with_name("test 1.dng." + name + ".json"), value)
            if name == "nexoraw":
                write(
                    current.with_name("test 1.dng.iccraw.json"), dict(value, outputs=[])
                )
    if name == "versions":
        (work / "render/test 1_v002.tiff").write_bytes(b"earlier image")
        (work / "render/_linear_audit/test 1_v003.scene_linear.tiff").write_bytes(
            b"earlier audit"
        )
    if name == "stricter":
        args += ["--qa-mean-deltae2000-max", "0.1"]
    if name == "relaxed":
        assert args[-2:] == ["--qa-mean-deltae2000-max", "0.1"]
        args = args[:-2]
    if name == "new-profile":
        args += ["--camera", "Cámara de ensayo", "--lens", "Objetivo 50 mm"]
    if name == "edited-report":
        args += ["--camera", "Actualizado"]
    (work / "preserve.txt").write_bytes(b"not produced by ProbRAW")
    return args


def check_proofs(cli, guard, work, document):
    for entry in document["entries"]:
        for path, digest in [
            ("source_raw", "source_sha256"),
            ("output_tiff", "output_sha256"),
            ("proof_path", "proof_sha256"),
        ]:
            assert a.sha(work / entry[path]) == entry[digest], path
        check = a.execute(
            [
                cli,
                "verify-proof",
                entry["proof_path"],
                "--tiff",
                entry["output_tiff"],
                "--raw",
                entry["source_raw"],
            ],
            work,
            guard,
        )
        assert not check.returncode, (check.returncode, check.stderr[:200])
    return len(document["entries"])


def record(root, name, work, result, before):
    after = a.paths.snapshot(work)
    for stream in ("stdout", "stderr"):
        (root / (name + "." + stream)).write_bytes(getattr(result, stream))
    return {
        "exit": result.returncode,
        "stdout": hashlib.sha256(result.stdout).hexdigest(),
        "stderr": hashlib.sha256(result.stderr).hexdigest(),
        "outputs": {k: v for k, v in after.items() if before.get(k) != v},
        "modified": sorted(k for k in before if before[k] != after.get(k)),
    }


def scenario(cli, root, name):
    work = root / "input"
    work.mkdir(parents=True)
    env = settings(root)
    args = fixture(name, work)
    fallback = root / "fallback.log"
    guard = dict(env, PROBRAW_NATIVE_ONLY="1", RUST_ANYTHING_FALLBACK_LOG=str(fallback))
    ref = [sys.executable, "-m", "probraw"]
    seed = a.execute(
        [*(ref if name == "python-seed" else [cli]), *args],
        work,
        env if name == "python-seed" else guard,
    )
    accepted = 2 if name == "rejection" else 0
    assert seed.returncode == (2 if name == "relaxed" else accepted), (
        name,
        "seed",
        seed.returncode,
        seed.stderr[:125],
    )
    if name in ("builder", "edited-report"):
        args = [
            "build-profile",
            "work/samples_aggregated.json",
            "--recipe",
            "work/recipe_profile_scientific.yml",
            "--out",
            "custom.icc",
            "--report",
            "custom.json",
        ]
        assert a.execute([cli, *args], work, guard).returncode == 0
    args = amend(name, work, args)
    if name == "stricter":
        accepted = 2
    if name == "nocache":
        for var in (env, guard):
            var["PROBRAW_ARGYLL_COLPROF_CACHE"] = "no"
    manifest = Path(args[args.index("--out") + 1]) / "batch_manifest.json"
    old = a.read(work / manifest) if (work / manifest).is_file() else None
    prior = work / (
        "raw/copy.NEF.probraw.json"
        if name == "nef"
        else "targets/test 1.dng.probraw.json"
    )
    previous = a.read(prior) if prior.exists() else {}
    before = a.paths.snapshot(work)
    a.wait_for_close(work, root / "seed")
    row = {
        "seed": seed.returncode,
        "seed_engine": "python" if name == "python-seed" else "rust",
    }
    times = {"proof": [], "sidecar": [], "status": []}
    for label, argv, settings_ in [
        ("rust", [cli], guard),
        ("python", ref, env),
        (
            "control",
            [
                sys.executable,
                str(Path(__file__).resolve()),
                "--control",
                str(root / "utc.json"),
            ],
            env,
        ),
    ]:
        shutil.copytree(root / "seed", work)
        assert a.paths.snapshot(work) == before
        start = a.now().replace(microsecond=0)
        result = a.execute([*argv, *args], work, settings_)
        stop = a.now()
        data = record(root, label, work, result, before)
        row[label] = data
        a.wait_for_close(work, root / label)
        folder = root / label
        if label == "rust":
            if result.returncode != accepted:
                raise RuntimeError(
                    (name, "rerun", result.returncode, result.stderr[:200])
                )
            # Check all originals as well as previous render, audit and Proof.
            replaceable = {
                "camera.icc",
                "profile.json",
                "camera.profile.json",
                "custom.json",
                "custom.icc",
                "custom.profile.json",
                "work/qa_session_report.json",
                manifest.as_posix(),
            }
            assert all(
                p in replaceable
                or p.endswith((".dng.probraw.json", ".NEF.probraw.json"))
                for p in data["modified"]
            ), data["modified"]
            row["previous_proofs"] = check_proofs(cli, guard, folder, old) if old else 0
            row["new_proofs"] = 0
            if name == "stricter":
                assert old and old == a.read(folder / manifest)
                assert not list((folder / "renders").rglob("*_v002*"))
                assert (
                    a.read(folder / "work/qa_session_report.json")["status"]
                    == "rejected"
                )
            if (old and name != "stricter") or name == "relaxed":
                new = a.read(folder / manifest)
                row["new_proofs"] = check_proofs(cli, guard, folder, new)
                assert len(new["entries"]) == (len(old["entries"]) if old else 1)
                if name == "relaxed":
                    assert (
                        not old
                        and a.read(folder / "work/qa_session_report.json")["status"]
                        == "validated"
                    )
                for entry in new["entries"]:
                    if old:
                        assert entry["output_tiff"].endswith(
                            "_v004.tiff" if name == "versions" else "_v002.tiff"
                        )
                    else:
                        assert "_v002" not in entry["output_tiff"]
                    times["proof"].append(
                        a.read(folder / entry["proof_path"])["generated_at_utc"]
                    )
                    side = folder / (entry["source_raw"] + ".probraw.json")
                    if side.is_file():
                        doc = a.read(side)
                        times["sidecar"].append(doc["updated_at"])
                        row["history"] = len(doc["outputs"])
                        assert doc["outputs"][-1]["tiff_path"] == entry["output_tiff"]
                        if previous:
                            assert previous["created_at"] == doc["created_at"]
                        if name in ("history", "iccraw", "nexoraw"):
                            assert (
                                doc["mtf_analysis"]["id"] == "MTF"
                                and doc["color_samples"]["samples"][0]["id"] == "blanco"
                            )
                            assert doc["adjustment_profiles"]["detail"] == {
                                "id": "a",
                                "name": "Medición",
                                "kind": "detail",
                            }
                            if name == "history":
                                assert doc["outputs"][:-1] == [
                                    {"index": i} for i in range(9, 58)
                                ]
                            else:
                                assert len(doc["outputs"]) == 2
            if args[0] == "auto-profile-batch":
                status = a.read(folder / "profile.json")["metadata"][
                    "session_profile_status"
                ]
                times["status"].append(status["generated_at"])
                row["status"] = status["status"]
            for values in times.values():
                for v in values:
                    assert start <= a.datetime.fromisoformat(v) <= stop
            write(root / "utc.json", times)
    assert fallback.read_bytes() == b""
    row["delegations"] = 0
    row["direct"] = a.different(
        row["rust"], row["python"], root / "rust", root / "python"
    )
    row["controlled"] = a.different(
        row["rust"], row["control"], root / "rust", root / "control"
    )
    assert all(row[k]["exit"] == accepted for k in ("rust", "python", "control")), name
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--only", choices=CASES, nargs="+")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    root = args.out.resolve()
    root.mkdir(exist_ok=False, parents=True)
    cli, _, build = a.identity()
    build.pop("desktop_sha256")
    build["cases"] = {}
    for name in args.only or CASES:
        case = scenario(cli, root / name, name)
        build["cases"][name] = case
        write(root / "repeat.json", build)
        print(
            name,
            case["rust"]["exit"],
            len(case["direct"]),
            str(case["controlled"])[:250],
            flush=True,
        )
    assert a.sha(cli) == build["cli_sha256"]
    return int(
        any(
            c["direct" if args.strict else "controlled"]
            for c in build["cases"].values()
        )
    )


if __name__ == "__main__":
    if sys.flags.optimize:
        raise SystemExit("Ejecutar sin -O")
    if sys.argv[1:2] == ["--control"]:
        sys.exit(invoke_reference_with_times(a.read(Path(sys.argv[2])), sys.argv[3:]))
    sys.exit(main())
