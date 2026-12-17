"""Verifica la consola autónoma, el escritorio y los paquetes de ProbRAW."""

import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
OLD = RUST / "teclado_raw"
sys.path[:0] = [str(RUST), str(RUST.parent)]
from barra_mtf import comprobar as mtf
from consola_rutas import comprobar as console
from distribucion_ui import comprobar as layout
from distribucion_ui import galeria
from formulario_raw import comprobar as anterior
from formulario_raw import controles_raw as contratos
from formulario_raw import galeria as panel
from informes_qa import pruebas
from mandos.comprobar import DETAIL, PANELS
from manual_nativo.documentos import MANUALS, check
from sensor import comprobar as sensor
from teclado_raw import comprobar as teclado
from teclado_raw import pruebas as medidas

parent = sensor.parent

last_release = parent.last_release

earlier = last_release.earlier

prior = earlier.prior
last, lab, pkg, history = prior.last, prior.lab, prior.pkg, prior.history
read, digest, manifest, EMPTY = prior.read, prior.digest, prior.manifest, prior.EMPTY
RELEASE = RUST / "target/informes-qa-igxmsqw9"


def sources():
    for folder in (
        HERE,
        OLD,
        teclado.OLD,
        anterior.OLD,
        console.OLD,
        mtf.OLD,
        layout.OLD,
        sensor.OLD,
        parent.OLD,
        last_release.OLD,
        earlier.OLD,
        prior.OLD,
        prior.prior.OLD,
        last.OLD,
        last.batch.HERE,
    ):
        pkg.prior.receipts(folder, manifest(folder / "SHA256SUMS"))
    assert (
        digest(OLD / "sources.json")
        == "cf0f99091a1f3628d476ed41f5a19ad9a8c47b869c6b0702ed250565a1a14536"
    )
    old, now = read(OLD / "sources.json"), read(HERE / "sources.json")
    assert len(now) == 949 and now.keys() == old.keys() | {
        "rust/teclado_raw/SHA256SUMS",
        "rust/desktop/src/editor/qa.rs",
    }
    assert {k for k in old if old[k] != now[k]} == {
        "rust/README.md",
        "rust/HANDOFF.md",
        "rust/desktop/src/editor.rs",
        "rust/desktop/src/main.rs",
        "rust/desktop/src/profile_controls.inc",
        "rust/desktop/src/tests.rs",
        "rust/desktop/src/widgets.cpp",
        "rust/fixtures/check_native.py",
        "rust/build_local.py",
        "rust/revelado/independent.py",
        "rust/revelado/SHA256SUMS",
    }
    pkg.prior.receipts(RUST.parent, now)


RAW_CONTROLS = PANELS - DETAIL


def desktop_x11(folder, current, case):
    repeat = folder / case
    second = read(repeat / "x11.json")
    assert second["desktop"] == current["desktop"]
    trace = read(OLD / "results/linux/x11/x11.json")
    assert second["original"] == trace["original"]
    assert second["frames"].keys() == trace["frames"].keys()
    assert second["frames"] == {name: digest(repeat / name) for name in trace["frames"]}
    assert (
        second["report"]
        == digest(repeat / "informe.txt")
        == digest(repeat / "rueda.txt")
    )
    assert second["manual"] == digest(repeat / "manual.txt")
    assert second["updated"] == digest(repeat / "actualizar.txt")
    base, calibrated, refreshed = [
        read(repeat / (key + ".txt")) for key in ("informe", "manual", "actualizar")
    ]
    start = base["summary"]["measured_at"]
    end = refreshed["summary"]["measured_at"]
    assert start == calibrated["summary"]["measured_at"] < end
    assert base["summary"]["pixel_pitch_um"] is None
    assert calibrated["summary"]["pixel_pitch_um"] == 4.1
    assert {**calibrated["summary"], "measured_at": end} == refreshed["summary"]
    assert calibrated["curves"] == refreshed["curves"]
    old, updated, cleared = second["sidecar"]
    assert old != updated == cleared
    print(
        "Ubuntu · El paquete conserva el informe al pasar la rueda y admite el cambio manual a 4,1 µm en X11."
    )


