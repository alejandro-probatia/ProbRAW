"""Recheck local integrity and the scope of the acceptance decision."""

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(1, str(HERE.parent / "functional"))
from audit import (
    BASE,
    ROOT,
    ROWS,
    RUST,
    TESTS,
    check_commands,
    check_pair,
    equal,
    require,
    sha,
)


def load(target, key):
    return json.loads((HERE / "results" / target / (key + ".json")).read_bytes())


def receipt(folder):
    records = (folder / "SHA256SUMS").read_text("utf8").splitlines()
    for line in records:
        digest, name = line.split("  ", 1)
        path = (folder / name).resolve()
        require(path.is_relative_to(folder.resolve()) and path.is_file(), name)
        require(sha(path) == digest, name)


def check(target):
    inventory_result = load(target, "obligations")
    require(
        inventory_result["families"] == 6
        and not inventory_result["waived"]
        and not inventory_result["attested"],
        "Obligaciones sin exenciones",
    )
    require(
        sum(inventory_result["uncovered"].values())
        == (1288 if target == "Windows" else 1289),
        "Inventario de obligaciones",
    )
    build = load(target, "build")
    require(build["platform"] == target, target)
    for label in ("battery", "paths", "controls", "auto"):
        report = load(target, label)
        for key in ("python", "platform", "cli_sha256", "desktop_sha256"):
            if label == "auto" and key == "desktop_sha256":
                continue
            require(build[key] == report[key], f"{target} {label} {key}")
    report = load(target, "package")
    for key in ("platform", "manifest_sha256", "package_files"):
        require(report[key] == build[key], key)
    require(
        report["input_sha256"]
        == "6fcf5d4079368f7a2ac1c4c9b7638b524bcfe83c8209a2a91d3afed5d12e8cc7"
        and not report["native_cli_override"],
        "Ensayo con NEF",
    )
    equal(
        report["matched"],
        ["original.rgb", "ajustada.rgb", "ajustes.json", "resultado.tiff"],
        "Ficheros NEF",
    )
    edge = build["batch_c2pa"]
    require(
        "--no-c2pa" not in edge["args"]
        and edge["exit"] == 125
        and edge["originals_unchanged"]
        and not edge["new_files"],
        "Reevaluar el lote C2PA",
    )
    manifest = HERE / "results" / target / "binarios.sha256"
    require(sha(manifest) == build["manifest_sha256"], "Paquete")
    files = {
        row.split("  ", 1)[1]: row.split("  ", 1)[0]
        for row in manifest.read_text("utf8").splitlines()
    }
    require(len(files) == build["package_files"], "Ficheros del paquete")
    for name, key in (("local", "cli_sha256"), ("desktop", "desktop_sha256")):
        require(
            files["probraw-" + name + (".exe" if target == "Windows" else "")]
            == build[key],
            "Binario",
        )
    rust = build["rust_tests"]
    require(
        all(not s["failed"] for tests in rust.values() for s in tests), "Pruebas Rust"
    )
    require(
        sum(s["passed"] for s in rust["nef"]) == 1,
        "El NEF se debe ejecutar por separado",
    )
    require(sum(s["passed"] for s in rust["app"]) == 27, "Pruebas de consola")
    require(build["clippy"] == {"app": "ok"}, "Clippy")
    batteries = load(target, "battery")["tests"]
    equal(batteries.keys(), TESTS.keys(), "Baterías")
    for name, data in batteries.items():
        require(
            data["exit"] == 0 and sha(RUST / data["script"]) == data["script_sha256"],
            name,
        )
    cases = load(target, "paths")["tests"]
    equal(cases.keys(), BASE, "Casos directos")
    totals = Counter(check_pair(name, row) for name, row in cases.items())
    for name in ("nef-ahd", "nef-camera", "malformed", "chart-manual", "calibrate"):
        require(cases[name]["status"] in ("matched", "matched_error"), name)
    for key in ("batch-nef", "parallel", "generic", "jpeg"):
        row = cases[key]
        ref = row["python"]
        require(row["rust"]["exit"] == ref["exit"] == 0, key)
        tiffs = {p for p in ref["outputs"] if p.endswith(".tiff")}
        require(len(tiffs) == (4 if key == "parallel" else 2), key)
        for path in tiffs:
            require(row["rust"]["outputs"][path] == ref["outputs"][path], path)
    methods = ["linear", "vng", "ppg", "ahd", "dcb"]
    if target == "Windows":
        methods += ["modified_ahd", "afd", "vcd", "vcd_modified_ahd", "lmmse", "amaze"]
    methods += ["dht", "aahd"]
    controls = load(target, "controls")
    require(
        controls["source_unchanged"]
        and controls["delegations"] == 0
        and controls["jpeg_cases"] == 2,
        "Controles independientes",
    )
    equal(
        controls["tests"].keys(),
        [*methods, "metadata", "cgats", "implicit_proof"],
        "Controles",
    )
    for name, items in controls["tests"].items():
        require({"stdout", "stderr"}.issubset(items), name)
        if name in methods:
            require("tiff" in items, name)
        elif name == "implicit_proof":
            require(
                any(x.endswith(".proof.json") for x in items)
                and any(x.endswith(".tiff") for x in items),
                name,
            )
        else:
            require("file" in items, name)
        for key, pair in items.items():
            require(
                pair["identical"] and pair["python"] == pair["rust"], f"{name} · {key}"
            )

    require(not totals["blocked"] and len(cases) == 28, "Consola nativa")
    for name, row in cases.items():
        require(
            row["python"]["exit"] == row["rust"]["exit"]
            and not row["rust"]["changed_inputs"],
            name,
        )
        require(
            row["status"] != "different"
            or name
            in {
                "metadata",
                "cgats",
                "batch-nef",
                "parallel",
                "generic",
                "jpeg",
                "tune-performance",
            },
            name,
        )
        if name == "auto-nef":
            require(row["status"] == "matched_error", name)
        if name == "chart-auto":
            require(row["status"] == "matched", name)
    count = check_auto(target)
    print(
        target,
        "consola",
        dict(totals),
        "perfilado directo",
        16 - count,
        "/ 16, controlado 16 / 16",
    )
    return totals["different"] + count


