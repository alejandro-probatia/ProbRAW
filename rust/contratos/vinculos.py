"""Connect black-box CLI tests to the reference code they actually executed."""

import ast
import hashlib
import json
import tomllib
from collections import Counter, defaultdict
from functools import cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
# CLI arguments exercised on successful paths in the fixed 40-case corpus.
ARGS = {
    "develop": (
        "tiff-linear",
        {
            "<input>": "rust/fixtures/images/ramp.tiff",
            "--recipe": "r.yml",
            "--out": "out.tiff",
            "--audit-linear": "audit.tiff",
        },
    ),
    "compare-qa-reports": (
        "qa-unicode",
        {"<reports...>": "a.json", "--out": "comparacion.json"},
    ),
    "detect-chart": (
        "manual-it8",
        {
            "<input>": "rust/fixtures/images/ramp.tiff",
            "--manual-corners": "0,0",
            "--chart-type": "it8",
            "--out": "it8.json",
        },
    ),
    "sample-chart": (
        "sample-patch",
        {
            "<input>": "rust/fixtures/images/ramp.tiff",
            "--detection": "det.json",
            "--reference": "ref.json",
            "--out": "samples.json",
        },
    ),
    "build-develop-profile": (
        "neutral-options-first",
        {
            "<samples>": "samples.json",
            "--recipe": "r.json",
            "--out": "profile.json",
            "--calibrated-recipe": "cal.json",
        },
    ),
    "raw-info": ("raw-info-mock", {"<input>": "mock.nef"}),
    "mtf-roi-worker": (
        "roi-worker",
        {"<request>": "request.json", "<output>": "region.npz"},
    ),
}
# The recorded terminal failure must also match a real raise at this location.
ERRORS = {
    "missing-raw": ("raw/metadata.py", "raw_info", "RAW no encontrado"),
    "qa-short": (
        "qa_compare.py",
        "compare_qa_reports",
        "Se necesitan al menos dos reportes QA",
    ),
    "empty-profile": (
        "profile/development.py",
        "build_development_profile",
        "Se necesitan al menos 3 parches neutros",
    ),
    "neutrals-4": (
        "profile/development.py",
        "build_development_profile",
        "Los parches neutros validos estan saturados",
    ),
    "profile-missing": (
        "profile/builder.py",
        "validate_profile",
        "No existe perfil ICC",
    ),
    "sample-reject-illuminant": (
        "chart/sampling.py",
        "ReferenceCatalog.validate",
        "Referencia de carta invalida",
    ),
    "no-lab-reference": (
        "profile/builder.py",
        "_samples_to_arrays",
        "No hay parches con reference_lab",
    ),
    "batch-empty": (
        "profile/export.py",
        "batch_develop",
        "No se encontraron RAWs ni imagenes compatibles",
    ),
}


def read(p):
    return json.loads(p.read_bytes())


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def save(p, data):
    with p.open("x", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, ensure_ascii=False, indent=2, sort_keys=True)
        f.write("\n")


@cache
def parsed(file):
    assert file.startswith("src/probraw/") and ".." not in Path(file).parts
    src = (ROOT / file).read_text(encoding="utf-8-sig")
    return src, ast.parse(src)


def identifiers(table):
    return {entry["id"]: entry for entry in table["entries"]}


