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


def check_signing(target, build):
    cases = load(target, "signed")["cases"]
    signed = {
        "local",
        "session",
        "configured",
        "encrypted",
        "legacy",
        "parallel",
        "dng",
        "nef",
        "icc",
    }
    unsigned = {"disabled", "unavailable", "empty_url"}
    errors = {
        "required",
        "incomplete",
        "missing_cert",
        "missing_key",
        "bad_key",
        "unsupported",
        "tsa_error",
        "wrong_secret",
    }
    equal(cases.keys(), signed | unsigned | errors, "Escenarios")
    changed = checked = 0
    for name, row in cases.items():
        ref, rust = row["python"], row["rust"]
        require(
            row["delegations"] == 0
            and row["identity_unchanged"]
            and row["originals_unchanged"],
            name,
        )
        require(ref["exit"] == rust["exit"] == (2 if name in errors else 0), name)
        equal(ref["outputs"].keys(), rust["outputs"].keys(), name)
        delta = {k for k in ("exit", "stdout", "stderr") if ref[k] != rust[k]}
        for file, h in ref["outputs"].items():
            if rust["outputs"][file] != h:
                delta.add(file)
                require(
                    file.endswith(".json")
                    or (
                        file.endswith(".tiff")
                        and name in signed
                        and "_linear_audit/" not in file
                    ),
                    file,
                )
        equal(delta, row["direct_differences"].keys(), name)
        changed += bool(delta)
        require(
            row["failed_requests"]
            == (
                (1 if target == "Windows" else 3)
                if name in {"tsa_error", "unavailable"}
                else 0
            ),
            name,
        )
        require(
            row["stamps"] == (2 if name == "parallel" else int(name in signed)), name
        )
        if name in errors:
            require(not delta and not row["checks"], name)
            continue
        tests = row["checks"]
        require(
            len(tests["rust"])
            == len(tests["python"])
            == (2 if name == "parallel" else 1),
            name,
        )
        for py, rs in zip(tests["python"], tests["rust"], strict=True):
            require(py["image"] == rs["image"] and py["image"]["bits"] == 16, name)
            if name in unsigned:
                require(
                    py.get("c2pa_status_sha256") == rs.get("c2pa_status_sha256"), name
                )
            for verdict in [py, rs]:
                expected = {"proof": 0}
                if name in signed:
                    expected["c2pa"] = 0
                    require(
                        verdict["status"] == "signed"
                        and verdict["algorithm"] == "Ps256"
                        and verdict["ingredients"] == int(name != "nef"),
                        name,
                    )
                    for flag in [
                        "timestamp",
                        "link_matches",
                        "actions_match",
                        "proof_regenerated",
                        "untrusted_only",
                    ]:
                        require(verdict[flag], flag)
                else:
                    require(
                        verdict["status"]
                        == (
                            "not_configured"
                            if name == "disabled"
                            else "local_c2pa_failed"
                        ),
                        name,
                    )
                if name == "local":
                    expected.update(
                        wrong_input=2,
                        wrong_proof_input=2,
                        changed_tiff=2,
                        changed_proof_tiff=2,
                    )
                require(
                    {k: v["exit"] for k, v in verdict["checks"].items()} == expected,
                    name,
                )
                checked += len(expected)
    require(checked == 54, "Comparaciones del verificador")
    print(
        target,
        "firma",
        len(cases) - changed,
        "/ 20 directas,",
        checked,
        "verificaciones del mismo activo",
    )
    report = load(target, "gui")
    require(
        report["source_sha256"] == sha(RUST / "desktop/src/widgets.cpp")
        and report["actions_sha256"] == sha(HERE / "dialog.inc"),
        "Recorridos de escritorio",
    )
    check_gui(report)
    reads = load(target, "inspect")["reads"]
    equal(reads.keys(), ["local", "external"], target)
    for k, sample in reads.items():
        require(
            sample["fields_equal"]
            and sample["originals_unchanged"]
            and sample["delegations"] == 0,
            k,
        )
        require(
            sample["asset"] == report["tests"][k]["outputs"]["single.tiff"]["sha256"], k
        )
        py, rs = sample["python"], sample["rust"]
        require(len(py) == len(rs) == 2 and all(r["exit"] == 0 for r in py + rs), k)
        require(
            sample["python_repeat"] == (py[0] == py[1])
            and sample["rust_repeat"] == (rs[0] == rs[1]),
            k,
        )
        require(sample["direct"] == [x == y for x, y in zip(py, rs, strict=True)], k)
        changed += sample["direct"].count(False)
    changed += check_visual(target, "")
    if target == "Linux":
        gui = load(target, "sharedqt/gui")
        require(gui["probe_sha256"] == report["probe_sha256"], "Mismo binario Qt")
        check_gui(gui)
        check_visual(target, "sharedqt/")
    return changed


