"""Check both saved distributions, optionally re-read this machine's private recordings."""

import argparse
import shutil
import sys
import tomllib
from collections import Counter
from pathlib import Path

from vincular import HERE, RUST, TABLE, inventory, read, records, sha


def check(system, local=None):
    win = system == "windows"
    result = read(HERE / (system + ".json"))
    package = RUST / "detalle/results" / system
    cli = {a["run"]["cli"] for a in read(package / "packages.json").values()}
    original = RUST / "contratos/results" / system
    trace = read(original / "casos.json")
    assert result["system"] == system and cli == {result["cli"]}
    assert result["traces"] == sha(original / "casos.json")
    assert result["bindings"] == sha(original / TABLE)
    assert result["files"] == 191 and len(bytes.fromhex(result["sha256"])) == 32
    assert len(trace) == 40 and result["local_cases"] == 73
    assert Counter(row["exit"] for row in trace.values()) == {0: 20, 2: 20}
    assert result["replay"] == {"reference": 40, "native": 40, "fallback": 0, "wild": 0}
    assert result["check"] == 1 and result["waived"] == result["attested"] == 0
    before = read(package / "obligaciones.json")["total"]
    assert before == (1288 if win else 1289)
    assert result["before"] == {"matched": 1306 - before, "uncovered": before}
    bindings = tomllib.loads((original / TABLE).read_text(encoding="utf-8"))["bind"]
    targets = {v["obligation"]: v["cases"] for v in bindings}
    assert len(targets) == len(bindings) == (84 if win else 83)
    assert all(
        c.startswith("cli:") and c[4:] in trace
        for cases in targets.values()
        for c in cases
    )
    assert set(result["already"]) | set(result["added"]) == targets.keys()
    assert len(result["already"]) == 9
    assert set(result["already"]).isdisjoint(result["added"])
    assert Counter(x.split(":", 1)[0] for x in result["added"]) == {
        "export": 44 if win else 43,
        "command": 4,
        "flag": 21,
        "error": 6,
    }
    n = len(result["added"])
    after = before - n
    assert result["after"] == {
        "matched": 1306 - before,
        "uncovered": after,
        "declared": n,
    }
    if local is not None:
        assert sha(RUST / TABLE) == result["bindings"]
        assert records(RUST / "app-cases", trace) == result["sha256"]
        entries, missing = inventory(local)
        assert Counter(v["state"] for v in entries.values()) == result["after"]
        assert len(missing) == after
        assert {k for k, v in entries.items() if v["state"] == "declared"} == set(
            result["added"]
        )
        for k in result["added"]:
            assert entries[k]["rule"] == "binding" and entries[k]["case_count"] == len(
                targets[k]
            )
            assert set(entries[k]["cases"]) <= set(targets[k])
        assert all(entries[k]["state"] == "matched" for k in result["already"])
        print(
            f"{system} · Se han comprobado las grabaciones locales y el inventario actual."
        )
    print(
        f"{system} · 40 casos exactos, {n} vínculos adicionales y {after} entradas pendientes."
    )
    return set(result["added"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--strict", action="store_true")
    parser.add_argument("--local", action="store_true")
    parser.add_argument("--tool", type=Path, default=shutil.which("rust-anything"))
    args = parser.parse_args()
    for line in (HERE / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
        digest, name = line.split("  ", 1)
        assert not Path(name).is_absolute() and ".." not in Path(name).parts
        assert sha(HERE / name) == digest, name
    local = None
    if args.local:
        local = {"win32": "windows", "linux": "linux"}[sys.platform]
        if not args.tool:
            parser.error("Se necesita Rust Anything para el inventario local")
    groups = {
        s: check(s, args.tool.resolve() if s == local else None)
        for s in ["windows", "linux"]
    }
    assert groups["windows"] == groups["linux"] | {
        "export:src/probraw/core/external.py#hidden_subprocess_kwargs"
    }
    print("Pendientes la cobertura completa y la ejecución nativa en macOS.")
    return int(args.strict)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar Python sin -O")
    sys.exit(main())