def check_auto(target):
    # Case -> (profile status, status of validation on reserved captures, exit).
    expected = {
        "initial_rejection": (None, None, 2),
        "broken": (None, None, 2),
        "damaged_capture": ("validated", None, 0),
        "damaged_holdout": ("validated", "not_validated", 0),
        "training_rejection": ("rejected", None, 2),
        "accepted": ("validated", None, 0),
        "held_out": ("validated", "validated", 0),
        "validation_failure": ("rejected", "rejected", 2),
        "inconclusive": ("validated", "not_validated", 0),
        "custom_paths": ("validated", "validated", 0),
        "without_calibration": ("validated", None, 0),
        "expired": ("expired", None, 2),
        "mixed": ("validated", None, 0),
        "raw_target": ("validated", None, 0),
        "empty_targets": ("validated", None, 2),
        "default_model": ("rejected", None, 2),
    }
    cases = load(target, "auto")["cases"]
    equal(cases.keys(), expected.keys(), "Escenarios de perfilado")
    counts = Counter()
    changes = 0
    for name, row in cases.items():
        state, valid, code = expected[name]
        native, ref = row["native"], row["direct"]
        require(
            row["expected_outcome"]
            and row["originals_unchanged"]
            and not row["delegations"],
            name,
        )
        require(native == row["controlled"] and not row["controlled_differences"], name)
        require(
            row.get("status") == state
            and row.get("validation") == valid
            and native["exit"] == ref["exit"] == code,
            name,
        )
        files = native["outputs"]
        equal(files.keys(), ref["outputs"].keys(), name)
        if state:
            require(
                {"camera.icc", "camera.profile.json", "profile.json"}.issubset(files),
                name,
            )
            passes = row["mean"] <= 5 and row["max"] <= 10
            require(
                passes
                == (row["training"] == "passed")
                == (name not in ("training_rejection", "default_model")),
                name,
            )
        else:
            require("camera.icc" not in files and "profile.json" not in files, name)
        require(
            row["proof_count"]
            == sum(path.endswith(".proof.json") for path in files)
            == int(code == 0),
            name,
        )
        require(("renders/batch_manifest.json" in files) == (code == 0), name)
        if code == 0:
            stem = "target" if name == "raw_target" else "a"
            require(
                {
                    f"renders/{stem}.tiff",
                    f"renders/{stem}.tiff.probraw.proof.json",
                    f"renders/_linear_audit/{stem}.scene_linear.tiff",
                }.issubset(files),
                name,
            )
        if name == "custom_paths":
            require(
                {
                    "spec/master.json",
                    "spec/develop.json",
                    "spec/validación.json",
                }.issubset(files),
                name,
            )
        if name == "raw_target":
            require("targets/target.dng.probraw.json" in files, name)
        if name == "default_model":
            require(
                "--min-confidence" in row["args"]
                and "--allow-fallback-detection" in row["args"],
                name,
            )
        delta = {k for k in ("exit", "stdout", "stderr") if native[k] != ref[k]}
        for key, digest in files.items():
            if digest != ref["outputs"][key]:
                delta.add(key)
            if digest != "dir":
                counts[Path(key).suffix] += 1
                require(len(digest) == 64, key)
                if key.endswith((".icc", ".png", ".tiff", ".yml")):
                    require(digest == ref["outputs"][key], key)
        equal(delta, row["direct_differences"].keys(), name)
        changes += bool(delta)
    require(
        counts
        == Counter({".tiff": 55, ".icc": 14, ".png": 37, ".json": 169, ".yml": 26}),
        "Salidas de perfilado",
    )
    return changes


