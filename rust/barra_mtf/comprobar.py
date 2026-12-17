"""Verifica el panel de Nitidez, las mediciones y la distribución autónoma."""

import argparse
import sys
from itertools import product
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
OLD = RUST / "distribucion_ui"
sys.path[:0] = [str(RUST), str(RUST.parent)]
from distribucion_ui import comprobar as layout
from distribucion_ui import galeria
from mandos.comprobar import DETAIL, HEIGHTS, PANELS, WHEEL, WIDTHS, reached
from manual_nativo.documentos import MANUALS, check
from sensor import comprobar as sensor

parent = sensor.parent

last_release = parent.last_release

earlier = last_release.earlier

prior = earlier.prior
last, lab, pkg, history = prior.last, prior.lab, prior.pkg, prior.history
read, digest, manifest, EMPTY = prior.read, prior.digest, prior.manifest, prior.EMPTY
RELEASE = RUST / "target/barra-mtf-q2516rdi"


def sources():
    for folder in (
        HERE,
        OLD,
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
        == "012135ebeec72df1e0db4401ccab0cde3c221f9e2769537ecc784a20f97eb84c"
    )
    old, now = read(OLD / "sources.json"), read(HERE / "sources.json")
    assert len(now) == 944 and now.keys() == old.keys() | {
        "rust/distribucion_ui/SHA256SUMS"
    }
    assert {k for k in old if old[k] != now[k]} == {
        "rust/README.md",
        "rust/HANDOFF.md",
        "rust/desktop/src/layout.h",
        "rust/desktop/src/panels.h",
        "rust/desktop/src/editor/mtf.rs",
    }
    pkg.prior.receipts(RUST.parent, now)


RAW_CONTROLS = PANELS - DETAIL
LABELS = [
    "Seleccionar borde",
    "Actualizar",
    "Nitidez automática",
    "Ampliar",
    "Copiar datos",
    "Exportar CSV",
    "Limpiar",
]


def controls(folder, current, previous):
    win = folder.name == "windows"
    beta, now = [read(folder / (key + ".json")) for key in ("python", "rust")]
    assert (
        beta["chart"]
        == now["chart"]
        == digest(RUST.parent / "testdata/charts/synthetic_colorchecker.tiff")
    )
    assert set(map(int, now["sizes"])) == HEIGHTS
    assert set(map(int, now["raw"])) == set(map(int, beta["raw"])) == WIDTHS
    assert beta["raw"]["370"]["dim"][4] == (98 if win else 303)
    for d in now["raw"].values():
        assert d["dim"][4] == 0 and d["dim"][1] == d["dim"][2]
        assert (
            len(d["walk"]) == 32
            and d["last"]
            and all(reached(x) and x[-1] == 0 for x in d["walk"])
        )
    for d in now["sizes"].values():
        assert d["plot"] == 320 and not d["extra"] and d["last"]
        assert len(d["walk"]) == 28 and len(d["access"]) == 10
        assert all(map(reached, d["walk"] + d["access"]))
    for k, (initial, step) in WHEEL.items():
        for focus in (False, True):
            key = k + ("-focus" if focus else "-hover")
            a, b = beta["wheel"][key], now["wheel"][key]
            assert all(a[q] == b[q] for q in ("enabled", "hit", "focus", "delta"))
            assert b["enabled"] and b["accepted"] and b["focus"] == focus
            assert a["values"][0] != a["values"][1]
            assert b["values"] == [initial, step if focus else initial]
            assert b["edited"] == (focus and k not in ("pitch", "edge"))
            start, end, limit = b["scroll"]
            assert 0 <= end <= limit and end - start == (
                0 if focus else -b["delta"] // 2
            )
    probe = now["probe"]
    assert len(probe) == 64 and probe != current["desktop"]
    bar = read(folder / "anchos.json")
    wheel = [
        read(folder / f"rueda-{name}.json") for name in ("antes", "prototipo", "actual")
    ]
    for item in (now, bar, wheel[-1]):
        assert item["probe"] == probe and all(
            item[k] == current[k] for k in ("cli", "desktop")
        )
    assert wheel[0]["desktop"] == previous["desktop"]
    assert len({a["probe"] for a in wheel}) == len({a["desktop"] for a in wheel}) == 3
    names = {"Sensor ancho (mm)", "Sensor alto (mm)", "Tamaño de píxel (µm)"}
    for batch, expected in zip(wheel, [12, 15 if win else 18, 0], strict=True):
        assert batch["cli"] == current["cli"]
        rows = batch["series"]["1"]
        assert len(rows) == 84
        assert {(r["height"], r["name"], r["center"], r["focus"]) for r in rows} == set(
            product(
                [700, 768, 810, 858, 890, 930, 1020],
                names,
                [False, True],
                [False, True],
            )
        )
        assert all(r["hit"] and r["plot"] == 320 and r["before"] == 4 for r in rows)
        assert (
            sum(not r["focus"] and r["before"] != r["after"] for r in rows) == expected
        )
        assert all(
            r["after"] == (4 if r["center"] else 4.1) for r in rows if r["focus"]
        )
    assert bar["series"].keys() == {"1", "1.25", "1.5", "2"}
    for scale, rows in bar["series"].items():
        assert [r["width"] for r in rows] == [
            370,
            280,
            320,
            360,
            371,
            380,
            420,
            520,
            680,
            930,
            370,
        ]
        assert rows[0]["sha256"] == rows[-1]["sha256"]
        for i, r in enumerate(rows):
            w = r["width"]
            assert w == r["requested"] and r["scale"] == float(scale)
            assert r["back"] and r["kept"] and r["plot"] == 320 and r["height"] == 34
            assert (
                r["file"] == f"barra-{i}.png"
                and digest(folder / "anchos" / scale / r["file"]) == r["sha256"]
            )
            end = 0
            for name, button in zip(LABELS, r["buttons"], strict=True):
                assert name == button["name"] == button["accessible"] == button["tip"]
                assert all(button[k] for k in ("hit", "active", "visible", "focus"))
                x, y, width, height = button["box"]
                assert (
                    x >= end
                    and y == 0
                    and height == 34
                    and 0 < button["minimum"] <= width
                )
                end = x + width
                if w == 370:
                    assert width in (47, 48)
                if w == 930:
                    assert width >= button["full"]
            assert end <= w
    print(
        folder.name,
        "· 308 botones, 656 pasos de Tab y 84 gestos en los tres campos del sensor. Cambios sin foco de 12 a 0 en 42 gestos.",
    )
    return probe


