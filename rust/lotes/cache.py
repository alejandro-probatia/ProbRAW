"""Exercise the CLI against the original in disposable copies with isolated homes."""

from pathlib import Path
import json, sys, shutil, tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "validation"))
import auto as a

CASES = [
    "plain",
    "explicit",
    "srgb",
    "audit",
    "disabled",
    "broken",
    "small",
    "unicode",
    "batch",
    "batch-session",
    "batch-file",
    "batch-srgb-disabled",
    "batch-parent",
    "batch-tilde",
    "batch-default",
    "batch-image",
    "batch-out",
    "profile",
    "nef",
]


def setup(name, work):
    if name == "profile":
        args = a.setup(work, "mixed")
        with (work / "base.yml").open("a", encoding="utf-8") as f:
            f.write("\nuse_cache: true\n")
        return [*args, "--cache-dir", "números"]
    a.paths.prepare(work)
    generic = name in ("srgb", "audit") or name.startswith("batch")
    recipe = a.read(work / ("srgb.json" if generic else "r.json"))
    recipe["use_cache"] = name not in ("disabled", "batch-srgb-disabled")
    (work / "develop.json").write_text(json.dumps(recipe), encoding="utf-8")
    source = "targets/niño 1.dng" if name == "unicode" else "targets/test 1.dng"
    if name == "nef":
        from battery import NEF

        source = "targets/test 1.NEF"
        shutil.copyfile(NEF, work / source)
    elif name != "batch-image":
        a.make_dng(work / source)
    if name.startswith("batch"):
        args = next(x.copy() for t, x, _ in a.paths.plan(False) if t == "generic")
        args[args.index("--recipe") + 1] = "develop.json"
        if name == "batch-session":
            (work / "targets").rename(work / "01_ORG")
            args[args.index("targets")] = "01_ORG"
        elif name == "batch-parent":
            (work / "00_configuraciones").mkdir()
            (work / "02_DRV").mkdir()
        elif name == "batch-out":
            (work / "02_DRV").mkdir()
            args[args.index("--out") + 1] = "02_DRV/output"
        elif name == "batch-tilde":
            args.extend(["--cache-dir", "~/mis datos"])
        elif name != "batch-default":
            if name == "batch-file":
                (work / "números").write_bytes(b"keep")
            args.extend(["--cache-dir", "números"])
        assert "--no-c2pa" in args
        return args
    args = ["develop", source, "--recipe", "develop.json", "--out", "out.tiff"]
    if name != "plain":
        args += ["--cache-dir", "números"]
    if name == "audit":
        args += ["--audit-linear", "audit.tiff"]
    if name == "broken":
        (work / "números").write_bytes(b"keep")
    return args


# A third process preserves the original two runs. Only the observed Proof
# and sidecar times are supplied to this additional control.
CLOCK = """
import sys
from datetime import datetime
from probraw import cli,sidecar
from probraw.provenance import probraw_proof as proof
class Clock:
    @staticmethod
    def now(tz):
        return datetime.fromisoformat(sys.argv[1]).astimezone(tz)
proof.datetime=Clock
if sys.argv[2]:sidecar._utc_now_iso=lambda:sys.argv[2]
raise SystemExit(cli.main(sys.argv[3:]))
"""


def trial(root, cli, name):
    work = root / "input"
    work.mkdir()
    args = setup(name, work)
    env = a.settings(root)
    env.update(
        PROBRAW_ARGYLL_CACHE_DIR=str(root / "argyll"),
        PROBRAW_ARGYLL_COLPROF_CACHE="yes",
        OMP_NUM_THREADS="1",
        OPENBLAS_NUM_THREADS="1",
    )
    if name == "small":
        env["PROBRAW_DEMOSAIC_CACHE_MAX_GB"] = "0.000001"
    if name in ("batch-tilde", "batch-default"):
        # Never populate the operator's home, even when testing the default.
        (work / "private-home").mkdir()
        env.update(
            HOME=str(work / "private-home"), USERPROFILE=str(work / "private-home")
        )
    trace = root / "fallback.log"
    guard = dict(env, PROBRAW_NATIVE_ONLY="1", RUST_ANYTHING_FALLBACK_LOG=str(trace))
    before = a.paths.snapshot(work)
    shutil.copytree(work, root / "saved")
    controlled = name.startswith("batch") and name != "batch-file"
    if controlled:
        shutil.copytree(work, root / "same-time")
    row = {"originals_unchanged": True}
    for system, cmd, settings in [
        ("rust", [cli], guard),
        ("python", [sys.executable, "-m", "probraw"], env),
    ]:
        start = a.now().replace(microsecond=0)
        result = a.execute([*cmd, *args], work, settings)
        end = a.now()
        row[system] = a.record(work, system, result, before)
        if system == "rust" and controlled:
            assert result.returncode == 0
            manifest = work / args[args.index("--out") + 1] / "batch_manifest.json"
            (entry,) = a.read(manifest)["entries"]
            stamp = a.read(work / entry["proof_path"])["generated_at_utc"]
            verify = a.execute(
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
            assert verify.returncode == 0
            row["proof_exit"] = verify.returncode
            meta = list(work.rglob("*.dng.probraw.json"))
            updated = a.read(meta[0])["created_at"] if meta else ""
            for v in (stamp, updated):
                if v:
                    assert start <= a.datetime.fromisoformat(v) <= end
        a.wait_for_close(work, root / system)
        if system == "rust":
            a.wait_for_close(root / "saved", work)
    assert not trace.read_bytes()
    row["delegations"] = 0
    row["differences"] = a.different(
        row["rust"], row["python"], root / "rust", root / "python"
    )
    if controlled:
        a.wait_for_close(root / "same-time", work)
        result = a.execute(
            [sys.executable, "-c", CLOCK, stamp, updated, *args], work, env
        )
        row["controlled"] = a.record(work, "control", result, before)
        row["controlled_differences"] = a.different(
            row["rust"], row["controlled"], root / "rust", work
        )
    return row


def main(folder, names):
    folder.mkdir(parents=True, exist_ok=False)
    cli, _, data = a.identity()
    data["tests"] = {}
    for name in names:
        with tempfile.TemporaryDirectory(dir=folder) as temp:
            row = trial(Path(temp), cli, name)
            data["tests"][name] = row
            print(
                name,
                *[
                    (
                        t,
                        row[t]["exit"],
                        sum(path.endswith(".npy") for path in row[t]["outputs"]),
                    )
                    for t in ("python", "rust")
                ],
                len(row["differences"]),
                flush=True,
            )
        (folder / "cache.json").write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
            newline="\n",
        )
    assert a.sha(cli) == data["cli_sha256"]
    return int(
        any(
            r["differences"] or r.get("controlled_differences")
            for r in data["tests"].values()
        )
    )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Sin -O")
    raise SystemExit(main(Path(sys.argv[1]).resolve(), sys.argv[2:] or CASES))
