"""Check the last Rust Anything gates for both binaries, without running the oracle.

The summary contains counts and source hashes only. It never copies fixture
paths, local usernames, embedded keys or the recorded requests themselves.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import platform
import re
import tomllib

ROOT = Path(__file__).resolve().parent
REPORT = ROOT / "units.json"


def read_gate(unit):
    crate = (ROOT / "app" / unit["path"]).resolve()
    path = crate / ".rust-anything/last-gate.json"
    if not path.exists() or not (crate / "cases.jsonl").exists():
        raise SystemExit(f"Missing local gate or recording in {crate.name}. See rust/HANDOFF.md")
    gate = json.loads(path.read_bytes())
    behavior = gate["behavior"]
    count = len((crate / "cases.jsonl").read_bytes().splitlines())
    checks = {c["name"]: c for c in gate["checks"]}
    comparison = gate["comparison"]
    if (gate["schema"] != "rust-anything/gate@1" or not gate["passed"] or gate["failed"]
            or not count or count != behavior["matched"] or count != behavior["total"]
            or len(checks) != 20 or not all(c["passed"] for c in checks.values())
            or gate["held_out"]["failed"] or comparison.get("float_tolerance") is not None
            or not comparison["messages"]
            or any(comparison[k] for k in ("ignore_key_order","unchecked_messages","known_diffs","dropped"))):
        raise SystemExit(f"Review {crate.name}: gate or strict comparison failed")
    cov = re.search(r"ran (\d+) of the original's (\d+) lines",checks["coverage"]["detail"])
    config = json.loads((crate / "rust-anything.json").read_bytes())
    files = sorted((crate / "src").rglob("*.rs"))
    digests = {path.relative_to(crate).as_posix():
               hashlib.sha256(path.read_bytes().replace(b"\r\n",b"\n")).hexdigest() for path in files}
    return dict(crate=crate.relative_to(ROOT).as_posix(), entry=unit.get("entry","cli"), commands=unit["commands"],
                contract=config["unit"], recorded=count, exact=behavior["matched"],
                checks=len(checks), contract_lines=list(map(int,cov.groups())) if cov else None,
                held_out=gate["held_out"], measured_utc=gate["at"], source_sha256=digests)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save",action="store_true",help="write a new local snapshot")
    parser.add_argument("--sources",action="store_true",help="only verify the saved Rust source hashes")
    opts = parser.parse_args()
    config = json.loads((ROOT / "app/rust-anything.json").read_bytes())
    commands = [command for entry in config["units"] for command in entry["commands"]]
    if sorted(commands) != sorted([config["name"], *config["commands"]]):
        raise SystemExit("Missing or duplicate CLI handler")
    if opts.sources:
        if opts.save:
            raise SystemExit("Cannot regenerate the report from source hashes alone")
        snapshot = json.loads(REPORT.read_bytes())
        for row in snapshot["units"]:
            crate = ROOT / row["crate"]
            files = sorted((crate / "src").rglob("*.rs"))
            hashes = {path.relative_to(crate).as_posix():
                      hashlib.sha256(path.read_bytes().replace(b"\r\n",b"\n")).hexdigest()
                      for path in files}
            if hashes != row["source_sha256"]:
                raise SystemExit(f"Review changed Rust sources in {row['crate']}")
        print("Source snapshot matches. This does not run the recorded tests.")
        return
    rows = [read_gate(unit) for unit in config["units"]]
    desktop = tomllib.loads((ROOT/"desktop/Cargo.toml").read_text(encoding="utf-8"))
    rows.append(read_gate(dict(path=desktop["dependencies"]["session-rs"]["path"],
                               entry="desktop", commands=[])))
    arch = {"amd64": "x86_64"}.get(platform.machine().lower(), platform.machine().lower())
    snapshot = dict(tool="rust-anything 6.0.0", platform=f"{platform.system().lower()}-{arch}",
                    exact=sum(r["exact"] for r in rows), units=rows)
    if opts.save:
        REPORT.write_text(json.dumps(snapshot,ensure_ascii=False,indent=2)+"\n",
                          encoding="utf-8",newline="\n")
    for row in rows:
        print(f"{row['crate']:<21} {row['exact']:>5} exact. Contract lines {row['contract_lines']}")
    print(f"{len(rows)} gates passed, {snapshot['exact']} recorded cases matched")


if __name__ == "__main__":
    main()