def reports(folder, current, probe, payload):
    win = folder.name == "windows"
    libs = read(folder / "libraries.json")
    assert libs and all(payload["native/" + k] == v for k, v in libs.items())
    records = {}
    for name, n, hits in (
        ("mapeo", 5, 2),
        ("panel", 9, 0),
        ("medida", 26, 16),
        ("cambio", 9, 5),
        ("destino", 8, 5),
    ):
        case = records[name] = read(folder / "recorridos" / (name + ".json"))
        assert case["probe"] == probe and all(
            case[k] == current[k] for k in ("desktop", "cli")
        )
        assert case["python"]["originals"] == case["rust"]["originals"]
        assert len(case["plan"]) == n
        for side in ("python", "rust"):
            out = case[side]
            states = out["states"]
            assert out["changed"] == (
                ["Borde.tiff"] if side == "python" and name == "destino" else []
            )
            assert len(states) == n and states.keys() == {
                a["label"] for a in case["plan"]
            }
            assert sum(o["hits"] for o in states.values()) == hits
            assert all(
                [btn["text"] for btn in o["buttons"]] == LABELS for o in states.values()
            )
    result = read(folder / "informes.json")
    a, b = result["python"], result["rust"]
    assert len(a) == 13 and a.keys() == b.keys()
    for side, report in (("python", a), ("rust", b)):
        path = records["destino"][side]
        assert report["destino/aceptar"]["sha256"] == path["outputs"]["existe.csv"]
        assert report["destino/aceptar"]["csv"]
        assert (
            report["destino/rechazar"]["sha256"]
            == records["medida"][side]["outputs"]["existe.csv"]
        )
        original = report["destino/original"]
        assert original["csv"] == (side == "python")
        assert (original["sha256"] == path["originals"]["Borde.tiff"]) == (
            side == "rust"
        )
        assert report["medida/sincopia"]["bytes"] == 0
        assert report["cambio/antes"] == report["cambio/luego"]
        assert (report["cambio/antes"] == report["cambio/recuperar"]) == (
            side == "rust"
        )
        assert (
            report["cambio/antes"]["except_time"]
            == report["cambio/recuperar"]["except_time"]
        )
        assert report["medida/optima"]["mtf50"] > report["medida/copiar"]["mtf50"] > 0
    assert records["destino"]["rust"]["states"]["original"]["messages"][0][
        1
    ].startswith("El CSV no puede sustituir una imagen original.")
    assert records["cambio"]["rust"]["states"]["inmediata"]["messages"] == [
        ["Info", "No hay medición MTF para exportar."]
    ]
    assert records["cambio"]["rust"]["states"]["luego"]["messages"] == [
        ["Info", "No hay medición MTF para copiar."]
    ]
    assert not a["mapeo/copiar"]["bytes"] and b["mapeo/copiar"]["roi"] == [
        310,
        190,
        99,
        99,
    ]
    assert b["mapeo/copiar"]["mtf50"] == b["medida/copiar"]["mtf50"]
    for key in (
        "medida/copiar",
        "medida/editar",
        "medida/optima",
        "cambio/antes",
        "cambio/recuperar",
    ):
        assert (
            a[key]["sha256"] != b[key]["sha256"]
            and a[key]["except_time"] == b[key]["except_time"]
        )
        assert a[key]["curves"] == b[key]["curves"] and len(a[key]["curves"]) == 6
        assert a[key]["roi"] == b[key]["roi"] == [190, 110, 99, 99]
    for tag, copy, name in (
        ("exportar", "copiar", "ensayo.csv"),
        ("datos", "editar", "edición ñ.csv"),
    ):
        assert result[tag] == [[18, "summary", "measured_at"]]
        x, y = [r["csv/" + tag] for r in (a, b)]
        assert (
            x["sha256"] != y["sha256"]
            and x["except_time_and_cr"] == y["except_time_and_cr"]
        )
        assert x["extra_cr"] == (1613 if win else 0) and not y["extra_cr"]
        assert y["measured_at"] == b["medida/" + copy]["measured_at"]
        for side, item in (("python", x), ("rust", y)):
            assert item["count"] == item["crlf"] == 1613
            assert item["sha256"] == records["medida"][side]["outputs"][name]
    print(
        folder.name,
        "· 57 estados y 28 activaciones por aplicación. Dos CSV con 1613 registros. La beta sobrescribe el TIFF y cambia la fecha al reabrir.",
    )


