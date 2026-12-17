"""Recheck local integrity and the scope of the acceptance decision."""

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(1, str(HERE.parent))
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
    build = load(target, "build")
    require(build["platform"] == target, target)
    for label in ("real", "flow", "battery", "paths"):
        report = load(target, label)
        for k in ("python", "platform", "cli_sha256", "desktop_sha256"):
            if k == "desktop_sha256" and label == "paths":
                # Only the CLI was invoked in this test.
                continue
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
    require(
        sum(s["passed"] for tests in rust.values() for s in tests)
        == (39 if target == "Windows" else 38),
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
        equal(obs["menus"], inventory("shared", "native"), "Menús")
        equal(
            [b["name"] for b in obs["buttons"]],
            [*inventory("buttons"), "Balance de cámara"],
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
        control = saves["before"]
        require(
            control["reader"] and control["cases"] == control["failed"] == 12,
            "Caso de control",
        )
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
    for key in ("batch-nef", "parallel", "generic"):
        row = cases[key]
        ref = row["python"]
        require(row["rust"]["exit"] == ref["exit"] == 0, key)
        tiffs = {p for p in ref["outputs"] if p.endswith(".tiff")}
        require(len(tiffs) == (4 if key == "parallel" else 2), key)
        for path in tiffs:
            require(row["rust"]["outputs"][path] == ref["outputs"][path], path)
    # The report and the HTML summary describe this particular snapshot.
    # A change in results needs review before reusing their conclusions.
    expected = {
        "blocked": {"chart-auto", "auto-nef", "jpeg"},
        "different": {
            "metadata",
            "cgats",
            "generic",
            "batch-nef",
            "parallel" if target == "Windows" else "tune-performance",
        },
        "matched_error": {"malformed", "auto-batch"}
        | ({"check-amaze"} if target == "Linux" else set()),
    }
    for state, names in expected.items():
        equal(
            {name for name, row in cases.items() if row["status"] == state},
            names,
            target + " " + state,
        )
    require(totals["matched"] + totals["matched_error"] == 20, "Coincidencias")
    print(target, dict(totals))
    return totals["blocked"] + totals["different"]


def main(strict):
    if sys.flags.optimize:
        raise SystemExit("Ejecutar sin -O")
    receipt(HERE.parent)
    for key, expected in json.loads((HERE / "sources.json").read_bytes()).items():
        path = (ROOT / key).resolve()
        require(path.is_relative_to(ROOT.resolve()) and sha(path) == expected, key)

    receipt(HERE)
    require(len(check_commands()) == 22 and len(ROWS) == 34, "Inventario")
    pending = sum(check(target) for target in ("Windows", "Linux"))
    from render import render

    require(
        (HERE / "matriz.html").read_text("utf8") == render(validate=False),
        "Matriz desactualizada",
    )
    print("Evidencias coherentes. El informe distingue ensayos y aceptación.")
    if strict:
        print(
            f"Equivalencia pendiente en {pending} ejecuciones. Faltan macOS, carta real y cobertura de escritorio."
        )
        return 1
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--strict", action="store_true")
    raise SystemExit(main(parser.parse_args().strict))