def check_gui(gui):
    equal(gui["tests"].keys(), ["local", "external"], "Firmas de escritorio")
    for mode, data in gui["tests"].items():
        observed = data["observed"]
        require(
            data["originals_unchanged"]
            and data["stamps"] == 3
            and data["sidecar_outputs"] == 2
            and data["delegations"] == 0,
            mode,
        )
        require(
            observed["inspected"]
            and observed["masked"]
            and observed["prefs_saved"]
            and observed["stays_open"]
            and observed["row"] == "done"
            and not observed["window_shown"],
            mode,
        )
        require(mode != "external" or data["secret_absent"], mode)
        equal(data["metadata"].keys(), ["quick", "gps", "signed"], "Consultas")
        for r in data["metadata"].values():
            require(
                r["panels"] == 5
                and r["json_equal"]
                and r["fields_equal"]
                and r["rows"] > 0
                and r["groups"] > 0,
                "Visor",
            )
        equal(
            data["outputs"].keys(), ["single.tiff", "raw.tiff", "batch/02.tiff"], mode
        )
        for name, out in data["outputs"].items():
            require(out["proof"]["exit"] == out["c2pa"]["exit"] == 0, name)
            if name.startswith("batch/"):
                require(
                    out["report"] == "batch_manifest"
                    and out["entrypoint"] == "gui_batch_develop",
                    name,
                )
            else:
                require(
                    out["report"] == "test_from_proof"
                    and out["no_external_report"]["exit"] == 2
                    and out["entrypoint"] == "gui_single_develop",
                    name,
                )


def check_visual(target, prefix):
    visual = load(target, prefix + "visual")
    p = visual["preferences"]
    require(p["size"] == [760, 620] and p["pixels"] == 471200, "Ajustes")
    for k in ("original", "rust"):
        require(
            sha(HERE / "results" / target / prefix / (k + ".png")) == p[k + "_sha256"],
            k,
        )
    if target == "Windows" or prefix:
        require(p["different_pixels"] == 0, "Ajustes a escala 1")
    changed = int(bool(p["different_pixels"]))
    equal(visual["layouts"].keys(), ["1800x1020", "1440x900", "1366x768"], target)
    for size, report in visual["layouts"].items():
        require(
            report["python"] == report["native"]
            and len(report["native"]) == 25
            and not report["differences"],
            size,
        )
        for k in ("screen", "srgb"):
            plane = report["rgb"][k]
            require(
                plane["different"] == 0
                and plane["python_sha256"] == plane["native_sha256"],
                size,
            )
        equal(report["windows"].keys(), list("0123567"), size)
        for view in report["windows"].values():
            w, h = view["size"]
            require(
                w * h == view["pixels"] and 0 <= view["different_pixels"] <= w * h, size
            )
            changed += int(bool(view["different_pixels"]))
    print(target, prefix or "Qt de distribución", changed, "capturas distintas de 22")
    return changed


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
    for label in ("battery", "paths", "controls", "auto", "gui", "signed", "inspect"):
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
    c2pa_count = check_signing(target, build)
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
    for key, count in {
        "core": 1,
        "io": 1,
        "desktop": 24 if target == "Windows" else 23,
    }.items():
        require(sum(t["passed"] for t in rust[key]) == count, key)
    require(build["clippy"] == {"app": "ok", "io": "ok", "desktop": "ok"}, "Clippy")
    sdk = build["sdk"]
    require(
        files["c2pa/" + sdk["file"]] == sdk["sha256"]
        and sdk["signed_read"] == 0
        and sdk["corrupt_copy"] == 125,
        "SDK",
    )
    batteries = load(target, "battery")["tests"]
    equal(batteries.keys(), TESTS.keys(), "Baterías")
    for name, data in batteries.items():
        require(sha(RUST / data["script"]) == data["script_sha256"], name)
        if data["exit"]:
            require(name == "desktop" and data["exit"] == 1, name)
            failures = load(target, "first-failures")
            require(
                failures and data["groups"] + len(failures) == 10,
                "Comparación incompleta",
            )
            second = load(target, "repeat")
            for key in ("cli_sha256", "desktop_sha256", "platform", "python"):
                require(second[key] == build[key], key)
            retry = second["tests"][name]
            more = load(target, "repeat-failures")
            require(
                retry["script_sha256"] == data["script_sha256"]
                and retry["groups"] + len(more) == 10
                and retry["exit"] == int(bool(more)),
                name,
            )
            c2pa_count += len(failures) + len(more)
            print(
                target,
                "Diferencias conservadas del escritorio",
                failures,
                "repetición",
                more,
            )
    trial = load(target, "balance")
    for key in ("cli_sha256", "desktop_sha256", "platform", "python"):
        require(trial[key] == build[key], key)
    require(
        trial["input_sha256"] == report["input_sha256"] and len(trial["runs"]) == 3,
        "Balance",
    )
    for row in trial["runs"]:
        hashes = row["files"]
        require(
            hashes["settings"]["python"] == hashes["settings"]["rust"],
            "Receta de balance",
        )
        differs = hashes["output"]["python"] != hashes["output"]["rust"]
        require(
            differs == bool(row["different_bytes"]) and row["errors"] == int(differs),
            "Diferencia de TIFF",
        )
        c2pa_count += int(differs)
    print(
        target,
        "Balance NEF",
        [row["different_bytes"] for row in trial["runs"]],
        "bytes diferentes",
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
    return totals["different"] + count + c2pa_count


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
    receipt(HERE.parent / "validation")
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
            f"{pending} diferencias en pruebas directas y capturas principales. Siguen pendientes la equivalencia de archivos e informes, MTF, escritorio, carta física, pruebas de plataforma y obligaciones de Rust Anything."
        )
        return 1
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--strict", action="store_true")
    parser.add_argument("--packages", action="store_true")
    args = parser.parse_args()
    raise SystemExit(main(args.strict, args.packages))
