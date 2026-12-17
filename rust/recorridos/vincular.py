"""Bind only exact native replays with independently confirmed reference paths."""

import argparse
import ast
import json
import shutil
import sys
import tomllib
from collections import defaultdict
from pathlib import Path

from casos import cases
from comparar import files, sha
from contratos.vinculos import identifiers, parsed, save, write_bindings
from ejecutar import VOLATILE, invoke, read
from material import ROOT, autonomous, environment


def matching_error(trace, stderr, entries):
    """Match an executed raise to the emitted diagnostic by file, symbol, line, type and literal."""
    matches = set()
    for path, fn, line, kind in trace["errors"]:
        prefix = f"error:{path}#{fn}:"
        subset = [k for k in entries if k.startswith(prefix)]
        if not subset:
            continue
        src, tree = parsed(path)
        for node in ast.walk(tree):
            if (
                not isinstance(node, ast.Raise)
                or not node.lineno <= line <= node.end_lineno
            ):
                continue
            expr = node.exc
            if not (
                isinstance(expr, ast.Call)
                and isinstance(expr.func, ast.Name)
                and expr.func.id == kind
                and expr.args
            ):
                continue
            start = expr.args[0]
            if isinstance(start, ast.JoinedStr) and start.values:
                start = start.values[0]
            if not (
                isinstance(start, ast.Constant)
                and isinstance(start.value, str)
                and len(start.value) >= 10
                and stderr.startswith("ERROR: " + start.value)
            ):
                continue
            code = " ".join(ast.get_source_segment(src, node).split())
            for key in subset:
                if code.startswith(key[len(prefix) :]):
                    matches.add((key, path, fn, line, kind))
    return list(matches)


def links(base, direct, table):
    entries = identifiers(table)
    folder = base / "project/rust/app-cases"
    hashes = read(folder / "rust-anything.cases.json")["cases"]
    specs = {
        x["name"]: x for x in cases(base / "project/data") if x["name"] not in VOLATILE
    }
    assert set(specs) == set(hashes) and len(specs) == 84
    expected = read(direct / "direct.json")
    replay = read(base / "replay.json")
    assert replay["total"] == replay["passed"] == len(hashes)
    assert (
        not replay["failures"]
        and not replay["skipped"]
        and replay["fallback"]["cases"] == 0
    )
    assert not read(base / "record.json").get("noise")
    evidence, sources, reasons = {}, {}, {}
    matches = defaultdict(set)

    def bind(key, name, why):
        assert key in entries
        matches[key].add("cli:" + name)
        reasons[key] = why

    for name in sorted(specs):
        spec = specs[name]
        recorded = tomllib.loads(
            (folder / (name + ".toml")).read_text(encoding="utf-8")
        )
        assert (
            recorded["args"] == spec["args"] and recorded["env"]["add"] == spec["env"]
        )
        assert not hashes[name]["wild"]
        result = read(base / (name + "-replay.json"))
        assert (
            result["total"] == result["passed"] == 1
            and not result["skipped"]
            and not result["failures"]
        )
        trace = read(base / ("trace-" + name + ".json"))
        status = recorded["status"]["code"]
        refs = expected[name]
        assert (
            status in (0, 2)
            and refs["python"] == refs["rust"]
            and not refs["rust"]["changed"]
        )
        assert status == refs["rust"]["status"]
        assert files(folder / (name + ".out")) == refs["rust"]["outputs"], name
        assert sha(folder / (name + ".stderr")) == refs["rust"]["stderr"]
        info = {"exit": status, "digest": hashes[name]["digest"], "calls": []}
        evidence[name] = info
        stream = folder / (name + ".stdout")
        if sha(stream) != refs["rust"]["stdout"]:
            # The direct run can be inside the user's Git working tree.
            # The two implementations must agree bytewise in each environment.
            obj = read(stream)
            raw = (direct / name / "python.stdout").read_bytes()
            commit = json.loads(raw)["run_context"]["git_commit"]
            assert (
                spec["args"][0] == "develop"
                and obj["run_context"]["git_commit"] == "unknown"
            )
            needle = b'"git_commit": "unknown"'
            assert (
                stream.read_bytes().count(needle) == 1
                and stream.read_bytes().replace(
                    needle, b'"git_commit": "' + commit.encode("ascii") + b'"'
                )
                == raw
            )
            info["git_contexts"] = [commit, "unknown"]
        if status == 2:
            stderr = (folder / (name + ".stderr")).read_text(encoding="utf-8")
            caught = matching_error(trace, stderr, entries)
            if len(caught) == 1:
                key, path, fn, line, kind = caught[0]
                info["error"] = [path, fn, line, kind]
                sources[path] = sha(ROOT / path)
                bind(
                    key,
                    name,
                    f"{kind} observado en {path} L{line}. Se comprobó el mensaje emitido y el código 2.",
                )
            continue

        for path, fn, line in trace["calls"]:
            key = f"export:{path}#{fn}"
            if key not in entries:
                continue
            if not any(
                isinstance(v, ast.FunctionDef)
                and v.name == fn
                and min([v.lineno] + [w.lineno for w in v.decorator_list]) == line
                for v in parsed(path)[1].body
            ):
                continue
            sources[path] = sha(ROOT / path)
            info["calls"].append([path, fn, line])
            bind(
                key,
                name,
                f"Entrada observada en {path} L{line} en una ejecución correcta con reproducción exacta.",
            )
        cmd, *args = spec["args"]
        prefix = "src/probraw/cli.py#" + cmd
        bind(
            "command:" + prefix,
            name,
            f"El caso {name} ejecutó {cmd} con salida y archivos idénticos.",
        )
        flags = [f for f in args if f.startswith("--")]
        if args and not args[0].startswith("--"):
            flags.append(
                {"verify-proof": "<proof>", "validate-profile": "<samples>"}.get(
                    cmd, "<input>"
                )
            )
        for flag in flags:
            bind(
                "flag:" + prefix + "/" + flag,
                name,
                f"Se ejercitó {flag} en {cmd} y se cotejaron las salidas.",
            )
        if name in (
            "ext-chart-correct-manual",
            "ext-chart-lattice",
            "ext-chart-rotation",
        ):
            assert spec["env"]["ICC_ENABLE_ROTATION"] == "1"
            det = read(folder / (name + ".out/det.json"))
            assert "rotacion corregida automaticamente: 90 grados" in det["warnings"]
            assert any(
                q == "_estimate_rotation_colorchecker" for _, q, _ in trace["calls"]
            )
            bind(
                "env:ICC_ENABLE_ROTATION",
                name,
                "Con valor 1 se ejecutó el estimador y la detección registró el giro. Se cotejaron el JSON y el PNG.",
            )
    return (
        [
            {"obligation": k, "reason": reasons[k], "cases": sorted(matches[k])}
            for k in sorted(matches)
        ],
        evidence,
        sources,
    )


