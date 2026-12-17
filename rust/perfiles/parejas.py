"""Independent ICC builds with matched clock inputs, no shared cache or profile.

Compile a small barrier in a private folder. Each client prepares its own
CTI3 file. The two real colprof processes start in the same wall-clock second.
Only the Python control is given the dates observed in the Rust execution.
"""

import argparse
import concurrent.futures
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [
    str(HERE.parent / "validation"),
    str(HERE.parent / "lotes"),
    str(HERE.parents[1] / "src"),
]
import independent
import tifffile
from repetir import a, check_proofs, record, settings, write

from probraw.core.external import external_tool_path
from probraw.profile import builder

CASES = (
    "mixed",
    "held_out",
    "raw_target",
    "repeated",
    "custom_paths",
    "training_rejection",
)
NS = 1_000_000_000


def wait(path):
    stop = time.monotonic() + 80
    while not path.is_file():
        if time.monotonic() > stop:
            raise TimeoutError(path.name)
        time.sleep(0.01)
    return path


def reference(args):
    barrier = Path(os.environ["PAIR_CLOCK"])
    native = barrier.parent / "rust"
    calls = []

    class TargetTime:
        @staticmethod
        def now(tz):
            calls.append("cti3")
            wait(barrier / "rust/ready")
            body = (barrier / "rust/input.ti3").read_bytes()
            [created] = re.findall(rb'^CREATED "([^"]+)"\r?$', body, re.MULTILINE)
            return a.datetime.fromisoformat(created.decode()).astimezone(tz)

    def status_time():
        calls.append("status")
        # An earlier run may already have a manifest and profile at these paths.
        wait(barrier / "completed")
        return a.read(wait(native / "profile.json"))["metadata"][
            "session_profile_status"
        ]["generated_at"]

    def entry():
        [item] = a.read(wait(native / "renders/batch_manifest.json"))["entries"]
        return item

    class ProofTime:
        @staticmethod
        def now(tz):
            calls.append("proof")
            return a.datetime.fromisoformat(
                a.read(native / entry()["proof_path"])["generated_at_utc"]
            ).astimezone(tz)

    def sidecar_time():
        calls.append("sidecar")
        return a.read(native / (entry()["source_raw"] + ".probraw.json"))["updated_at"]

    builder.datetime = TargetTime
    a.workflow._utc_now_iso = status_time
    a.proof.datetime = ProofTime
    a.sidecar._utc_now_iso = sidecar_time
    code = a.oracle(args)
    write(barrier / "events.json", calls)
    return code