def connections(folder, ledger):
    recorded = folder / "project/rust/app-cases"
    hashes = read(recorded / "rust-anything.cases.json")["cases"]
    entries = identifiers(ledger)
    matches = defaultdict(set)
    sources, evidence, reasons = {}, {}, {}

    def connect(key, name, why):
        assert key in entries
        matches[key].add("cli:" + name)
        reasons[key] = why

    fixtures = {
        item["name"]: item
        for item in map(
            json.loads,
            (ROOT / "rust/fixtures/cli.jsonl").read_text(encoding="utf-8").splitlines(),
        )
    }
    assert fixtures.keys() == hashes.keys() and len(hashes) == 40
    for name in sorted(hashes):
        case = tomllib.loads((recorded / (name + ".toml")).read_text(encoding="utf-8"))
        assert not hashes[name]["wild"] and case["args"] == fixtures[name]["args"]
        result = read(folder / (name + "-replay.json"))
        assert (
            result["total"] == result["passed"] == 1
            and not result["skipped"]
            and not result["failures"]
        )
        record = read(folder / ("trace-" + name + ".json"))
        code = case["status"]["code"]
        info = {"digest": hashes[name]["digest"], "exit": code, "calls": []}
        evidence[name] = info
        if code == 0 and name not in ("help", "version"):
            for file, q, line in record["calls"]:
                key = "export:" + file + "#" + q
                if key not in entries:
                    continue
                # Class declarations and constants are evaluated at import.
                # Only map entries that refer to functions, by file AND definition line.
                node = next(
                    (
                        v
                        for v in parsed(file)[1].body
                        if isinstance(v, ast.FunctionDef)
                        and v.name == q
                        and min([v.lineno] + [w.lineno for w in v.decorator_list])
                        == line
                    ),
                    None,
                )
                if node is None:
                    continue
                info["calls"].append([file, q, line])
                sources[file] = sha(ROOT / file)
                connect(
                    key,
                    name,
                    f"Entrada observada en {file} L{line}, función {q}. La consola completa coincide en la repetición instrumentada y en Rust.",
                )
        if name in ERRORS:
            rel, q, prefix = ERRORS[name]
            file = "src/probraw/" + rel
            assert code == 2 and (recorded / (name + ".stderr")).read_text(
                encoding="utf-8"
            ).startswith("ERROR: " + prefix)
            src, tree = parsed(file)
            found = []
            for path, fn, line, kind in record["errors"]:
                if fn != q or path != file:
                    continue
                for node in ast.walk(tree):
                    if not (
                        isinstance(node, ast.Raise)
                        and node.lineno <= line <= node.end_lineno
                    ):
                        continue
                    statement = " ".join(ast.get_source_segment(src, node).split())
                    if prefix not in statement or kind not in statement:
                        continue
                    key_prefix = f"error:{file}#{q}:"
                    found.extend(
                        (key, line, kind)
                        for key in entries
                        if key.startswith(key_prefix)
                        and statement.startswith(key[len(key_prefix) :])
                    )
            assert len(found) == 1, (name, found)
            key, line, kind = found[0]
            connect(
                key,
                name,
                f"Se observó {kind} en {file} L{line}. La salida de error que empieza por «{prefix}» y el código 2 coinciden.",
            )
            info["error"] = [file, q, line, kind]
            sources[file] = sha(ROOT / file)
    assert Counter(row["exit"] for row in evidence.values()) == {0: 20, 2: 20}
    for cmd, (name, fields) in ARGS.items():
        args = fixtures[name]["args"]
        assert evidence[name]["exit"] == 0 and args[0] == cmd
        assert [x for x in args if x.startswith("--")] == [
            x for x in args if x in fields and x.startswith("--")
        ]
        why = f"El caso {name} ejecuta {cmd} con éxito. Se reproducen las salidas y los archivos generados."
        connect("command:src/probraw/cli.py#" + cmd, name, why)
        for k, arg in fields.items():
            if k.startswith("--"):
                assert args[args.index(k) + 1] == arg
            else:
                assert arg in args[1:]
            connect(
                "flag:src/probraw/cli.py#" + cmd + "/" + k,
                name,
                why + f" El argumento {k} recibe {arg}.",
            )
    rows = []
    for key in sorted(matches):
        rows.append(
            {"obligation": key, "reason": reasons[key], "cases": sorted(matches[key])}
        )
    return rows, evidence, sources


def write_bindings(path, rows):
    with path.open("x", encoding="utf-8", newline="\n") as f:
        for row in rows:
            print("[[bind]]", file=f)
            for key, value in row.items():
                print(key, "=", json.dumps(value, ensure_ascii=False), file=f)
            print(file=f)
