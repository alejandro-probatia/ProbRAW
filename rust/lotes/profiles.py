"""Exercise multi-capture profiling, cache shards and rejection order.
The original reference runner is used without changing its CLI or timestamps.
"""

from pathlib import Path
from unittest.mock import patch
import tempfile
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "validation"))
import auto as a

CASES = {
    # source-plan, CLI workers, environment fallback
    "serial": ("mixed", "1", "4"),
    "parallel": ("mixed", "2", "1"),
    "automatic": ("mixed", "0", "1"),
    "environment": ("mixed", None, "2"),
    "bounded": ("mixed", "8", "3"),
    "invalid_capture": ("damaged_capture", "2", None),
    "bad_holdout": ("damaged_holdout", "2", None),
    "multi_damaged": ("mixed", "2", None),
    "equals": ("mixed", "2", None),
    "unusable": ("broken", "3", None),
    "reserve": ("held_out", "2", None),
    "target": ("raw_target", "2", None),
}


def trial(case, root, cli):
    fixture, workers, configured = CASES[case]
    setup, settings = a.setup, a.settings

    def env(folder):
        values = settings(folder)
        values.update(OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1")
        if configured:
            values["PROBRAW_PROFILE_WORKERS"] = configured
        return values

    def prepare(folder, name):
        args = setup(folder, name)
        i = args.index("--profile-workers")
        del args[i : i + 2]
        if case == "equals":
            args += ["--profile-workers=" + workers]
        elif workers:
            args += ["--profile-workers", workers]
        if case in {"reserve", "target"}:
            a.grid(folder / "charts/extra.dng", 0.975)
        if case == "multi_damaged":
            (folder / "charts/zzz.dng").write_bytes(b"not an image" * 64)
        if case == "reserve":
            a.grid(folder / "charts/zlast.dng", 0.96)
            args[args.index("--validation-holdout-count") + 1] = "2"
        if case == "bounded":
            args += ["--profile-artifacts", "minimal"]
        with (folder / "base.yml").open("a", encoding="utf-8") as f:
            f.write("\nuse_cache: true\n")
        if case == "equals":
            return [*args, "--cache-dir=números"]
        return [*args, "--cache-dir", "números"]

    with patch.object(a, "setup", prepare), patch.object(a, "settings", env):
        result = a.exercise(cli, root, fixture, root / "colprof")
    result["configured_workers"] = configured
    if result["native"]["exit"] == 0:
        ref = a.read(root / fixture / "direct.stdout")
        native = a.read(root / fixture / "native.stdout")
        for key in ["chart_captures_used", "chart_captures_skipped"]:
            assert ref[key] == native[key]
        result["used"] = ref["chart_captures_used"]
        result["skipped"] = [
            {"file": Path(v["capture"]).name, "reason": v["reason"], "pass": v["pass"]}
            for v in ref["chart_captures_skipped"]
        ]
        if case == "multi_damaged":
            assert result["used"] == 2
            assert (
                sum(v["reason"] == "processing_error" for v in result["skipped"]) == 2
            )
    for system in ("native", "direct"):
        f = root / fixture / (system + ".stderr")
        if f.exists():
            b = f.read_bytes()
            result[system]["warnings"] = {
                "lines": len(b.splitlines()),
                "colour": b.count(b"colour-science.org"),
            }
    return result


def main(folder, names):
    folder.mkdir(parents=True, exist_ok=False)
    cli, _, data = a.identity()
    data["tests"] = {}
    for name in names:
        with tempfile.TemporaryDirectory(dir=folder) as temp:
            row = trial(name, Path(temp), cli)
            data["tests"][name] = row
            print(
                name,
                row["expected_outcome"],
                row["native"]["exit"],
                row["direct"]["exit"],
                sum(k.endswith(".npy") for k in row["native"]["outputs"]),
                list(row["controlled_differences"])[:9],
                row["native"]["warnings"],
                row["direct"]["warnings"],
                flush=True,
            )
        (folder / "profiles.json").write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
            newline="\n",
        )
    return int(
        any(
            not row["expected_outcome"]
            or row["direct_differences"]
            or row["controlled_differences"]
            for row in data["tests"].values()
        )
    )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Sin -O")
    raise SystemExit(main(Path(sys.argv[1]).resolve(), sys.argv[2:] or CASES))