def barrier(root):
    tool = Path(external_tool_path("colprof")).resolve(strict=True)
    wrapper = root / "tools"
    wrapper.mkdir()
    exe = wrapper / ("colprof.exe" if os.name == "nt" else "colprof")
    subprocess.run(
        ["rustc", "--edition=2024", HERE / "colprof.rs", "-o", exe],
        cwd=root,
        check=True,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    return tool, wrapper


def launch_pair(root, argv, envs):
    gate = root / "clock"
    start = time.time_ns()
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        running = {
            client: pool.submit(a.execute, argv[client], root / client, envs[client])
            for client in argv
        }
        while not all((gate / client / "ready").is_file() for client in running):
            for client, task in running.items():
                if task.done():
                    proc = task.result()
                    raise RuntimeError((client, proc.returncode, proc.stderr[:480]))
            if time.time_ns() - start > 75 * NS:
                raise TimeoutError("colprof rendezvous")
            time.sleep(0.005)
        # Leave at least 150 ms for both launchers to read the start time.
        target = ((time.time_ns() + 150_000_000) // NS + 1) * NS + 20_000_000
        (gate / "tmp").write_text(str(target), encoding="ascii")
        (gate / "tmp").rename(gate / "launch")
        try:
            running["rust"].result()
        finally:
            (gate / "completed").touch(exist_ok=False)
        results = {client: task.result() for client, task in running.items()}
    return results, start, target, time.time_ns()


def scenario(root, cli, tool, wrapper, name):
    seed = root / "seed"
    seed.mkdir(parents=True)
    gate = root / "clock"
    gate.mkdir()
    case = "raw_target" if name == "repeated" else name
    args = a.setup(seed, case)
    fallback = root / "fallback.log"
    if name == "repeated":
        first = settings(root)
        first.update(
            PROBRAW_ARGYLL_COLPROF_CACHE="no",
            PROBRAW_NATIVE_ONLY="1",
            RUST_ANYTHING_FALLBACK_LOG=str(fallback),
            PROBRAW_PROOF_KEY="key.pem",
            PROBRAW_PROOF_PUBLIC_KEY="public.pem",
        )
        assert a.execute([cli, *args], seed, first).returncode == 0
        # The previous ICC is an output from the completed session. No cache
        # or prior profile is available to colprof in its own temporary cwd.
        # Save the old signature for an independent recheck below.
    before = a.paths.snapshot(seed)
    clients = {
        "rust": [cli, *args],
        "python": [sys.executable, str(Path(__file__).resolve()), "--control", *args],
    }
    envs = {}
    for client in clients:
        work = root / client
        shutil.copytree(seed, work)
        assert before == a.paths.snapshot(work)
        home = root / (client + "-private")
        home.mkdir()
        env = settings(home)
        env.update(
            PROBRAW_ARGYLL_COLPROF_CACHE="no",
            PROBRAW_TOOL_DIR=str(wrapper),
            PAIR_CLIENT=client,
            PAIR_ARGYLL=str(tool),
            PAIR_CLOCK=str(gate),
            PROBRAW_PROOF_KEY="key.pem",
            PROBRAW_PROOF_PUBLIC_KEY="public.pem",
            HOME=str(home),
            USERPROFILE=str(home),
        )
        if client == "rust":
            env.update(
                PROBRAW_NATIVE_ONLY="1", RUST_ANYTHING_FALLBACK_LOG=str(fallback)
            )
        envs[client] = env
    procs, start, target, stop = launch_pair(root, clients, envs)
    row = {
        "cache": False,
        "proofs": 0,
        "prior_proofs": 0,
        "clocks": a.read(gate / "events.json"),
    }
    expected = 2 if case == "training_rejection" else 0
    assert row["clocks"] == ["cti3", "status"] + ([] if expected else ["proof"]) + (
        ["sidecar"] if case == "raw_target" else []
    )
    for client, proc in procs.items():
        place = root / client
        trace = gate / client
        item = record(root, client, place, proc, before)
        assert item["exit"] == expected, (client, proc.returncode, proc.stderr[:450])
        allowed = {
            "camera.icc",
            "camera.profile.json",
            "profile.json",
            "renders/batch_manifest.json",
            "targets/target.dng.probraw.json",
        }
        assert set(item["modified"]) <= allowed
        assert not list((root / (client + "-private") / "argyll").rglob("*"))
        assert a.sha(trace / "output.icc") == a.sha(place / "camera.icc")
        details = independent.icc(place / "camera.icc")
        times = [
            details["target_created"],
            a.read(place / "profile.json")["metadata"]["session_profile_status"][
                "generated_at"
            ],
        ]
        t0, t1 = map(int, (trace / "interval").read_text().split())
        assert target - 10_000_000 <= t0 < t1 <= stop
        item.update(
            launch_ms=(t0 - target) // 1_000_000,
            elapsed_ms=(t1 - t0) // 1_000_000,
            icc_sha256=details["sha256"],
            icc_date=details["created"],
            tag_count=len(details["tags"]),
            cti3_sha256=a.sha(trace / "input.ti3"),
            arguments=a.sha(trace / "args"),
        )
        if not expected:
            doc = a.read(place / "renders/batch_manifest.json")
            [entry] = doc["entries"]
            row["proofs"] += check_proofs(cli, envs["rust"], place, doc)
            if name == "repeated":
                row["prior_proofs"] += check_proofs(
                    cli,
                    envs["rust"],
                    place,
                    a.read(seed / "renders/batch_manifest.json"),
                )
                assert entry["output_tiff"].endswith("_v002.tiff")
            tiff = place / entry["output_tiff"]
            with tifffile.TiffFile(tiff) as tif:
                [page] = tif.pages
                assert page.tags[34675].value == (trace / "output.icc").read_bytes()
            item["tiff_sha256"] = a.sha(tiff)
            times.append(a.read(place / entry["proof_path"])["generated_at_utc"])
            if case == "raw_target":
                side = a.read(place / (entry["source_raw"] + ".probraw.json"))
                times.append(side["updated_at"])
        for stamp in times:
            assert (
                start // NS <= a.datetime.fromisoformat(stamp).timestamp() <= stop / NS
            )
        row[client] = item
    assert not fallback.read_bytes()
    row["delegations"] = 0
    row["differences"] = a.different(
        row["rust"], row["python"], root / "rust", root / "python"
    )
    for field in ("cti3_sha256", "arguments", "icc_sha256", "tiff_sha256", "icc_date"):
        if row["rust"].get(field) != row["python"].get(field):
            row["differences"][field] = []
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--only", choices=CASES, nargs="+")
    args = parser.parse_args()
    root = args.out.resolve()
    root.mkdir(exist_ok=False, parents=True)
    tool, wrapper = barrier(root)
    cli, _, build = a.identity()
    build.pop("desktop_sha256")
    build.update(colprof_sha256=a.sha(tool), cases={})
    for name in args.only or CASES:
        case = scenario(root / name, cli, tool, wrapper, name)
        build["cases"][name] = case
        write(root / "pairs.json", build)
        print(
            name,
            case["rust"]["exit"],
            case["rust"]["launch_ms"],
            case["python"]["launch_ms"],
            str(case["differences"])[:300],
            flush=True,
        )
    assert a.sha(tool) == build["colprof_sha256"] and a.sha(cli) == build["cli_sha256"]
    return int(any(c["differences"] for c in build["cases"].values()))


if __name__ == "__main__":
    if sys.flags.optimize:
        raise SystemExit("Ejecutar sin -O")
    if sys.argv[1:2] == ["--control"]:
        sys.exit(reference(sys.argv[2:]))
    sys.exit(main())
