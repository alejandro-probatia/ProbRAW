"""Audit the archived case folders, including the independent clock control."""

import argparse
import hashlib
import json
from pathlib import Path


def inventory(root):
    data = json.loads((root / "result.json").read_bytes())
    report = {"cli": data["cli"], "trees": {}}
    for label, comparison in data["control"].items():
        trees = {}
        for client, record in [
            ("python", data["commands"][label]["python"]),
            ("rust", comparison["rust"]),
            ("control", comparison["python"]),
        ]:
            folder = root / client / label
            assert folder.is_dir() and not folder.is_symlink()
            entries = list(folder.rglob("*"))
            assert not any(p.is_symlink() for p in entries)
            paths = sorted(
                p.relative_to(folder).as_posix() for p in entries if p.is_dir()
            )
            files = {
                p.relative_to(folder.parent).as_posix(): hashlib.sha256(
                    p.read_bytes()
                ).hexdigest()
                for p in entries
                if p.is_file()
            }
            assert files == record["files"], label
            if "directories" in record:
                assert paths == record["directories"]
            trees[client] = {"directories": paths, "files": sorted(files)}
        assert trees["python"] == trees["rust"] == trees["control"]
        report["trees"][label] = trees
    return report


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O")
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("cases", type=Path)
    args.add_argument("out", type=Path)
    options = args.parse_args()
    result = inventory(options.cases)
    with options.out.open("x", encoding="utf-8", newline="\n") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(len(result["trees"]), "lotes cotejados")
