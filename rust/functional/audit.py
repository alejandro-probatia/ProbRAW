"""Check inventory/consistency and optionally fail on open acceptance criteria."""
import argparse
import ast
from collections import Counter
import json
from pathlib import Path
import sys

from battery import ROOT, RUST, TESTS, sha
from matrix import ROWS


HERE = Path(__file__).resolve().parent
TARGETS = ("Windows", "Linux")
BASE = """check-tools check-color-environment check-display-profile check-amaze check-c2pa
tune-performance qa roi metadata chart-manual chart-auto sample cgats calibrate auto-batch
auto-nef linear tone existing malformed bad-algorithm cache nef-ahd nef-camera generic jpeg
parallel batch-nef""".split()
REPEAT = """chart-manual sample chart-auto auto-nef malformed nef-ahd nef-camera nef-invalid
generic jpeg parallel batch-nef""".split()


def require(value, message):
    if not value:
        raise ValueError(message)


def equal(got, expected, label):
    a, b = Counter(got), Counter(expected)
    require(a == b, f"{label} · sin clasificar {dict(a-b)} · faltan {dict(b-a)}")


def inventory(*columns):
    for row in ROWS:
        for column in columns:
            for token in filter(None, getattr(row, column).split("|")):
                name, _, n = token.partition("*")
                yield from [name] * int(n or 1)


def check_commands():
    parser = ast.parse((ROOT/"src/probraw/cli.py").read_text(encoding="utf8"))
    calls = [n for n in ast.walk(parser) if isinstance(n, ast.Call)
             and isinstance(n.func, ast.Attribute) and n.func.attr == "add_parser"]
    registered = [ast.literal_eval(call.args[0]) for call in calls]
    commands = json.loads((RUST/"app/rust-anything.json").read_bytes())["commands"]
    equal(registered, commands, "Python y manifiesto")
    equal(registered, {c for row in ROWS for c in row.commands.split()}, "Comandos y matriz")
    return set(commands)


def check_pair(label, row):
    py, rs = row["python"], row["rust"]
    delta = sorted(k for k in set(py)|set(rs) if py.get(k) != rs.get(k))
    status = ("blocked" if rs["exit"] == 125 else "different" if delta else
              "matched_error" if py["exit"] else "matched")
    require(row["status"] == status and row["differences"] == delta, label)
    if "hybrid" in row:
        require(row["hybrid_identical"] == (row["hybrid"] == py), label)
    return status


