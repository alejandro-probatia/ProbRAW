"""Check the ICC workflow, native packages and direct equivalence."""

import argparse
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
sys.path[:0] = [str(RUST), str(RUST.parent)]
from altura.revision import verify
from barra.revision import geometry as baseline_geometry
from color_nef.revision import navigation
from configuracion.comprobar import signing
from distribucion import comprobar as history
from escala import pantallas
from escala.revision import check_steps
from instalacion import comprobar as installation
from muestras_panel import comparar
from muestras_panel.comparar import read, records, viewer
from muestras_panel.zoom import check_gallery, verify_zoom
from navegacion.revision import exports
from panel_icc import galeria
from panel_icc.revision import compare_regions, form
from PIL import Image, ImageChops
from rendimiento.revision import checks as performance_checks

HTML = "ProbRAW-comparacion.html"
RELEASE = RUST / "target/calibracion-y8ejy7ru"
PREVIOUS = RUST / "rendimiento"
comparar.HERE = HERE


def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def origin():
    previous = PREVIOUS / "sources.json"
    assert (
        digest(previous)
        == "a420bb092f0d00787cb81abe9391abfeeddaf3c2725ddd68b2b160f78c41c9ae"
    )
    before, after = read(previous), read(HERE / "sources.json")
    assert set(after) == set(before) | {"rust/rendimiento/SHA256SUMS"}
    assert {k for k in before if before[k] != after[k]} == {
        "rust/desktop/src/catalogue.inc",
        "rust/desktop/src/profile_controls.inc",
        "rust/desktop/src/panels.h",
        "rust/desktop/src/layout.h",
        "rust/desktop/src/widgets.cpp",
        "rust/README.md",
        "rust/HANDOFF.md",
    }
    history.prior.receipts(RUST.parent, after)


