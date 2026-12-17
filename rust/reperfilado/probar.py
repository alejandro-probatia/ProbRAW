"""Compare the beta and two standalone CLIs with new and previously profiled DNGs."""

import hashlib
import json
import os
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "validation"))
import auto as fixture

FRESH = (
    "alias",
    "alias24",
    "local",
    "d50",
    "missing",
    "bad-json",
    "empty",
    "duplicate",
    "lab",
    "lab-text",
    "wb-ones",
    "wb-color",
    "directory",
    "work-file",
    "targets",
    "bad-recipe",
)
REPEAT = (
    "same",
    "training",
    "holdout",
    "recipe",
    "parallel",
    "minimal",
    "custom",
    "stricter",
    "legacy-beta",
    "legacy-rust",
    "edited",
    "edited-qa",
    "edited-icc",
    "alias-input",
    "hardlink",
    "collision",
    "bad-capture",
    "tamper",
)
ALIAS = "colorchecker2005_d50.json"
BUNDLED = "colorchecker24_colorchecker2005_d50.json"
sha = fixture.sha
read = fixture.read


def save(file, data):
    with file.open("x", encoding="utf8", newline="\n") as stream:
        json.dump(data, stream, indent=2, ensure_ascii=False)
        stream.write("\n")


def edit(root, folder, name, args):
    recipe = folder / "base.yml"
    chart = folder / "charts/chart.dng"
    text = recipe.read_text(encoding="utf8")
    ref = folder / "ref.json"
    data = read(ref)
    if name in ("alias", "alias24", "local"):
        args[args.index("ref.json")] = BUNDLED if name == "alias24" else ALIAS
        if name == "local":
            save(folder / ALIAS, dict(data, illuminant="D65"))
    elif name == "missing":
        args[args.index("ref.json")] = "unknown.json"
    elif name == "directory":
        args += ["--calibrated-recipe-out", "charts"]
    elif name == "targets":
        args[args.index("targets")] = "invalid"
    elif name == "work-file":
        args[args.index("work")] = "base.yml"
    elif name == "bad-json":
        ref.write_bytes(b'{"error": }')
    elif name == "bad-recipe":
        recipe.write_bytes(b"not a valid mapping")
    elif name in ("empty", "d50", "duplicate", "lab", "lab-text"):
        if name == "empty":
            data = {}
        elif name == "d50":
            data["illuminant"] = "D65"
        elif name == "duplicate":
            data["patches"][-1]["patch_id"] = data["patches"][0]["patch_id"]
        elif name == "lab":
            data["patches"][0]["reference_lab"][0] = "incorrecto"
        else:
            data["patches"][0]["reference_lab"] = list(
                map(str, data["patches"][0]["reference_lab"])
            )
        ref.write_text(json.dumps(data), encoding="utf8")
    elif name in ("wb-ones", "wb-color"):
        values = ["1.0"] * 4 if name == "wb-ones" else ["1.4", "1.0", "1.1", "1.0"]
        key = "[1.0, 1.0, 1.0, 1.0]"
        assert key in text
        recipe.write_text(text.replace(key, json.dumps(values)), encoding="utf8")
    elif name == "recipe":
        assert "demosaic_algorithm: dcb" in text
        recipe.write_text(
            text.replace("demosaic_algorithm: dcb", "demosaic_algorithm: ahd"),
            encoding="utf8",
        )
    elif name == "bad-capture":
        chart.write_bytes(b"Invalid DNG" * 128)
    elif name == "stricter":
        args += ["--qa-mean-deltae2000-max", "0.1"]
    elif name != "same":
        reserve = name == "holdout"
        replacement = root / "new.dng"
        fixture.grid(replacement, 0.965 if reserve else 0.97)
        shutil.copyfile(
            replacement, chart.with_name("second.dng") if reserve else chart
        )
        if name == "minimal":
            args += ["--profile-artifacts", "minimal"]
        if name == "parallel":
            fixture.grid(chart.with_name("next.dng"), 0.99)
            args[args.index("--profile-workers") + 1] = "2"
        if name in ("legacy-beta", "legacy-rust"):
            (folder / "work/probraw_v002").mkdir()
            (folder / "work/probraw_v002/keep.txt").write_bytes(
                b"Separate prior version"
            )
        if name == "edited":
            (folder / "work/samples_aggregated.json").write_bytes(b'{"private":true}')
        if name == "edited-qa":
            report = folder / "work/qa_session_report.json"
            report.write_text(
                json.dumps(dict(read(report), external=True)), encoding="utf8"
            )
        if name == "edited-icc":
            profile = folder / "camera.icc"
            profile.write_bytes(profile.read_bytes() + b"custom")
        if name == "alias-input":
            args += ["--calibrated-recipe-out", "base.yml"]
        if name == "hardlink":
            args += ["--calibrated-recipe-out", "link.yml"]
        if name == "collision":
            args += ["--calibrated-recipe-out", "work/samples_aggregated.json"]
        if name == "tamper":
            (record,) = list((root / "home/measurements").glob("*.json"))
            record.write_bytes(b"{}")
    (folder / "preserve.txt").write_bytes(b"Not part of the profile workflow")