def paired(folder, before, after):
    visual = read(folder / "visual.json")
    history = read(OLD / "results" / folder.name / "visual.json")
    pairs = read(folder / "parejas.json")
    assert pairs.keys() == {"1800x1020", "1440x900", "1366x768", "1280x700"}
    previous = current = 0
    for size, entry in pairs.items():
        assert (
            entry["before"] == before
            and entry["after"] == after
            and not entry["reverse"]
        )
        assert entry["requested"] == size
        key = entry["actual"]
        shot = visual[key]
        assert entry["beta"] == shot["python"] and entry["native"] == shot["native"]
        assert entry["differences"] == shot["differences"]
        for label, delta, names in (
            ("previous", "old_differences", RAW_CONTROLS),
            ("native", "differences", RAW_CONTROLS),
        ):
            data = entry[label]
            assert data.keys() == entry["beta"].keys()
            diff = {k: [v, data[k]] for k, v in entry["beta"].items() if data[k] != v}
            assert diff.keys() == names and diff == entry[delta]
        prefixes = ("",) if key == size else ("", "compact/")
        assert entry["frames"].keys() == {
            f"{p}native{i}.png" for p in prefixes for i in range(8)
        }
        for name, s in entry["frames"].items():
            assert len(s["before"]) == len(s["after"]) == 64
            assert (s["pixels"] > 0) == bool(s["bounds"]) == (s["before"] != s["after"])
            if name.endswith(("native0.png", "native2.png")):
                assert not s["pixels"]
        initial = history[key]["windows"]["7"]["different_pixels"]
        actual = shot["windows"]["7"]["different_pixels"]
        assert actual > 0 and initial > 0
        assert entry["previous"] == entry["native"]
        # Changes in the wrapping of the paths must be identical in both
        # applications. Compare all four coordinates in both runs.
        offsets = []
        for original, recent in (("native", "previous"), ("python", "beta")):
            old = history[key][original]
            now = entry[recent]
            assert old.keys() == now.keys()
            offset = {
                k: [b - a for a, b in zip(old[k], now[k], strict=True)]
                for k in old
                if old[k] != now[k]
            }
            assert offset.keys() <= {
                "dir_tree",
                "session_root_path",
                "recent_sessions_combo",
                "session_dir_exports",
                "session_name_edit",
                "session_capture_edit",
            }
            assert all(
                dx == dw == 0 and (dy + dh == 0 if k == "dir_tree" else dh == 0)
                for k, (dx, dy, dw, dh) in offset.items()
            )
            offsets.append(offset)
        assert offsets[0] == offsets[1]
        for name, rect in entry["native"].items():
            if name not in RAW_CONTROLS:
                assert rect == entry["previous"][name]
            else:
                assert rect[1::2] == entry["beta"][name][1::2]
                assert rect[0] + rect[2] <= int(key.split("x")[0])
                if name == "path_recipe":
                    assert rect[0] == entry["beta"][name][0]
        previous += initial
        current += actual
    print(
        folder.name,
        "· RAW, píxeles distintos frente a la beta en ejecuciones independientes. Histórico",
        previous,
        "y actual",
        f"{current}. Coinciden 88 de 100 posiciones en ambas revisiones.",
    )


def design(folder):

    scenes = read(folder / "visual.json")
    old = read(OLD / "results" / folder.name / "visual.json")
    zones = read(folder / "zonas.json")
    assert old.keys() == scenes.keys() == zones.keys() and len(scenes) == 4
    for size, scene in scenes.items():
        assert (
            scene["requested"] == size
            and len(scene["native"]) == len(scene["python"]) == 25
        )
        assert (
            scene["native"].keys()
            == scene["python"].keys()
            == old[size]["native"].keys()
        )
        assert set(scene["differences"]) == RAW_CONTROLS
        assert scene["differences"] == old[size]["differences"]
        assert {
            k for k in scene["native"] if scene["native"][k] != scene["python"][k]
        } == set(scene["differences"])
        for key in scene["differences"]:
            assert scene["differences"][key] == [
                scene["python"][key],
                scene["native"][key],
            ]
            assert scene["native"][key][1::2] == scene["python"][key][1::2]
        assert scene["native"]["dir_tree"] == scene["python"]["dir_tree"]
        assert scene["rgb"] == old[size]["rgb"]
        for v in scene["rgb"].values():
            assert v["different"] == 0 and v["python_sha256"] == v["native_sha256"]
        cases = scene["windows"]
        assert len(cases) == 12 and cases.keys() == zones[size].keys()
        assert {k for k, v in cases.items() if not v["different_pixels"]} == {"0", "2"}
        for tag, shot in cases.items():
            assert shot["size"] == [int(x) for x in size.split("x")]
            assert zones[size][tag]["count"] == shot["different_pixels"]
            assert zones[size][tag]["viewer"] == 0
        report = scene["lab"]
        assert (
            report["actions"] and report["decode"] and report["after_reference_refresh"]
        )
        lab.lab_differences(report)
        assert report["visual"].keys() == old[size]["lab"]["visual"].keys()
        assert (
            report["differences"] == old[size]["lab"]["differences"]
            and len(report["differences"]) == 17
        )
    lab.verify_zoom(folder)
    print(
        folder.name,
        "· 8 de 48 ventanas completas idénticas.",
    )