def packages():
    import hashlib
    import tarfile
    import zipfile

    records = (HERE / "paquetes.sha256").read_text("utf8").splitlines()
    equal([Path(row).suffix for row in records], [".zip", ".gz"], "Paquetes")
    for line in records:
        digest, name = line.split("  ", 1)
        file = RUST / "target" / name
        require(Path(name).name == name and sha(file) == digest, name)
        platform = "Windows" if name.endswith(".zip") else "Linux"
        manifest = HERE / "results" / platform / "binarios.sha256"
        expected = {
            p: h
            for h, p in (
                r.split("  ", 1) for r in manifest.read_text("utf8").splitlines()
            )
        }
        expected["SHA256SUMS"] = sha(manifest)
        if platform == "Windows":
            with zipfile.ZipFile(file) as z:
                equal(z.namelist(), expected.keys(), name)
                for path, h in expected.items():
                    with z.open(path) as stream:
                        require(
                            hashlib.file_digest(stream, "sha256").hexdigest() == h, path
                        )
        else:
            with tarfile.open(file) as t:
                equal(t.getnames(), expected.keys(), name)
                for member in t.getmembers():
                    require(member.isfile(), member.name)
                    with t.extractfile(member) as stream:
                        require(
                            hashlib.file_digest(stream, "sha256").hexdigest()
                            == expected[member.name],
                            member.name,
                        )
        print(platform, len(expected) - 1, "archivos del paquete comprobados")


def main(strict, check_packages):
    if sys.flags.optimize:
        raise SystemExit("Ejecutar sin -O")
    receipt(HERE.parent / "migration")
    receipt(HERE.parent / "functional")
    receipt(HERE.parent / "functional/closure")
    for key, expected in json.loads((HERE / "sources.json").read_bytes()).items():
        path = (ROOT / key).resolve()
        require(path.is_relative_to(ROOT.resolve()) and sha(path) == expected, key)

    receipt(HERE)
    units = json.loads((RUST / "units.json").read_bytes())
    require(
        len(units["units"]) == len({u["crate"] for u in units["units"]}) == 18
        and all(u["exact"] == u["recorded"] for u in units["units"])
        and sum(u["exact"] for u in units["units"]) == units["exact"] == 11942,
        "Contratos de Rust Anything",
    )
    require(len(check_commands()) == 22 and len(ROWS) == 34, "Inventario")
    pending = sum(check(target) for target in ("Windows", "Linux"))
    if check_packages:
        packages()
    print("Integridad comprobada. La aceptación de la migración sigue pendiente.")
    if strict:
        print(
            f"{pending} comparaciones directas presentan diferencias. Siguen pendientes el lote C2PA, MTF, escritorio, carta física, pruebas de plataforma y obligaciones de Rust Anything."
        )
        return 1
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--strict", action="store_true")
    parser.add_argument("--packages", action="store_true")
    args = parser.parse_args()
    raise SystemExit(main(args.strict, args.packages))