def result(cmd, args, folder, env, verify, root, tag):
    before = fixture.paths.snapshot(folder)
    p = fixture.execute(cmd + args, folder, env)
    after = fixture.paths.snapshot(folder)
    for key in ("stdout", "stderr"):
        (root / (tag + "." + key)).write_bytes(getattr(p, key))
    item = {
        "code": p.returncode,
        "stdout": hashlib.sha256(p.stdout).hexdigest(),
        "stderr": hashlib.sha256(p.stderr).hexdigest(),
        "writes": {k: v for k, v in after.items() if v != "dir" and before.get(k) != v},
        "changed": sorted(k for k, v in before.items() if after.get(k) != v),
        "dirs": sorted(k for k, v in after.items() if v == "dir" and k not in before),
    }
    assert after["preserve.txt"] == before["preserve.txt"]
    if p.returncode == 0:
        report = json.loads(p.stdout)
        meta = read(folder / "camera.profile.json")
        assert (
            read(folder / "profile.json")["metadata"]
            == meta
            == report["profile"]["metadata"]
        )
        assert meta["profile_status"] == "validated"
        item["scientific"] = Path(report["profile_recipe_path"]).as_posix()
        for key in (
            "profile_recipe_path",
            "aggregated_samples",
            "development_profile_path",
            "calibrated_recipe_path",
            "qa_report_path",
        ):
            if report.get(key):
                assert (folder / report[key]).is_file(), key
        manifest = read(folder / "renders/batch_manifest.json")
        assert manifest == report["batch_manifest"]
        (entry,) = manifest["entries"]
        for key, h in (
            ("output_tiff", "output_sha256"),
            ("source_raw", "source_sha256"),
            ("proof_path", "proof_sha256"),
        ):
            assert sha(folder / entry[key]) == entry[h]
        outcome = fixture.execute(
            [
                verify,
                "verify-proof",
                entry["proof_path"],
                "--tiff",
                entry["output_tiff"],
                "--raw",
                entry["source_raw"],
            ],
            folder,
            {**env, "PROBRAW_NATIVE_ONLY": "1"},
        )
        assert outcome.returncode == 0 and not outcome.stderr
        proof = json.loads(outcome.stdout)
        assert proof["signature_valid"] and proof["status"] == "ok"
        item["proof"] = {
            "verified": True,
            "tiff": entry["output_sha256"],
            "source": entry["source_sha256"],
            "stdout": hashlib.sha256(outcome.stdout).hexdigest(),
        }
    return item


