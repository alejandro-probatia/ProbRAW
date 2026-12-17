"""Exercise every threshold, mode, rounding tie and environment override."""
from __future__ import annotations

from itertools import product
import json
from pathlib import Path


def main():
    cases = []
    for cpus, gib, mode in product(
        [1, 2, 3, 4, 5, 7, 8, 10, 12, 16, 32, 96],
        [None, 4, 6, 8, 10, 15.5, 16, 31.5, 32, 63, 64, 128],
        ["conservative", "balanced", "aggressive"],
    ):
        mem = -1 if gib is None else int(gib * 1024**3)
        cases.append({"fn": "recommend", "args": [cpus, cpus, mem, mode, "", "", "", "", ""]})
    for mode in ["safe", " low ", "High", "FAST", "other", ""]:
        for native in ["-5", "0", "1", "4", "99", " 2_0 ", "oops"]:
            cases.append({"fn": "recommend", "args": [
                24, 10, 34 * 1024**3, mode, "high", native, "3", "7", "2",
            ]})
    for arch, machine, processor, model in [
        ("64bit", "AMD64", "Intel Family Test", ""),
        ("64bit", "x86_64", "x86_64", "AMD Ryzen CPU"),
        ("64bit", "arm64", "año\\cámara", 'Prueba 🔬 "ñ"'),
        ("32bit", "x86", "", ""),
    ]:
        for n in [-1, 0, 6 << 30, 13 << 29, 15 << 29]:
            cases.append({"fn": "signature", "args": [32, 12, n, arch, machine, processor, model]})
    target = Path(__file__).resolve().parents[1] / "performance-rs/.rust-anything/inputs.jsonl"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("".join(json.dumps(i) + "\n" for i in cases), encoding="utf-8")


if __name__ == "__main__":
    main()
