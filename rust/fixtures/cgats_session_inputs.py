"""The same chart inputs as the first recording, plus boundary clocks."""
import json

from cgats_inputs import ROOT, scenarios


def main():
    cases = []
    for i, (_, data) in enumerate(scenarios()):
        for stamp in (1797239090000000 + 20021 * (i % 2), 0, -1, 999999):
            cases.append({"fn": "cgats_bytes", "args": [data, stamp]})
    target = ROOT / "rust/cgats-rs/.rust-anything/inputs.jsonl"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("".join(json.dumps(i) + "\n" for i in cases), encoding="utf-8")


if __name__ == "__main__":
    main()