def run(root, old, cli, name):
    sample = root / name
    current = sample / "actual"
    current.mkdir(parents=True)
    env = fixture.settings(sample)
    env.update(
        PROBRAW_ARGYLL_CACHE_DIR=str(root / "argyll"),
        PROBRAW_ARGYLL_COLPROF_CACHE="yes",
        OPENBLAS_NUM_THREADS="1",
        OMP_NUM_THREADS="1",
        C2PA_TIMESTAMP_URL="http://127.0.0.1:1/stamp",
    )
    trace = sample / "delegations"
    guard = dict(env, PROBRAW_NATIVE_ONLY="1", RUST_ANYTHING_FALLBACK_LOG=str(trace))
    ref = [sys.executable, "-m", "probraw"]
    args = fixture.setup(current, "custom_paths" if name == "custom" else "held_out")
    (current / "preserve.txt").write_bytes(b"Not part of the profile workflow")
    item = {}
    if name in REPEAT:
        seed = {"legacy-beta": ref, "legacy-rust": [old]}.get(name, [cli])
        item["seed"] = result(
            seed, args, current, env if seed == ref else guard, cli, sample, "seed"
        )
        assert item["seed"]["code"] == 0, (name, "seed")
    edit(sample, current, name, args)
    item["args"] = args
    item["originals"] = {
        s: sha(current / s)
        for s in [
            "base.yml",
            "ref.json",
            "targets/a.tiff",
            *[
                f.relative_to(current).as_posix()
                for f in (current / "charts").iterdir()
            ],
        ]
    }
    for tag in ("before", "python"):
        shutil.copytree(current, sample / tag)
    for tag, prefix in (("before", [old]), ("python", ref), ("actual", [cli])):
        folder = sample / tag
        if name == "hardlink":
            os.link(folder / "base.yml", folder / "link.yml")
        step = result(
            prefix, args, folder, env if tag == "python" else guard, cli, sample, tag
        )
        item[tag] = step
        if tag != "python":
            assert all(
                sha(folder / key) == digest for key, digest in item["originals"].items()
            )
    native = item["actual"]
    beta = item["python"]
    item["different_files"] = {
        k: fixture.paths.changed_fields(read(current / k), read(sample / "python" / k))
        if k.endswith(".json")
        and k in native["writes"]
        and k in beta["writes"]
        and (current / k).is_file()
        and (sample / "python" / k).is_file()
        else []
        for k in sorted(native["writes"].keys() | beta["writes"].keys())
        if native["writes"].get(k) != beta["writes"].get(k)
    }
    if native["code"] == 0:
        reference = sample / "python"
        assert beta["code"] == 0
        item["reports"] = fixture.paths.changed_fields(
            read(sample / "actual.stdout"), read(sample / "python.stdout")
        )
        assert sha(current / "camera.icc") == sha(reference / "camera.icc")
        item["icc"] = sha(current / "camera.icc")
        active = Path(native["scientific"]).parent
        inspected = {}
        for path in (current / active).rglob("*"):
            if not path.is_file():
                continue
            rel = path.relative_to(current / active)
            other = reference / "work" / rel
            row = {"python": sha(other), "rust": sha(path)}
            if row["python"] != row["rust"]:
                assert rel.as_posix() == "development_profile.json" and name.startswith(
                    "legacy-"
                )
                row["fields"] = fixture.paths.changed_fields(read(path), read(other))
            inspected[rel.as_posix()] = row
        item["measurements"] = inspected
    if name in ("legacy-beta", "legacy-rust", "training", "minimal"):
        item["repeat"] = result([cli], args, current, guard, cli, sample, "repeat")
    if "seed" in item:
        final = fixture.paths.snapshot(current)
        protected = {}
        for index, key in enumerate(("seed", "actual", "repeat"), start=2):
            if not item.get(key, {}).get("proof"):
                break
            for file, digest in item[key]["writes"].items():
                if (
                    file.startswith("renders/")
                    and file != "renders/batch_manifest.json"
                ):
                    assert final[file] == digest
                    protected[file] = digest
            following = "actual" if index == 2 else "repeat"
            manifest = (
                f"renders/batch_manifest_v{index:03}.json"
                if item.get(following, {}).get("proof") and index < 4
                else "renders/batch_manifest.json"
            )
            assert final[manifest] == item[key]["writes"]["renders/batch_manifest.json"]
            protected[manifest] = final[manifest]
        item["preserved"] = protected
    assert trace.read_bytes() == b""
    save(sample / "record.json", item)
    print(
        name,
        [item[t]["code"] for t in ("before", "python", "actual")],
        len(native["writes"]),
        len(item["different_files"]),
        flush=True,
    )
    return item


def main():
    old, cli, lab = (Path(value).resolve() for value in sys.argv[1:4])
    lab.mkdir(parents=True)
    candidates = sys.argv[4:] or [*FRESH, *REPEAT]
    assert set(candidates) <= set(FRESH + REPEAT)
    records = {name: run(lab, old, cli, name) for name in candidates}
    save(
        lab / "reperfilado.json",
        {"previous": sha(old), "current": sha(cli), "cases": records},
    )


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) < 4:
        raise SystemExit("CONSOLA_ANTERIOR CONSOLA LAB [CASOS...]")
    main()
