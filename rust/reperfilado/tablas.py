"""Rebuild the same six CGATS tables twice with each packaged colprof."""

import json
import os
import subprocess
import sys
from pathlib import Path

from sistemas import sha, tags

MODELS = ("alias", "training", "parallel")
PROGRAM = "colprof.exe" if os.name == "nt" else "colprof"


def extract(root, name):
    profile = (root / name / "actual/camera.icc").read_bytes()
    field = tags(profile)["targ"]
    assert field.startswith(b"text\0\0\0\0CTI3") and field.endswith(b"\0")
    data = field[8:-1]
    assert b"NUMBER_OF_SETS 24" in data
    return profile, data


def build(exe, table, target):
    target.mkdir(parents=True)
    path = target / "camera_profile.ti3"
    path.write_bytes(table)
    completed = subprocess.run(
        [
            exe,
            "-v",
            "-D",
            "ProbRAW ColorChecker 24 ColorChecker 2005",
            "-ql",
            "-ag",
            "-u",
            "-R",
            "camera_profile",
        ],
        cwd=target,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        check=True,
        timeout=180,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    assert path.read_bytes() == table
    (dst,) = [p for p in target.glob("camera_profile.ic*") if p.is_file()]
    profile = dst.read_bytes()
    return {
        "file": sha(profile),
        "tags": {k: sha(v) for k, v in tags(profile).items()},
        "log": [sha(completed.stdout), sha(completed.stderr)],
    }


def main(package, windows, linux, output):
    program = package / "tools/argyll/bin" / PROGRAM
    output.mkdir(parents=True)
    cases = {}
    for name in MODELS:
        row = cases[name] = {}
        text = {}
        for origin, root in (("windows", windows), ("linux", linux)):
            source, data = extract(root, name)
            text[origin] = [
                s for s in data.splitlines() if not s.startswith(b"CREATED ")
            ]
            records = row[origin] = {
                "source": sha(source),
                "table": sha(data),
                "tags": {k: sha(v) for k, v in tags(source).items()},
            }
            for run in ("first", "again"):
                records[run] = build(program, data, output / name / origin / run)
            assert records["first"]["tags"] == records["again"]["tags"]
            print(
                name,
                origin,
                [
                    k
                    for k, v in records["tags"].items()
                    if v != records["first"]["tags"][k]
                ],
                flush=True,
            )
        assert text["windows"] == text["linux"]
    with (output / "tables.json").open("x", encoding="utf8", newline="\n") as stream:
        json.dump(
            {"executable": sha(program.read_bytes()), "cases": cases}, stream, indent=2
        )
        stream.write("\n")


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 5:
        raise SystemExit("PAQUETE WINDOWS LINUX SALIDA")
    main(*(Path(x).resolve() for x in sys.argv[1:]))
