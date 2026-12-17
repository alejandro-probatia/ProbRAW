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
    inventory,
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
    for label in (
        "real",
        "flow",
        "battery",
        "paths",
        "editing",
        "controls",
        "boundaries",
    ):
        report = load(target, label)
        for k in ("python", "platform", "cli_sha256", "desktop_sha256"):
            require(build[k] == report[k], f"{target} {label} {k}")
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
    require(sum(s["passed"] for s in rust["jpeg12"]) == 1, "Códec JPEG de 12 bits")
    require(
        sum(s["passed"] for tests in rust.values() for s in tests)
        == (49 if target == "Windows" else 48),
        "Total Rust",
    )
    require(build["clippy"] == {"app": "ok", "desktop": "ok"}, "Clippy")
    batteries = load(target, "battery")["tests"]
    equal(batteries.keys(), TESTS.keys(), "Baterías")
    for name, data in batteries.items():
        require(
            data["exit"] == 0 and sha(RUST / data["script"]) == data["script_sha256"],
            name,
        )
    layout = load(target, "layout")
    equal(layout.keys(), ["1366x768", "1440x900", "1800x1020"], "Resoluciones")
    for width, case in layout.items():
        require(case["requested"] == width and not case["differences"], width)
        require(
            case["python"] == case["native"] and len(case["native"]) == 25, "Geometría"
        )
        for channel in ("screen", "srgb"):
            row = case["rgb"][channel]
            require(
                row["samples"] == 1036800
                and row["different"] == 0
                and row["native_sha256"] == row["python_sha256"],
                width + channel,
            )

    real, flow = load(target, "real"), load(target, "flow")
    require(
        real["sensor"] == "NEF" and flow["sensor"] == "synthetic DNG", "Tipo de sensor"
    )
    require(
        real["input_sha256"]
        == "6fcf5d4079368f7a2ac1c4c9b7638b524bcfe83c8209a2a91d3afed5d12e8cc7",
        "NEF real de referencia",
    )
    package = load(target, "package")
    for k in ("platform", "manifest_sha256", "package_files"):
        require(package[k] == build[k], k)
    require(
        not package["native_cli_override"]
        and package["input_sha256"] == real["input_sha256"]
        and package["matched"]
        == ["original.rgb", "ajustada.rgb", "ajustes.json", "resultado.tiff"],
        "Prueba de distribución local",
    )
    require(real["input_sha256"] != flow["input_sha256"], "Separar carta y foto")
    require(
        real["probe_sha256"] == flow["probe_sha256"]
        and real["harness_sha256"] == flow["harness_sha256"],
        "Pruebas del mismo escritorio",
    )
    for data in (real, flow):
        obs = data["observed"]
        equal(
            obs["menus"],
            [
                *inventory("shared", "native"),
                "Configuracion/Restaurar receta por defecto",
                "Configuracion/Configuración global...",
                "Ajustes de imagen/Seleccionar recorte",
                "Ajustes de imagen/Limpiar recorte",
                "Ajustes de imagen/Nivelar horizontal",
                "Ajustes de imagen/Nivelar vertical",
                "Ajustes de imagen/Limpiar nivelado",
                "Ajustes de imagen/Muestras Lab y diferencias de color",
                "Ayuda/Diagnóstico de herramientas",
                "Ayuda/Buscar actualizaciones...",
                "Perfil ICC/Gamut 3D y corte Lab 2D...",
            ],
            "Menús",
        )
        equal(
            [b["name"] for b in obs["buttons"]],
            [*inventory("buttons"), "Balance de cámara", "Editar curva…"],
            "Botones",
        )
        require(data["instrumented"] and not obs["window_shown"], "Sin pantalla")
        require(
            data["originals_unchanged"] and data["collision_protected"], "Conservación"
        )
        require(
            obs["first_nef_exposure"] == 0.85
            and obs["edited_nef_exposure"]
            == obs["reopened_ev"]
            == data["sidecar"]
            == 0.65,
            "Mochila",
        )
        require(
            (obs["seed_detail"], obs["seed_brightness"]) == (55, 31), "Detalle y brillo"
        )
        require(
            obs["next_nef_exposure"]
            == obs["second_tiff_exposure"]
            == obs["restored_detail"]
            == obs["restored_brightness"]
            == 0,
            "Aislamiento",
        )
        require(
            obs["next_nef_space"] == "ProPhoto RGB"
            and obs["wb_mode"] == "camera_metadata",
            "Restablecimiento",
        )
        require(obs["undo"] == 0 and obs["redo"] == -1.25, "Historial")
        require(
            obs["nef_space_changes_display"]
            and obs["nef_space_changes_histogram_input"],
            "Gestión del color",
        )
        photos = [
            data["files"]["nef-" + s + ".tiff"] for s in ("adobe", "prophoto", "srgb")
        ]
        require(
            len({f["icc"] for f in photos}) == len({f["sha256"] for f in photos}) == 3,
            "ICC distintos",
        )
        for f in photos:
            require(
                f["correct_icc"]
                and f["identical"]
                and f["sha256"] == f["reference_sha256"],
                "TIFF contra Python",
            )
            require(
                [f["width"], f["height"]]
                == ([8288, 5520] if data is real else [720, 480]),
                "Resolución",
            )
        require(
            all(
                f["bits"] == 16 and f["channels"] == 3 and f["icc"]
                for f in data["files"].values()
            ),
            "TIFF de salida",
        )
    obs = flow["observed"]
    require(obs["detail_changes_display"] and obs["undo_adjustments"], "Ajustes")
    require(
        obs["states"] == flow["session_rows"] == ["done", "done", "error"],
        "Estados de cola",
    )
    require(
        flow["audit_count"] == len(flow["proofs"]) == 2
        and flow["manifest_count"] == 1
        and all(not p["exit"] for p in flow["proofs"]),
        "Auditoría y firma",
    )
    digest = lambda key: flow["files"][key + ".tiff"]["sha256"]
    require(
        digest("01_v002") == digest("exposure") != digest("adjusted")
        and digest("04") == digest("nef-adobe"),
        "Salidas de cola",
    )
    require(
        obs["clipping_rejected"] and obs["chart_generated"] and obs["chart_applied"],
        "Control de la carta",
    )
    chart = flow["chart"]
    require(
        chart["training_accepted"]
        and not chart["independent_validation"]
        and chart["mean_delta_e2000"] <= 5
        and chart["max_delta_e2000"] <= 10
        and chart["icc_sha256"] == flow["files"]["session.tiff"]["icc"],
        "Aplicación de ICC",
    )

    if target == "Windows":
        saves = load(target, "reopen")
        for key in ("concurrent", "normal"):
            require(
                saves[key]["reader"] == (key == "concurrent")
                and saves[key]["cases"] == 60
                and saves[key]["failed"] == 0,
                key,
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
    edges = load(target, "boundaries")["cases"]
    compared = {
        "invalid_raw_options",
        "automatic_dng",
        "automatic_holdout",
        "automatic_split",
        "automatic_excess",
    }
    if target == "Linux":
        compared.update({"pack_gpl2", "pack_gpl3"})
    refused = {"batch_c2pa", "automatic_minimum"}
    equal(edges.keys(), compared | refused, "Casos adicionales")
    for label, trial in edges.items():
        require(trial["originals_unchanged"], label)
        if label in compared:
            require(
                trial["reference_exit"] == trial["exit"] == 2 and trial["identical"],
                label,
            )
        else:
            require(trial["exit"] == 125 and not trial["new_files"], label)
    for name, expected in [
        ("automatic_holdout", ["001_chart"]),
        ("automatic_split", ["001_chart", "002_second"]),
        ("automatic_excess", ["001_chart"]),
    ]:
        files = edges[name]["new_files"]
        require(
            sorted(Path(p).stem for p in files if p.endswith(".tiff")) == expected
            and not any("z-reserved" in p for p in files),
            name,
        )
    edited = load(target, "editing")
    action = edited["actions"]
    require(
        not action["window_shown"] and edited["originals_unchanged"], "Editor protegido"
    )
    for event in [
        "actions_ok",
        "apply_paste",
        "apply_selection",
        "cache",
        "cache_clear",
        "named_profiles",
        "preferences",
        "tools",
    ]:
        require(action[event] is True, event)
    require(
        action["methods"] == methods and action["raw_method"] in methods, "Selector RAW"
    )
    require(
        action["installer_selection"].endswith(
            ".exe" if target == "Windows" else ".deb"
        ),
        "Selección de paquete",
    )
    require("ΔE00" in action["lab"] and "ΔE76" in action["lab"], "Mediciones Lab")
    equal(
        edited["profiles"],
        ["color_contrast", "detail", "raw_export"],
        "Ajustes guardados",
    )
    equal(
        edited["files"].keys(),
        ["crop", "redo", "undo", "linear", "turn", "level", "curve"],
        "Exportación",
    )
    for key, trial in edited["files"].items():
        require(
            trial["different"] == trial["max_abs_diff"] == 0
            and trial["sha256"] == trial["reference_sha256"],
            key,
        )
    delta = {
        key: action["mtf"][key] - expected
        for key, expected in edited["mtf_python"].items()
        if action["mtf"][key] != expected
    }
    require(
        delta == edited["mtf_differences"] and set(delta).issubset({"acutance"}),
        "Comparación MTF",
    )
    require(
        action["gamut_interaction"]
        and len(edited["gamut_python"]) == 4
        and action["gamut_counts"] == edited["gamut_python"],
        "Comparación de los cuatro pares de gamut",
    )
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
    print(target, dict(totals), "MTF", delta)
    return totals["different"]


def packages():
    import hashlib
    import tarfile
    import zipfile

    for line in (HERE / "paquetes.sha256").read_text("utf8").splitlines():
        digest, name = line.split("  ", 1)
        file = RUST / "target" / name
        require(Path(name).name == name and sha(file) == digest, name)
        if name == "probraw-044-before-native.zip":
            continue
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
    from render import render

    require(
        (HERE / "matriz.html").read_text("utf8") == render(validate=False),
        "Matriz desactualizada",
    )
    print("Evidencias coherentes. El informe distingue ensayos y aceptación.")
    if strict:
        print(
            f"Quedan {pending} comparaciones de consola con diferencias. Revisar además MTF, escritorio, firma C2PA, calibración automática, carta real y macOS."
        )
        return 1
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--strict", action="store_true")
    parser.add_argument("--packages", action="store_true")
    args = parser.parse_args()
    raise SystemExit(main(args.strict, args.packages))