def distribution(folder, hashes, packages, win):
    system = folder.name
    inventories = read(folder / "packages.json")
    assert inventories.keys() == history.PACKAGES[system].keys()
    run = next(iter(inventories.values()))["run"]
    assert run["manifest"] == digest(folder / "payload.sha256")
    payload = history.manifest(folder / "payload.sha256")
    assert len(payload) == run["files"] == (682 if win else 208)
    ext = ".exe" if win else ""
    assert payload["probraw" + ext] == run["cli"]
    assert payload["probraw-ui" + ext] == run["desktop"]
    assert not any(
        n.lower().endswith((".py", ".pyc", ".pyd", ".pem", ".key", ".nef"))
        for n in payload
    )
    assert run["version"] == {"exit": 0, "output": "probraw 0.4.4"}
    assert run["gamut"]["counts"] == run["gamut"]["expected"]
    assert all(run[k]["exit"] == 0 for k in ("help", "tools", "c2pa"))
    assert run["amaze"] == (
        {"status": "ok", "exit": 0} if win else {"status": "missing_gpl3", "exit": 2}
    )
    for kind, name in history.PACKAGES[system].items():
        assert inventories[kind] == {"sha256": hashes[name], "run": run}
        if packages:
            if kind == "deb":
                history.debian(
                    RELEASE / name,
                    {**payload, "SHA256SUMS": run["manifest"]},
                    folder / "control",
                )
            else:
                history.prior.archive(RELEASE / name, payload)
    if win and packages:
        installer = (RELEASE / history.SETUP).read_bytes()
        assert (
            installer.startswith(b"MZ")
            and b"Inno Setup Setup Data (6.7.0)" in installer
        )
    diagnostics = read(folder / "diagnostico.json")
    assert diagnostics["cli"] == run["cli"]
    for name in ("amaze", "c2pa"):
        check = diagnostics["check-" + name]
        assert check["python"]["exit"] == check["rust"]["exit"] == run[name]["exit"]
        assert check["equal"]["stderr"]
        if name == "amaze":
            assert (
                check["python"] == check["rust"]
                and check["rust"]["status"] == run[name]["status"]
            )
            assert all(check["equal"].values()) and not check["different"]
        else:
            assert check["different"] == ["module_path", "native_libraries"]
            assert not check["equal"]["file"] and not check["equal"]["stdout"]
            assert check["python"]["module"] == "__init__.py"
            assert check["rust"]["libraries"] == [check["rust"]["module"]]
    signing(folder, run)
    assert all(
        t["observed"]["remaining"] == 0
        for t in read(folder / "firmas.json")["tests"].values()
    )
    regression = read(folder / "regression.json")
    for kind in ("cli", "desktop"):
        assert regression[kind] == run[kind]
    tests = regression["tests"]
    assert len(tests) == 4 and all(test["exit"] == 0 for test in tests.values())
    assert (
        sum(
            "all 4 files matched byte for byte" in row
            for row in tests["rust/desktop/tests/verify.py"]["stdout"]
        )
        == 10
    )
    assert len(tests["rust/desktop/tests/sessions.py"]["stdout"]) == 6
    checks = read(folder / "checks.json")
    assert checks["clippy"] and checks["build"] == [
        "Native matches: 40/40 (20 successful, 20 expected errors)",
        f"Standalone checks passed with {5 if win else 8} pinned libraries and 23 command switches",
    ]
    assert checks["camera"] == [
        f"{name} (5520, 8288, 3) all 4 files matched byte for byte"
        for name in ("nef", "nef-wb")
    ]
    success = checks["tests2"]
    assert not success["failed"] and not success["blas"]
    previous = PREVIOUS / "results" / system
    before = read(previous / "checks.json")
    assert before["tests2"] == success and len(success["ok"]) == (123 if win else 124)
    cli = checks["unit_cli"]
    assert not cli["failed"] and not cli["blas"]
    assert before["unit_cli"] == cli and len(set(cli["ok"])) == (46 if win else 45)
    for filename in [
        "lotes.json",
        "medidas.json",
        "lote.json",
        "ensayo.json",
        "camera.json",
        "lineal.json",
    ] + (["cache.json", "integridad.json"] if win else []):
        assert digest(folder / filename) == digest(previous / filename)
    older = history.manifest(previous / "payload.sha256")
    assert set(payload) == set(older)
    assert {name for name in older if payload[name] != older[name]} == {
        "probraw-ui" + ext,
    }
    sample = read(folder / "panel.json")
    assert sample["desktop"] == run["desktop"] and sample["cli"] == run["cli"]
    verified = read(previous / "panel.json")
    assert sample["screens"] == verified["screens"] and len(sample["screens"]) == 8
    delta = read(folder / "panel_delta.json")
    assert (
        delta.keys() == sample["captures"].keys() == verified["captures"].keys()
        and len(delta) == 16
    )
    for name, row in delta.items():
        assert (
            row["current"] == sample["captures"][name]
            and row["previous"] == verified["captures"][name]
        )
        assert row["left"] == 0 and row["changed"] > 0 and row["rows"]
    for record in (folder / "tiempos").rglob("python-*.json"):
        assert digest(record) == digest(previous / record.relative_to(folder))
    if win:
        assert payload["native/raw_color/raw_r.dll"] == (
            "a3fd9dbe6a86d4e069e897026242b8e1abb5636d7ba651612a9631c92022053d"
        )
        assert payload["native/raw_color/vcomp140.dll"] == (
            "55aba23cdcd6484fbb06f4155b8ca75adfce7a881f10afd0c49457165e677164"
        )
    if not win:
        installs = []
        for name in ("deb1", "deb2"):
            verify_deb(folder / name, RELEASE / history.DEB if packages else None)
            installs.append(read(folder / name / "result.json"))
        assert installs[0].pop("keyboard") != installs[1].pop("keyboard")
        assert installs[0] == installs[1]
    return run