def run(cli, material, base, direct, tool):
    project = base / "project"
    env = autonomous(environment(material, cli))

    def inventory(label, root="."):
        raw = invoke(tool, base, label, ["obligations", str(root), "--evidence"], env)
        status = invoke(
            tool, base, label + "-status", ["obligations", str(root), "--check"], env, 1
        )
        assert not status["attested"] and not status["waived"]
        entries = identifiers(raw)
        missing = {k for k, v in entries.items() if v["state"] == "uncovered"}
        assert missing == {v["id"] for v in status["blocking"]["uncovered"]}
        return raw, missing

    for sub in ("src", "scripts", "packaging", "tests", "locales"):
        for f in (ROOT / sub).rglob("*"):
            if f.is_file() and f.suffix.lower() in (".py", ".ts", ".pyi"):
                dest = project / f.relative_to(ROOT)
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(f, dest)
    for name in ("pyproject.toml", ".gitignore"):
        if (ROOT / name).is_file():
            shutil.copyfile(ROOT / name, project / name)
    source, active = inventory("source", ROOT)
    before, absent = inventory("before")
    assert identifiers(source).keys() == identifiers(before).keys()
    rows, evidence, sources = links(base, direct, before)
    path = project / "rust/obligations-bindings.toml"
    write_bindings(path, rows)
    after, remaining = inventory("after")
    table = identifiers(after)
    assert table.keys() == identifiers(before).keys()
    keys = {row["obligation"] for row in rows}
    assert remaining < absent and absent - remaining == keys & absent
    for v in rows:
        rec = table[v["obligation"]]
        assert rec["state"] in ("declared", "matched") and rec["case_count"] > 0
        if rec["state"] == "declared":
            # Rust Anything 6 shows at most five names, with the full count.
            assert rec["rule"] == "binding" and rec["case_count"] == len(v["cases"])
            assert len(rec["cases"]) == min(5, rec["case_count"])
            assert set(rec["cases"]) <= set(v["cases"])
    # The local 73 cases remain untouched. Count newly demonstrated entries
    # only when they were uncovered locally AND bound by the exact new suite.
    output = base / "resumen"
    output.mkdir()
    shutil.copyfile(path, output / path.name)
    save(output / "casos.json", evidence)
    stats = {
        "total": len(table),
        "sources": sources,
        "bindings": len(keys),
        "before": len(absent),
        "after": len(remaining),
        "local_uncovered": len(active),
        "new_vs_local": sorted(keys & active),
        "fallback": 0,
        "traces": len(evidence),
        "passed": read(base / "replay.json")["passed"],
        "check_exit": 1,
    }
    save(output / "resultado.json", stats)
    print(
        len(keys),
        "vínculos verificados,",
        len(active & keys),
        "adicionales al inventario local. Quedan",
        len(remaining),
        "sin cubrir en la prueba aislada.",
    )
    return 1


if __name__ == "__main__":
    if not __debug__:
        sys.exit("Esta comprobación requiere aserciones")
    parser = argparse.ArgumentParser()
    for key in ("cli", "material", "base", "direct"):
        parser.add_argument(key, type=Path)
    parser.add_argument("--tool", default=shutil.which("rust-anything"))
    args = parser.parse_args()
    if not args.tool:
        parser.error("Falta Rust Anything")
    sys.exit(
        run(
            *(
                getattr(args, key).resolve(strict=True)
                for key in ("cli", "material", "base", "direct")
            ),
            args.tool,
        )
    )
