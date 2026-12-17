"""Reúne las pruebas de geometría, los cinco estados instrumentados y los PNG."""

import argparse
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from consola import visual


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("layout", type=Path)
    parser.add_argument("probe", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    args.out.mkdir(parents=True)
    file = args.out / "visual.json"
    visual.main(file, args.layout, args.probe)
    for size, report in json.loads(file.read_bytes()).items():
        folder = args.out / size
        folder.mkdir()
        for key in report["windows"]:
            src, stem = (
                (args.layout, key) if key.isdigit() else (args.probe, "samples_" + key)
            )
            for prefix, kind in [("python", "python"), ("native", "rust")]:
                shutil.copyfile(
                    src / size / (prefix + stem + ".png"),
                    folder / (kind + "-" + key + ".png"),
                )


if __name__ == "__main__":
    main()
