"""Bind only the exact, independently replayed ProbRAW CLI recordings."""

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tomllib
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
ROOT = RUST.parent
TABLE = "obligations-bindings.toml"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def require(condition, error):
    if not condition:
        raise ValueError(error)


def records(app, expected):
    """Check all inputs and outputs on disk, including the shared TIFF."""
    index = read(app / "rust-anything.cases.json")["cases"]
    files = [app / "files/rust/fixtures/images/ramp.tiff"]
    for case, values in expected.items():
        require(
            index.get(case) == {"digest": values["digest"], "wild": []},
            f"Grabación distinta en {case}",
        )
        for suffix in (".toml", ".stdout", ".stderr"):
            files.append(app / (case + suffix))
        for suffix in (".in", ".out"):
            folder = app / (case + suffix)
            if folder.exists():
                require(
                    folder.is_dir() and not folder.is_symlink(),
                    f"Directorio inválido en {case}",
                )
                files.extend(path for path in folder.rglob("*") if path.is_file())
    rows = {}
    for path in files:
        require(
            path.is_file()
            and not path.is_symlink()
            and path.resolve().is_relative_to(app.resolve()),
            "Entrada no válida",
        )
        rows[path.relative_to(app).as_posix()] = sha(path)
    require(len(rows) == 191, "Ha cambiado el conjunto de archivos de los 40 casos")
    return hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest()


def compare_run(base, system, cli):
    """Reject evidence from an older executable or a partially matching trace."""
    previous = RUST / "contratos/results" / system
    summary = base / "resumen"
    info = read(summary / "resultado.json")
    cli_hash = sha(cli)
    release = read(RUST / "detalle/results" / system / "packages.json")
    require(
        {v["run"]["cli"] for v in release.values()} == {cli_hash},
        "Consola distinta de la distribución",
    )
    ref = read(previous / "resultado.json")
    require(
        info == {**ref, "cli": cli_hash}, "Cambió la ejecución, revisar las diferencias"
    )
    require(
        info["replay"] == {"reference": 40, "native": 40, "fallback": 0, "wild": 0},
        "Repetición incompleta",
    )
    for filename in ["casos.json", TABLE]:
        require(
            sha(summary / filename) == sha(previous / filename),
            "Cambió la evidencia de " + filename,
        )
    require(
        info["inputs"] == sha(RUST / "fixtures/cli.jsonl")
        and info["fixture"] == sha(RUST / "fixtures/images/ramp.tiff"),
        "Cambió el corpus",
    )
    require(
        all(sha(ROOT / name) == digest for name, digest in info["sources"].items()),
        "Cambió la referencia",
    )
    replay = read(base / "replay.json")
    require(
        len(replay["build"]) == 1 and Path(replay["build"][0]).samefile(cli),
        "Otro ejecutable en la repetición",
    )
    require(
        replay["passed"] == replay["total"] == 40
        and not replay["failures"]
        and not replay["skipped"]
        and replay["fallback"] == {"cases": 0, "total": 40, "rate": 0.0, "names": []},
        "Repetición no válida",
    )
    cases = read(previous / "casos.json")
    require(
        len(cases) == 40
        and Counter(e["exit"] for e in cases.values()) == {0: 20, 2: 20},
        "Corpus incompleto",
    )
    signature = records(base / "project/rust/app-cases", cases)
    require(
        signature == records(RUST / "app-cases", cases),
        "Los archivos locales difieren de la grabación",
    )
    bindings = tomllib.loads((previous / TABLE).read_text(encoding="utf-8"))["bind"]
    return {row["obligation"]: row["cases"] for row in bindings}, {
        "cli": cli_hash,
        "replay": info["replay"],
        "files": 191,
        "sha256": signature,
        "bindings": sha(previous / TABLE),
        "traces": sha(previous / "casos.json"),
        "local_cases": len(read(RUST / "app-cases/rust-anything.cases.json")["cases"]),
    }


def inventory(tool):
    def run(flag, expected):
        p = subprocess.run(
            [tool, "obligations", ".", flag, "--json"],
            cwd=ROOT,
            check=False,
            capture_output=True,
            timeout=120,
        )
        require(
            p.returncode == expected,
            "Fallo al comprobar el inventario de Rust Anything",
        )
        return json.loads(p.stdout)

    table = run("--evidence", 0)
    status = run("--check", 1)
    require(
        not status["waived"] and not status["attested"],
        "Hay exenciones o declaraciones que revisar",
    )
    items = {v["id"]: v for v in table["entries"]}
    missing = {k for k, v in items.items() if v["state"] == "uncovered"}
    require(
        missing == {e["id"] for e in status["blocking"]["uncovered"]},
        "Inventario incoherente",
    )
    return items, missing


def counts(items):
    return dict(Counter(v["state"] for v in items.values()))


def link(base, cli, tool, out):
    system = {"win32": "windows", "linux": "linux"}[sys.platform]
    rows, result = compare_run(base, system, cli)
    require(not out.exists(), "El archivo de destino ya existe")
    target = RUST / TABLE
    require(
        not target.exists() and not target.is_symlink(),
        "Ya existe una tabla local de vínculos",
    )
    app = RUST / "app-cases"
    index = sha(app / "rust-anything.cases.json")
    before, absent = inventory(tool)
    require(rows.keys() <= before.keys(), "Obligaciones de otra versión del programa")
    source = RUST / "contratos/results" / system / TABLE
    data = source.read_bytes()
    # Exclusive creation leaves all existing recordings and bindings intact.
    with target.open("xb") as f:
        f.write(data)
    try:
        after, remaining = inventory(tool)
        require(
            before.keys() == after.keys() and remaining == absent - rows.keys(),
            "Efecto inesperado en el inventario",
        )
        for key in absent - remaining:
            item = after[key]
            require(
                item["state"] == "declared"
                and item["rule"] == "binding"
                and item["case_count"] == len(rows[key])
                and set(item["cases"]) <= set(rows[key]),
                "Vínculo inesperado",
            )
        require(
            index == sha(app / "rust-anything.cases.json")
            and sha(target) == result["bindings"],
            "Cambio durante la comprobación",
        )
        result.update(
            system=system,
            before=counts(before),
            after=counts(after),
            added=sorted(absent - remaining),
            already=sorted(rows.keys() - absent),
            check=1,
            waived=0,
            attested=0,
        )
        with out.open("x", encoding="utf-8", newline="\n") as f:
            json.dump(result, f, ensure_ascii=False, indent=2, sort_keys=True)
            f.write("\n")
    except BaseException:
        if target.is_file() and not target.is_symlink() and target.read_bytes() == data:
            target.unlink()
        raise
    print(
        f"{len(rows)} vínculos comprobados. De {len(absent)} a {len(remaining)} entradas sin cubrir."
    )
    return int(bool(remaining))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar Python sin -O")
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("base", type=Path)
    args.add_argument("cli", type=Path)
    args.add_argument("out", type=Path)
    args.add_argument("--tool", type=Path, default=shutil.which("rust-anything"))
    args.add_argument(
        "--apply",
        action="store_true",
        help="Crear la tabla local tras verificar las grabaciones",
    )
    opts = args.parse_args()
    if not opts.tool or not opts.apply:
        args.error("Indicar la ruta de Rust Anything y --apply para generar la tabla")
    sys.exit(link(opts.base, opts.cli, opts.tool.resolve(strict=True), opts.out))