def geometry(folder, win):
    # Check the old baseline under its original conditions first. Keep all
    # current pixel counts and compare mismatches by location and RGB.
    prior = PREVIOUS / "results" / folder.name
    print("Versión anterior", end=" · ")
    baseline_geometry(prior, win)
    expected = read(prior / "visual.json")
    current = read(folder / "visual.json")
    measured = read(folder / "zonas.json")
    assert current.keys() == expected.keys() == measured.keys()
    for size, layout in current.items():
        old = expected[size]
        for key in ("requested", "python", "native", "differences", "rgb"):
            assert layout[key] == old[key]
        if "compact" in old:
            small = layout["compact"]
            assert small["images"].keys() == old["compact"]["images"].keys()
            for key in ("native", "requested", "reference", "signals"):
                assert small[key] == old["compact"][key]
        lab = layout["lab"]
        assert lab["actions"] and lab["decode"] and lab["after_reference_refresh"]
        assert not lab["differences"] and lab["catalogue"] == old["lab"]["catalogue"]
        assert (
            len(layout["windows"]) == 12
            and layout["windows"].keys() == measured[size].keys()
        )
        for k, v in layout["windows"].items():
            assert v["size"] == list(map(int, size.split("x")))
            m = measured[size][k]
            assert v["different_pixels"] == m["count"] and not m["viewer"]
            assert (m["count"] == 0) == (k in ("0", "2"))
            if k in ("5", "7", "curve"):
                assert m["outside_bar"] == 0
                if not size.startswith("1280x"):
                    assert m["outside_zoom"] == 0
    print(
        folder.name,
        "· Versión actual con 8/48 ventanas idénticas y 9 donde solo cambia el zoom.",
    )
    compare_regions(folder)


def keyboard(folder, keys):
    assert (
        keys["strict_exit"] == 1
        and keys["size"] == [1440, 900]
        and keys["scale"] == 1
        and keys["dpi"] == 96
    )
    assert (
        keys["screens"].keys()
        == keys["python"].keys()
        == keys["rust"].keys()
        == {"sesion", "ajustar", "cola"}
    )
    for name, info in keys["screens"].items():
        images = []
        for side in ("python", "rust"):
            stats = keys[side][name].copy()
            file = folder / "teclado" / (side + "-" + name + ".png")
            assert digest(file) == info[side] == stats.pop("png")
            assert stats == {"dialog": [535, 355, 350, 110], "title": "Info"}
            with Image.open(file) as img:
                assert img.format == "PNG" and list(img.size) == keys["size"]
                images.append(img.convert("RGB"))
        diff = ImageChops.difference(*images)
        r, g, b = diff.split()
        assert (
            sum(ImageChops.lighter(r, ImageChops.lighter(g, b)).histogram()[1:])
            == info["pixels"]
        )
        if name == "ajustar":
            assert list(diff.getbbox()) == info["bounds"] == [1066, 192, 1436, 874]
            assert info["pixels"] > 0
        else:
            assert (
                info["pixels"] == 0
                and info["bounds"] is None
                and diff.getbbox() is None
            )
    print(
        "Ubuntu · Ctrl+R abre el mismo diálogo en las tres pestañas. La captura de Ajustar difiere en el panel derecho."
    )


def timing(folder, run):
    attempts = read(folder / "repeticiones.json")
    overlap = read(folder / "tiempos/aislada/rust-tarde.json")
    reference = read(folder / "tiempos/beta/python-tarde.json")
    assert len(attempts) == 4
    during = []
    for attempt in attempts:
        assert (
            attempt["originals"] == reference["originals"]
            and attempt["plan"] == reference["plan"]
        )
        assert attempt["desktop"] == run["desktop"] and attempt["cli"] == run["cli"]
        assert attempt["probe"] == overlap["probe"]
        row = attempt["states"]["tarde"]
        assert row["attempt"] >= 1050 and row["ready"] >= row["attempt"]
        assert row["guarded"] == row["loading"] and row["idle"] and row["enabled_end"]
        assert row["disabled"] == 0 and row["enabled"]
        assert (
            row["photo"] == row["marked"] == row["selected"] == row["strip"] == "B.tiff"
        )
        assert row["rgb"] == reference["states"]["tarde"]["rgb"]
        if "provisional" in row:
            assert row["first"] <= row["attempt"] and row["guarded_first"]
            if row["loading"]:
                during.append(attempt)
    assert during and during[0] == overlap
    print(
        "Ubuntu · Cuatro selecciones tardías correctas. En una ya había terminado la decodificación."
    )