def examine(folder, os_name, commands):
    def load(key):
        return json.loads((folder / (key+".json")).read_bytes())
    battery = load("battery")
    reference = load("reference")
    direct = load("desktop-probe")
    seeded = load("desktop-seeded")
    controls = load("controls")
    paths, hybrid, suite = load("paths"), load("hybrid"), load("python")
    repeated = load("batch-repeat")
    require(reference["platform"] == os_name, "Plataforma de referencia")
    for record in (battery, direct, seeded, controls, paths, hybrid, repeated):
        require(record["platform"] == os_name, "Plataforma")
        for key in ("python", "cli_sha256", "desktop_sha256"):
            require(record[key] == battery[key], f"{os_name} · {key}")
    equal(battery["tests"].keys(), TESTS.keys(), "Baterías")
    equal(paths["tests"].keys(), BASE, "Escenarios directos")
    equal(hybrid["tests"].keys(), REPEAT, "Segunda ejecución")
    equal(repeated["tests"].keys(), ["chart-manual", "sample", "generic", "jpeg",
                                   "parallel", "batch-nef"], "Repetición de lotes")
    equal(reference["menus"], inventory("shared", "original"), "Menús Python")
    require(direct["probe_sha256"] == seeded["probe_sha256"], "Copias instrumentadas distintas")
    for item in (direct, seeded):
        require(item["source_sha256"] == sha(RUST/"desktop/src/widgets.cpp") and
                item["actions_sha256"] == sha(HERE/"actions.inc"),
                "Cambió la interfaz o la sonda. Repetir la captura de acciones.")
        require(item["instrumented"] and item["probe_sha256"] != item["desktop_sha256"],
                "Identidad de la copia de ensayo")
        obs = item["observed"]
        equal(obs["menus"], inventory("shared", "native"), "Menús nativos")
        equal([b["name"] for b in obs["buttons"]], inventory("buttons"), "Botones nativos")
        require(not obs["window_shown"], "Se mostró la interfaz")
    require(sum(suite["counts"].values()) == suite["total"], "Recuento de pytest")
    pending = []

    def expect(ok, label):
        if not ok:
            pending.append(label)

    for name, result in battery["tests"].items():
        require(TESTS[name][0] == result["script"] and
                result["script_sha256"] == sha(RUST/result["script"]), f"Repetir batería {name}")
        expect(result["exit"] == 0, "Batería " + name)
    expect(not any(suite["counts"].get(s) for s in ("failure", "error")), "Fallo en la referencia Python")
    for group, samples in (("base", paths), ("repetición", hybrid), ("lote", repeated)):
        for name, case in samples["tests"].items():
            require(case["args"][0] in commands, name)
            status = check_pair(name, case)
            expect(status.startswith("matched"), f"{group} · {name} · {status}")
            for variant in ("python", "rust", "hybrid"):
                if variant in case:
                    expect(not case[variant]["changed_inputs"], f"{name} · cambios en entradas")
            if "hybrid" in case:
                expect(case["hybrid_identical"], f"Retorno distinto · {name}")
                if status == "blocked":
                    expect(case["fallback"] == [case["args"][0]], f"Delegación · {name}")
            elif group != "base":
                require(status != "blocked", f"Falta repetición con Python de {name}")
    for item in (direct, seeded):
        obs = item["observed"]
        expect(obs["originals_unchanged"], "Original modificado")
        expect(obs["next_nef_exposure"] == reference["selection"][1]["ev"] and
               obs["next_nef_space"] == "ProPhoto RGB", "Restablecimiento por foto")
        expect(obs["queue_count"] == 1 and obs["can_process_queue"], "Ejecución de la cola")
        expect(obs["color_enabled"] and obs["detail_enabled"] and obs["can_save_profile"],
               "Controles de ajuste")
    expect(seeded["observed"]["first_nef_exposure"] == reference["selection"][0]["ev"],
           "Recuperación de mochila")
    obs = direct["observed"]
    expect(obs["first_nef_sidecar"], "Guardado de mochila")
    expect(obs["undo"] == 0 and obs["redo"] == -1.25, "Historial")
    for a, b in (("default.tiff", "srgb.tiff"), ("nef-prophoto.tiff", "nef-srgb.tiff")):
        one, two = [obs["export"][key] for key in (a,b)]
        expect(all(v["bits"] == 16 and v["channels"] == 3 and v["icc_present"] for v in (one,two))
               and one["sha256"] != two["sha256"], "Color e ICC en " + a)
    expect(obs["nef_space_changes_display"] and obs["nef_space_changes_histogram_input"],
           "Vista colorimétrica del NEF")
    print(os_name, dict(Counter(c["status"] for c in paths["tests"].values())),
          "· menú", len(obs["menus"]), "· botones", len(obs["buttons"]))
    return list(dict.fromkeys(pending))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--results", type=Path, default=HERE/"results")
    ap.add_argument("--strict", action="store_true", help="Exit 1 on unresolved acceptance criteria")
    args = ap.parse_args()
    commands = check_commands()
    print(f"{len(ROWS)} grupos · {len(commands)} comandos")
    pending = {row.name for row in ROWS if row.status != "Probado"}
    for target in TARGETS:
        findings = examine(args.results/target, target, commands)
        if args.strict:
            for item in findings:
                print(f"  {target} · {item}")
        pending.update(findings)
    print("Inventario coherente ·", "equivalencia pendiente" if pending else "sin alertas en la muestra")
    if args.strict and pending:
        print("Grupos que requieren revisión:", ", ".join(r.name for r in ROWS if r.status != "Probado"))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
