"""Verify the saved Rust Anything calls and the reference code they point to."""

import argparse
import json
import sys
import tomllib
from collections import Counter
from pathlib import Path

from vinculos import ARGS, ERRORS, ROOT, parsed, read, sha

HERE = Path(__file__).resolve().parent


def check(system, records):
    result = read(records / "resultado.json")
    data = read(records / "casos.json")
    before = ROOT / "rust/entradas/results" / system
    cli = next(iter(read(before / "packages.json").values()))["run"]["cli"]
    assert cli == result["cli"]
    assert result["inputs"] == sha(ROOT / "rust/fixtures/cli.jsonl")
    assert result["fixture"] == sha(ROOT / "rust/fixtures/images/ramp.tiff")
    inputs = {
        t["name"]: t
        for t in map(
            json.loads,
            (ROOT / "rust/fixtures/cli.jsonl").read_text(encoding="utf-8").splitlines(),
        )
    }
    assert data.keys() == inputs.keys()
    assert result["replay"] == {"reference": 40, "native": 40, "fallback": 0, "wild": 0}
    assert Counter(item["exit"] for item in data.values()) == {0: 20, 2: 20}
    assert all(len(bytes.fromhex(c["digest"])) == 32 for c in data.values())
    assert {k for k, x in data.items() if "error" in x} == ERRORS.keys()
    for name in result["sources"]:
        assert result["sources"][name] == sha(ROOT / name)
    rows = tomllib.loads(
        (records / "obligations-bindings.toml").read_text(encoding="utf-8")
    )["bind"]
    registry = {row["obligation"]: row for row in rows}
    assert len(rows) == len(registry)
    for key, row in registry.items():
        assert row["reason"].strip() and row["cases"]
        family, label = key.split(":", 1)
        file, symbol = label.split("#", 1)
        for ref in row["cases"]:
            assert ref.startswith("cli:")
            case = ref[4:]
            info = data[case]
            assert info["exit"] == (2 if family == "error" else 0)
            if family == "export":
                assert any(
                    f == file and function == symbol and line > 0
                    for f, function, line in info["calls"]
                )
            elif family == "error":
                path, function, line, kind = info["error"]
                assert file == path and symbol.startswith(function + ":raise " + kind)
                assert path == "src/probraw/" + ERRORS[case][0]
                assert function == ERRORS[case][1]
                assert 0 < line <= len(parsed(path)[0].splitlines())
            else:
                cmd = symbol.split("/")[0]
                assert family in ("command", "flag") and file == "src/probraw/cli.py"
                assert case == ARGS[cmd][0] and inputs[case]["args"][0] == cmd
                if family == "flag":
                    arg = symbol.split("/")[1]
                    assert ARGS[cmd][1][arg] in inputs[case]["args"]
    assert {k for k in registry if k.startswith("command:")} == {
        "command:src/probraw/cli.py#" + k for k in ARGS
    }
    baseline = {
        "command:src/probraw/cli.py#" + k
        for k in ("raw-info", "compare-qa-reports", "mtf-roi-worker")
    }
    assert set(result["previous"]) == baseline
    expected = {
        "command": 4,
        "flag": 21,
        "error-path": 8,
        "export": 48 if system == "windows" else 47,
    }
    assert result["bound"] == expected
    assert Counter(k.split(":")[0] for k in registry.keys() - baseline) == {
        ("error" if k == "error-path" else k): n for k, n in expected.items()
    }
    assert result["registry"] == 1306 and result["before"] == 1302
    assert result["check_exit"] == 1 and result["after"] == 1302 - sum(
        expected.values()
    ) == sum(result["uncovered"].values())
    print(
        f"{system} · 40 casos exactos, {sum(expected.values())} vínculos nuevos y {result['after']} entradas sin cubrir en el ensayo aislado."
    )
    return set(registry)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    for line in (HERE / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
        digest, name = line.split("  ", 1)
        assert not Path(name).is_absolute() and ".." not in Path(name).parts
        assert sha(HERE / name) == digest, name
    windows = check("windows", HERE / "results/windows")
    linux = check("linux", HERE / "results/linux")
    assert (
        windows - linux
        == {"export:src/probraw/core/external.py#hidden_subprocess_kwargs"}
        and linux <= windows
    )
    print("Pendiente la cobertura restante y la comprobación en macOS.")
    return int(args.strict)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar Python sin -O")
    sys.exit(main())