def verify_deb(folder, package):
    METRICS = folder.parent
    data = json.loads((folder / "result.json").read_bytes())
    ref = json.loads((METRICS / "packages.json").read_bytes())["deb"]
    assert data["package"] == ref["sha256"]
    assert data["exercise"] == ref["run"]
    assert data["keyboard"]["desktop"] == ref["run"]["desktop"]
    assert data["installed"]["query"] == "install ok installed 0.4.4~rust1 amd64"
    inventory = data["installed"]["files"]
    assert len(inventory) == 223
    tree = {
        name.removeprefix("/opt/probraw/"): v
        for name, v in inventory.items()
        if name.startswith("/opt/probraw/")
    }
    assert (
        tree.pop("SHA256SUMS")
        == ref["run"]["manifest"]
        == digest(METRICS / "payload.sha256")
    )
    manifest = (METRICS / "payload.sha256").read_text(encoding="utf-8").splitlines()
    assert tree == {line[66:]: line[:64] for line in manifest}
    assert inventory["/usr/bin/probraw"] == tree["probraw"] == ref["run"]["cli"]
    assert (
        inventory["/usr/bin/probraw-ui"] == tree["probraw-ui"] == ref["run"]["desktop"]
    )
    assert (
        len(data["installed"]["icons"]) == 8
        and "/usr/share/applications/probraw.desktop" in inventory
    )
    if package:
        assert digest(package) == data["package"]
        assert installation.payload(package) == inventory
    before = data["user_before"]
    assert before == {
        "Carta.tiff": digest(
            HERE.parents[1] / "testdata/charts/synthetic_colorchecker.tiff"
        ),
        "ProbRAW.conf": hashlib.sha256(b"[General]\nidioma=es\n").hexdigest(),
    }
    assert data["user_after"] == {
        **before,
        "resultado.tiff": ref["run"]["editor"]["resultado.tiff"],
    }
    steps = ["--install", "--install", "--remove", "--install", "--purge"]
    for i, (op, row) in enumerate(zip(steps, data["actions"], strict=True)):
        assert row["operation"] == op and row["exit"] == 0 and not row["stderr"]
        action = "Setting up probraw" if op == "--install" else "Removing probraw"
        assert any(line.startswith(action) for line in row["log"])
        assert row["user"] == (data["user_after"] if i else before)
    assert data["absent_after_purge"]
    keyboard(folder, data["keyboard"])


