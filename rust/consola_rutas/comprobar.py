"""Verifica la consola autónoma, el escritorio y los paquetes de ProbRAW."""

import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
OLD = RUST / "barra_mtf"
sys.path[:0] = [str(RUST), str(RUST.parent)]
from barra_mtf import comprobar as mtf
from consola_rutas import evidencia
from distribucion_ui import comprobar as layout
from distribucion_ui import galeria
from mandos.comprobar import DETAIL, PANELS
from manual_nativo.documentos import MANUALS, check
from sensor import comprobar as sensor

parent = sensor.parent

last_release = parent.last_release

earlier = last_release.earlier

prior = earlier.prior
last, lab, pkg, history = prior.last, prior.lab, prior.pkg, prior.history
read, digest, manifest, EMPTY = prior.read, prior.digest, prior.manifest, prior.EMPTY
RELEASE = RUST / "target/consola-rutas-ausekanw"


def sources():
    for folder in (
        HERE,
        OLD,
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
        == "9df8cb6feade136b44fb44b5c950ae44b0c4c8417a1939c4009308392925f6c2"
    )
    old, now = read(OLD / "sources.json"), read(HERE / "sources.json")
    assert len(now) == 945 and now.keys() == old.keys() | {"rust/barra_mtf/SHA256SUMS"}
    assert {k for k in old if old[k] != now[k]} == {
        "rust/README.md",
        "rust/HANDOFF.md",
        "rust/app/src/batch.rs",
        "rust/app/src/builder.rs",
        "rust/app/src/calibration.rs",
        "rust/app/src/cli.rs",
        "rust/app/src/develop.rs",
        "rust/app/src/diagnostics.rs",
        "rust/app/src/environment.rs",
        "rust/app/src/metadata.rs",
        "rust/app/src/performance.rs",
        "rust/app/src/roi.rs",
        "rust/app/src/samples.rs",
        "rust/app/src/usage.rs",
        "rust/app/src/usage/reports.rs",
        "rust/app/src/workflow.rs",
    }
    pkg.prior.receipts(RUST.parent, now)


RAW_CONTROLS = PANELS - DETAIL


def desktop_x11(folder, current):
    repeat = folder / "x11"
    second = read(repeat / "x11.json")
    assert second["desktop"] == current["desktop"]
    trace = read(OLD / "results/linux/x11/repeticion/x11.json")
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
        initial = history[key]["windows"]["6"]["different_pixels"]
        actual = shot["windows"]["6"]["different_pixels"]
        assert actual > 0 and initial > 0
        assert history[key]["native"] == entry["previous"] == entry["native"]
        previous += initial
        current += actual
    print(
        folder.name,
        "· Nitidez, píxeles diferentes en cuatro capturas de",
        previous,
        "a",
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
        assert {
            k for k in scene["native"] if scene["native"][k] != scene["python"][k]
        } == set(scene["differences"])
        for key in scene["differences"]:
            assert scene["differences"][key] == [
                scene["python"][key],
                scene["native"][key],
            ]
            assert scene["differences"][key] == old[size]["differences"][key]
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
    } == {filename, "probraw" + (".exe" if win else "")}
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
        current["cli"] != previous["cli"] and current["desktop"] != previous["desktop"]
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
    assert ui == past and ui["clippy"] and len(ui["nef"]) == 2
    assert set(ui["normal"]).isdisjoint(ui["nef"])
    assert len(set(ui["normal"])) == len(ui["normal"]) == (140 if win else 142)
    if not win:
        last_release.keyboard(folder)
        desktop_x11(folder, current)
    design(folder)
    paired(folder, previous["desktop"], current["desktop"])
    evidencia.regression(folder, current["cli"])
    evidencia.repetitions(folder, current["cli"])
    direct = evidencia.direct(folder)
    scenarios = evidencia.scenarios(folder, previous["cli"], current["cli"])
    print("Resultados históricos, obtenidos con la consola anterior.")
    older = parent.HERE / "results" / system
    oldcli = read(older / "reperfilado.json")["previous"]
    parent.controlled(older)
    return (
        history.earlier.direct(older),
        prior.balances(older, oldcli, previous["cli"]),
        parent.profiling(older, oldcli, previous["cli"]),
        parent.independent(older, previous["cli"]),
        sensor.sensor(layout.OLD / "results" / system, previous["cli"], ancestor),
        direct,
        scenarios,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packages", action="store_true")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    sources()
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
    assert set(hashes) == set(previous)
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
        drift
        or any(n for pair in differences for n in pair)
        or any(row[-1] for row in rows)
    ):
        print(
            "Pendientes de revisión la protección de archivos, las recetas con valores no finitos, los informes, la política de rendimiento, las diferencias de color, las sesiones, la medición y el diseño en Windows y Ubuntu."
        )
        return 1
    return 0


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O.")
    raise SystemExit(main())
