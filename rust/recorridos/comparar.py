"""Independent exact comparison, including the files produced on failure."""

import hashlib
import json
import os
import shutil
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from casos import cases
from material import autonomous, call, environment


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def files(folder):
    return {
        p.relative_to(folder).as_posix(): sha(p)
        for p in sorted(folder.rglob("*"))
        if p.is_file()
    }


def compare(cli, base, target, specs, jobs):
    env = environment(base, cli)
    native = autonomous(env)
    target.mkdir(parents=True)
    data = base / "project/data"
    inputs = files(data)

    def single(spec):
        case = target / spec["name"]
        work = case / "work"
        case.mkdir()
        record = {}
        stamp = int(time.time()) + 3600
        for side, bin, settings in (
            ("python", [sys.executable, "-m", "probraw"], env),
            ("rust", [cli], native),
        ):
            if (
                side == "rust"
                and not record["python"]["changed"]
                and not any(k.startswith("data/") for k in record["python"]["outputs"])
            ):
                work.mkdir()
                (case / "python" / "data").rename(work / "data")
            else:
                shutil.copytree(data, work / "data")
            for filename, content in spec["files"].items():
                p = work / filename
                assert not p.exists() and p.resolve().is_relative_to(work)
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(content.encode("utf-8"))
            before = files(work)
            if spec["args"][0] == "metadata":
                # Keep the same inode on Linux, also preserving FileInodeChangeDate.
                source = work / spec["args"][1]
                if source.is_file() and (side == "python" or os.name == "nt"):
                    os.utime(source, (stamp, 1700000000))
            result = call([*bin, *spec["args"]], work, {**settings, **spec["env"]})
            assert side == "rust" or result.returncode in (0, 2), (
                spec["name"],
                result.returncode,
            )
            after = files(work)
            record[side] = {
                "status": result.returncode,
                "changed": [f for f in before if before[f] != after.get(f)],
                "outputs": {f: v for f, v in after.items() if f not in before},
            }
            for stream in ("stdout", "stderr"):
                output = getattr(result, stream)
                (case / (side + "." + stream)).write_bytes(output)
                record[side][stream] = hashlib.sha256(output).hexdigest()
            work.rename(case / side)
        a, b = record["python"], record["rust"]
        print(
            spec["name"],
            a["status"],
            b["status"],
            [k for k in a if a[k] != b[k]],
            a["changed"],
            flush=True,
        )
        return spec["name"], record

    with ThreadPoolExecutor(max_workers=jobs) as pool:
        report = dict(pool.map(single, specs))
    assert files(data) == inputs
    (target / "direct.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    return int(any(x["python"] != x["rust"] for x in report.values()))


if __name__ == "__main__":
    cli = Path(sys.argv[1]).resolve(strict=True)
    base = Path(sys.argv[2]).resolve(strict=True)
    specs = cases(base / "project/data")
    if len(sys.argv) > 4:
        names = set(sys.argv[4:])
        specs = [s for s in specs if s["name"] in names]
        assert len(specs) == len(names)
    sys.exit(compare(cli, base, Path(sys.argv[3]).resolve(), specs, 3))