def inspect_direct(folder, win, run):
    old = PREVIOUS / "results" / folder.name
    previous = read(old / "actual.json")
    now = read(folder / "actual.json")
    report = read(folder / "diferencias.json")
    baseline = read(old / "diferencias.json")
    assert len(previous) == len(now) == 91 and previous.keys() == now.keys()
    assert (
        report["previous_cli"] == baseline["cli"]
        and report["cli"] == run["cli"] == baseline["cli"]
    )
    assert (
        report["inputs"] == baseline["inputs"]
        and report["charts"] == baseline["charts"]
    )
    assert report["differences"].keys() == baseline["differences"].keys()
    diff = report["differences"]["ext-tune"]
    assert diff["stdout"] == diff["policy.json"]
    expected = {
        ".recommended_policy." + k
        for k in (
            "native_threads",
            "opencv_threads",
            "batch_native_threads",
            "batch_worker_cap",
        )
    }
    expected.update({".active_policy.mode", ".active_policy.interactive_worker_cap"})
    if not win:
        expected.add(".hardware.available_memory_bytes")
    assert set(diff["stdout"]) == expected
    assert {k for k, v in now.items() if v["python"] != v["rust"]} == report[
        "differences"
    ].keys()
    for name, pair in now.items():
        ref, rust = pair["python"], pair["rust"]
        assert rust["status"] == ref["status"] == previous[name]["rust"]["status"]
        assert (
            ref["stderr"] == rust["stderr"]
            and not ref["changed"]
            and not rust["changed"]
        )
        for file, value in rust["outputs"].items():
            if file.endswith((".tiff", ".png", ".icm")):
                assert (
                    value
                    == ref["outputs"][file]
                    == previous[name]["rust"]["outputs"][file]
                )
    print(
        folder.name,
        f"· {91 - len(report['differences'])}/91 comparaciones de consola exactas. Coinciden los 91 códigos y las salidas de error.",
    )
    return len(report["differences"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packages", action="store_true")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    for folder in (
        HERE,
        PREVIOUS,
        RUST / "muestras_panel",
        RUST / "color_nef",
        RUST / "reducida",
        RUST / "incrustada",
        RUST / "navegacion",
        RUST / "escala",
        RUST / "seleccion",
        RUST / "barra",
        RUST / "altura",
        RUST / "panel_mtf",
        RUST / "estado",
    ):
        history.prior.receipts(folder, history.manifest(folder / "SHA256SUMS"))
    origin()
    hashes = history.manifest(HERE / "paquetes.sha256")
    assert set(hashes) == {
        history.WIN,
        history.SETUP,
        history.LINUX,
        history.DEB,
        HTML,
        pantallas.HTML,
        galeria.GALLERY,
    }
    if args.packages:
        history.prior.receipts(RELEASE, hashes)
    differences = 0
    for system in ("windows", "linux"):
        folder = HERE / "results" / system
        win = system == "windows"
        run = distribution(folder, hashes, args.packages, win)
        geometry(folder, win)
        form(folder, run, win)
        if not win:
            timing(folder, run)
        performance_checks(folder, run)
        verify_zoom(folder)
        navigation(folder, run)
        exports(folder, run)
        verify(folder, run, win)
        scale = read(folder / "visor.json")
        assert scale["desktop"] == run["desktop"] and scale["cli"] == run["cli"]
        assert check_steps(scale) == (8683773 if win else 8791073)
        print(
            f"{system} · El visor supera 33 mediciones de tamaño real con TIFF y DNG."
        )
        delta = inspect_direct(folder, win, run)
        assert delta == (5 if win else 4)
        differences += delta
    rows = list(records())
    assert len(rows) == 362
    assert sum(not row[-1] for row in rows if " · Imagen · " in row[0]) == 118
    assert sum(not row[-1] for row in rows if "Escritorio" in row[0]) == 16
    assert sum(not row[-1] for row in rows if "Cartas" in row[0]) == 26
    if args.packages:
        galeria.render(RELEASE / galeria.GALLERY)
        viewer.check(RELEASE / HTML, rows)
        check_gallery(RELEASE / HTML, HERE / "results")
        pantallas.HERE = HERE
        pantallas.render(RELEASE / pantallas.HTML)
    print(
        "Coinciden 16 de 96 ventanas a igual tamaño y 26 de 26 superposiciones de cartas. Se midieron también las 120 vistas y 120 ventanas de selección."
    )
    if args.strict and (differences or any(row[-1] for row in rows)):
        print(
            "Pendientes de revisión las diferencias funcionales y visuales y las pruebas sin completar en Windows y Linux."
        )
        return 1
    return 0


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar Python sin -O.")
    raise SystemExit(main())