def frames():
    for system, label, base in (
        ("windows", "Windows", ""),
        ("linux", "Ubuntu", "ubuntu/"),
    ):
        for size, shot in read(HERE / "results" / system / "visual.json").items():
            for key, pair in shot["windows"].items():
                yield (
                    label + " · Escritorio",
                    size,
                    key,
                    base + system + "/" + size + "/{}-" + key + ".png",
                    pair["python_sha256"],
                    pair["rust_sha256"],
                    pair["different_pixels"],
                )


def validate(system, hashes, packages):
    folder = HERE / "results" / system
    old = OLD / "results" / system
    win = system == "windows"
    filename = "probraw-ui" + (".exe" if win else "")
    payload, ancestor = [manifest(d / "payload.sha256") for d in (folder, old)]
    assert ancestor.keys() == payload.keys() and {
        k for k in ancestor if ancestor[k] != payload[k]
    } == {filename}
    assert check(system, payload) == {
        **{k: [21, 13] for k in MANUALS},
        "LEEME.md": [2, 0],
    }
    records = read(folder / "packages.json")
    assert records.keys() == pkg.PACKAGES[system].keys()
    previous = next(iter(read(old / "packages.json").values()))["run"]
    current = {
        **previous,
        "manifest": digest(folder / "payload.sha256"),
        "desktop": payload[filename],
        "cli": payload["probraw" + (".exe" if win else "")],
    }
    assert len(payload) == current["files"] == (695 if win else 221)
    for kind, name in pkg.PACKAGES[system].items():
        assert records[kind] == {"sha256": hashes[name], "run": current}
        if packages and kind != "deb":
            pkg.prior.archive(RELEASE / name, payload)
    if win:
        from diseno.instalador import inspect

        installers = read(folder / "instalador.json")
        built = installers["original"]
        assert (
            built["installer"] == hashes[pkg.SETUP] and built["zip"] == hashes[pkg.WIN]
        )
        assert (
            built["files"] == len(payload) + 1
            and built["manifest"] == current["manifest"]
        )
        assert built["installer"] != installers["second"]["installer"]
        assert {**installers["second"], "installer": built["installer"]} == built
        if packages:
            assert (
                inspect(
                    RELEASE / pkg.WIN, RELEASE / pkg.SETUP, folder / "payload.sha256"
                )
                == built
            )
        print(
            "Windows · Bloque de datos del instalador reproducido desde el ZIP.",
            built["bytes"],
            "bytes.",
        )
    if not win:
        files = {**payload, "SHA256SUMS": current["manifest"]}
        if packages:
            pkg.debian(RELEASE / pkg.DEB, files, folder / "control")
        last.install(
            folder, records["deb"], RELEASE / pkg.DEB if packages else None, files
        )
    lines = read(folder / "autonomia.json")
    assert lines == read(old / "autonomia.json")
    assert (
        current["cli"] == previous["cli"] and current["desktop"] != previous["desktop"]
    )
    assert "Native matches: 40/40 (20 successful, 20 expected errors)" in lines
    assert sum("all 4 files matched byte for byte" in line for line in lines) == 8
    assert sum("exact saved session" in line for line in lines) == 6
    assert (
        f"Standalone checks passed with {5 if win else 8} pinned libraries and 23 command switches"
        in lines
    )
    ui = read(folder / "escritorio.json")
    past = read(old / "escritorio.json")
    assert ui["nef"] == past["nef"] and ui["clippy"] and len(ui["nef"]) == 2
    assert set(ui["normal"]) == set(past["normal"]) | {
        "editor::qa::tests::comparison_errors_show_the_message_and_leave_reports_alone",
        "editor::qa::tests::no_ranking_without_validation_means",
        "editor::qa::tests::summary_keeps_input_order_for_ties_and_sorts_statuses",
    }
    assert set(ui["normal"]).isdisjoint(ui["nef"])
    assert len(set(ui["normal"])) == len(ui["normal"]) == (148 if win else 150)
    if not win:
        last_release.keyboard(folder)
        desktop_x11(folder, current, "x11")
    design(folder)
    paired(folder, previous["desktop"], current["desktop"])
    changes = pruebas.verify(folder, old, previous, current, payload)
    ancestor_cli = next(
        iter(read(anterior.OLD / "results" / system / "packages.json").values())
    )["run"]
    print("Ensayos de la consola idéntica de la revisión anterior.")
    direct, scenarios = contratos.cli(
        teclado.OLD / "results" / system, ancestor_cli, previous
    )
    historical = next(
        iter(read(mtf.HERE / "results" / system / "packages.json").values())
    )["run"]["cli"]
    print("Resultados históricos de las revisiones anteriores.")
    older = parent.HERE / "results" / system
    oldcli = read(older / "reperfilado.json")["previous"]
    parent.controlled(older)
    return (
        history.earlier.direct(older),
        prior.balances(older, oldcli, historical),
        parent.profiling(older, oldcli, historical),
        parent.independent(older, historical),
        sensor.sensor(
            layout.OLD / "results" / system,
            historical,
            manifest(mtf.HERE / "results" / system / "payload.sha256"),
        ),
        changes,
        direct,
        scenarios,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packages", action="store_true")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    sources()
    pruebas.recordings()
    prior.check_sessions()
    assert read(mtf.OLD / "results/navegador.json") == {
        "cases": [
            {"width": w, "height": h, "changes": 32, "details": 96, "fit": 96}
            for w, h in [(1440, 900), (390, 844)]
        ],
        "errors": [],
    }
    hashes = manifest(HERE / "paquetes.sha256")
    previous = manifest(OLD / "paquetes.sha256")
    assert read(teclado.OLD / "results/navegador.json") == {
        "cases": [
            {"width": w, "height": h, "changes": 28, "real": 84, "fit": 84}
            for w, h in [(1440, 900), (390, 844)]
        ],
        "errors": [],
    }
    assert read(HERE / "results/navegador.json") == {
        "cases": [
            {"width": w, "height": h, "fit": 96, "real": 96, "exact": 16}
            for w, h in ((1440, 900), (390, 844))
        ],
        "errors": [],
    }
    panel_diff = panel.verify(RELEASE / panel.HTML if args.packages else None)
    assert set(hashes) == set(previous) and len(hashes) == 10
    assert {k for k in previous if previous[k] != hashes[k]} == {
        pkg.WIN,
        pkg.LINUX,
        pkg.DEB,
        pkg.SETUP,
        lab.HTML,
    }
    if args.packages:
        pkg.prior.receipts(RELEASE, hashes)
    differences = [validate(s, hashes, args.packages) for s in ("windows", "linux")]
    assert [v[:3] for v in differences] == [(5, 15, 21), (4, 15, 20)]
    assert [v[-2:] for v in differences] == [(5, 19), (4, 17)]
    measurement_differences = medidas.content(OLD / "results")
    assert measurement_differences == 146
    assert [v[-3] for v in differences] == [1, 1]
    linears = {
        case["current"]["linear"]
        for system in ("windows", "linux")
        for case in read(teclado.OLD / "results" / system / "perfiles.json")[
            "cases"
        ].values()
    }
    assert len(linears) == 1
    print("Antecedente documentado de la revisión de rutas.")
    drift = last_release.systems()
    drift += parent.cross() + sensor.platforms()
    rows = list(frames())
    assert len(rows) == 96 and sum(not r[-1] for r in rows) == 16
    if args.packages:
        galeria.verify(RELEASE / galeria.HTML)
        lab.viewer.check(RELEASE / lab.HTML, rows)
        lab.check_gallery(RELEASE / lab.HTML, HERE / "results")
        lab.galeria.render(RELEASE / lab.galeria.GALLERY)
        lab.pantallas.HERE = prior.prior.prior.OLD
        lab.pantallas.render(RELEASE / lab.pantallas.HTML)
    if args.strict and (
        panel_diff
        or measurement_differences
        or drift
        or any(n for pair in differences for n in pair)
        or any(row[-1] for row in rows)
    ):
        print(
            "Pendientes de revisión el acceso al informe QA, el uso de Fin en Ubuntu, la huella de los análisis, la geometría de RAW, los métodos y perfiles de la distribución, la protección de archivos, las recetas con valores no finitos, los informes, la política de rendimiento, las diferencias de color, las sesiones, la medición y el diseño en Windows y Ubuntu."
        )
        return 1
    return 0


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O.")
    raise SystemExit(main())
