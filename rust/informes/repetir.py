"""Keep direct results and independently compare exact reports with a shared clock."""

import json
import os
import sys
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path

from medir import (
    PROOF,
    SAMPLES,
    autonomous,
    call,
    cases,
    environment,
    hashes,
    sha,
    source,
    summary,
)


def check(cli, base, target):
    target.mkdir(parents=True)
    rows = {}
    plans = {
        s["name"]: s["args"]
        for s in cases(base / "project/data")
        if s["name"] in ("ext-cgats", "ext-tune-write")
    }
    plans.update(
        {
            "proof": ["metadata", PROOF, "--out", "meta.json"],
            "samples": ["metadata", SAMPLES, "--out", "meta.json"],
        }
    )
    for label, args in plans.items():
        times = label.startswith("ext-")
        steps = ["python", "rust", "replay"] if times else ["python", "rust"]
        if label == "ext-tune-write" and sys.platform == "linux":
            steps.append("snapshot")
        with tempfile.TemporaryDirectory(dir=target.parent) as folder:
            root = Path(folder)
            work = root / "project"
            source(base, work)
            env = environment(root, cli)
            native = autonomous(env)
            access = int(time.time()) + 3600
            inputs = hashes(work / "data")
            row = rows[label] = {}
            for step in steps:
                if not times and (step == "python" or os.name == "nt"):
                    os.utime(work / args[1], (access, 1700000000))
                prefix = [sys.executable, "-m", "probraw"]
                if step == "rust":
                    prefix = [cli]
                if step in ("replay", "snapshot"):
                    prefix = [
                        sys.executable,
                        str(Path(__file__).resolve()),
                        "--clock",
                        row["rust"]["utc"],
                        str(row["rust"]["available"]) if step == "snapshot" else "-",
                    ]
                start = datetime.now(UTC)
                result = call([*prefix, *args], work, native if step == "rust" else env)
                end = datetime.now(UTC)
                assert result.returncode == 0 and not result.stderr, (
                    label,
                    step,
                    result.stderr[:160],
                )
                files = hashes(work)
                assert hashes(work / "data") == inputs
                outputs = {k: v for k, v in files.items() if not k.startswith("data/")}
                raw = (work / args[-1]).read_bytes()
                rec = row[step] = {
                    "status": result.returncode,
                    "stdout": sha(result.stdout),
                    "stderr": sha(result.stderr),
                    "outputs": outputs,
                }
                if times:
                    stamp = summary(label, raw)["utc"]
                    if label == "ext-tune-write":
                        hw = json.loads(raw)["hardware"]
                        rec["available"] = hw["available_memory_bytes"]
                        if sys.platform == "linux":
                            assert 0 < rec["available"] <= hw["total_memory_bytes"]
                            if step == "snapshot":
                                assert rec["available"] == row["rust"]["available"]
                    if step in ("python", "rust"):
                        assert start <= datetime.fromisoformat(stamp) <= end
                        rec["interval"] = [start.isoformat(), end.isoformat()]
                    else:
                        assert stamp == row["rust"]["utc"]
                    rec["utc"] = stamp
                else:
                    doc = json.loads(raw)
                    assert doc == json.loads(result.stdout)
                    rec["proof"] = doc["probraw_proof"]["status"]
                    rec["c2pa"] = doc["c2pa"]["status"]
                    rec["exif"] = doc["exif_gps"]["status"]
                dest = target / label / step
                dest.mkdir(parents=True)
                (dest / "stdout").write_bytes(result.stdout)
                for file in outputs:
                    (dest / file).parent.mkdir(parents=True, exist_ok=True)
                    (work / file).rename(dest / file)
            print(
                label,
                [
                    (
                        side,
                        r["outputs"] == row["rust"]["outputs"],
                        r["stdout"] == row["rust"]["stdout"],
                        r.get("proof"),
                    )
                    for side, r in row.items()
                ],
                flush=True,
            )
    (target / "cotejo.json").write_text(
        json.dumps({"cli": sha(cli.read_bytes()), "results": rows}, indent=2) + "\n",
        encoding="utf8",
        newline="\n",
    )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Sin -O")
    if sys.argv[1] == "--clock":
        from probraw import cli, performance
        from probraw.profile import builder

        stamp = datetime.fromisoformat(sys.argv[2])

        class Clock:
            @staticmethod
            def now(tz):
                return stamp.astimezone(tz)

        builder.datetime = performance.datetime = Clock
        if sys.argv[3] != "-":
            # Supply only the observed available bytes. The reference obtains
            # the total and computes the policy, signature and report itself.
            available = int(sys.argv[3])
            read_memory = performance._linux_memory_bytes

            def snapshot():
                total, _ = read_memory()
                assert 0 < available <= total
                return total, available

            performance._linux_memory_bytes = snapshot
        raise SystemExit(cli.main(sys.argv[4:]))
    check(
        Path(sys.argv[1]).resolve(strict=True),
        Path(sys.argv[2]).resolve(strict=True),
        Path(sys.argv[3]).resolve(),
    )