def desktop_x11(folder, current):
    root = folder / "x11"
    trace = read(root / "x11.json")
    assert trace["desktop"] == current["desktop"]
    assert trace["frames"] == {
        name + ".png": digest(root / (name + ".png"))
        for name in ("antes", "copiar", "limpiar", "manual", "medir", "rueda", "vacio")
    }
    for version in ("ensayo4", "ensayo5", ""):
        p = root / version
        x, y = [read(p / (name + ".txt")) for name in ("informe", "rueda")]
        a, b = x["summary"], y["summary"]
        assert a["pixel_pitch_um"] is None and a["nyquist_lp_per_mm"] is None
        assert (a["measured_at"] == b["measured_at"]) == (version == "")
        if version == "ensayo4":
            assert b["pixel_pitch_um"] == 0.1 and b["nyquist_lp_per_mm"] == 5000
            assert x["curves"]["mtf"] != y["curves"]["mtf"]
        else:
            assert {**a, "measured_at": b["measured_at"]} == b and x["curves"] == y[
                "curves"
            ]
    assert trace["report"] == digest(root / "informe.txt") == digest(root / "rueda.txt")
    assert trace["manual"] == digest(root / "manual.txt") != trace["report"]
    manual = read(root / "manual.txt")["summary"]
    assert (
        manual["pixel_pitch_um"] == 4.1
        and abs(manual["nyquist_lp_per_mm"] - 500 / 4.1) < 1e-10
    )
    for k in ("roi", "measured_at", "mtf50", "source"):
        assert manual[k] == a[k]
    repeat = root / "repeticion"
    second = read(repeat / "x11.json")
    for k in ("original", "desktop"):
        assert second[k] == trace[k]
    assert second["frames"] == {
        name: digest(repeat / name) for name in [*trace["frames"], "actualizar.png"]
    }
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
            ("previous", "old_differences", PANELS),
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
        assert 0 < actual < initial
        previous += initial
        current += actual
    print(
        folder.name,
        "· Nitidez, píxeles diferentes en cuatro capturas de",
        previous,
        "a",
        f"{current}. Posiciones de controles coincidentes de 80 a 88 sobre 100.",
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
    assert ui == past and ui["clippy"] and len(ui["nef"]) == 2
    assert set(ui["normal"]).isdisjoint(ui["nef"])
    assert len(set(ui["normal"])) == len(ui["normal"]) == (140 if win else 142)
    if not win:
        last_release.keyboard(folder)
        desktop_x11(folder, current)
    design(folder)
    paired(folder, previous["desktop"], current["desktop"])
    probe = controls(folder, current, previous)
    reports(folder, current, probe, payload)
    print("Revisión de registros previos con la misma consola.")
    older = parent.HERE / "results" / system
    oldcli = read(older / "reperfilado.json")["previous"]
    parent.controlled(older)
    return (
        history.earlier.direct(older),
        prior.balances(older, oldcli, current["cli"]),
        parent.profiling(older, oldcli, current["cli"]),
        parent.independent(older, current["cli"]),
        sensor.sensor(layout.OLD / "results" / system, current["cli"], payload),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packages", action="store_true")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    sources()
    prior.check_sessions()
    assert read(OLD / "results/navegador.json") == {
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
            "Pendientes de revisión la fecha de medición, la rueda, la barra de nitidez, las mediciones, los archivos anteriores, las rutas, los lotes, las muestras, los perfiles ICC, las diferencias de ProPhoto entre sistemas, las sesiones, las recetas, los informes, los mensajes, las salidas y el diseño en Windows y Ubuntu."
        )
        return 1
    return 0


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O.")
    raise SystemExit(main())
