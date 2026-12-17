"""Comprueba el cálculo del paso de píxel, las medidas de nitidez y las diferencias con la beta."""

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
OLD = RUST / "reperfilado"
sys.path[:0] = [str(HERE), str(RUST), str(RUST.parent)]
from manual_nativo.documentos import MANUALS, check
from reperfilado import comprobar as parent

last_release = parent.last_release

earlier = last_release.earlier

prior = earlier.prior
last, lab, pkg, history = prior.last, prior.lab, prior.pkg, prior.history
read, digest, manifest, EMPTY = prior.read, prior.digest, prior.manifest, prior.EMPTY
RELEASE = RUST / "target/sensor-9pgfpyv4"


def sources():
    for folder in (
        HERE,
        OLD,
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
        == "72131d01b42c85d64571a1831f03fc9c7a84356abbd4c9ea40abb53398dcf847"
    )
    old, now = read(OLD / "sources.json"), read(HERE / "sources.json")
    assert len(now) == 942 and now.keys() == old.keys() | {
        "rust/reperfilado/SHA256SUMS",
        "rust/desktop/src/editor/pitch.rs",
    }
    assert {k for k in old if old[k] != now[k]} == {
        "rust/README.md",
        "rust/HANDOFF.md",
        "rust/desktop/src/editor.rs",
        "rust/desktop/src/main.rs",
        "rust/desktop/src/gamut.rs",
        "rust/desktop/src/mtf_tools.inc",
        "rust/desktop/src/widgets.cpp",
        "rust/desktop/src/panels.h",
    }
    pkg.prior.receipts(RUST.parent, now)


def camera(folder, data):
    doc = read(folder / "camara.json")
    assert doc["cli"] == data["cli"] and doc["size"] == 53979691
    assert (
        doc["source"]
        == "6fcf5d4079368f7a2ac1c4c9b7638b524bcfe83c8209a2a91d3afed5d12e8cc7"
    )
    assert set(doc["series"]) == {"python", "old", "rust"}
    estimated = round(1000 * math.hypot(36, 24) / math.hypot(8288, 5520), 3)
    assert estimated == 4.345
    for kind, record in doc["series"].items():
        assert record["probe"] == data["series"][kind]["probe"]
        states = record["states"]
        assert states.keys() == {"original", "real", "manual", "otro"}
        for key, state in states.items():
            assert len(state["capture"]) == 64 and not state["messages"]
            assert state["source"] == ("Borde.tiff" if key == "otro" else "Sensor.NEF")
            expected = (0, "")
            if key == "manual" or (key == "otro" and kind == "python"):
                expected = (6, "manual_pixel_pitch")
            elif key in ("original", "real") and kind != "old":
                expected = (estimated, "35mm_equivalent")
                assert state["scale"] == doc["series"]["python"]["states"][key]["scale"]
            assert (state["value"], state["origin"]) == expected
    print(
        folder.name,
        "· NEF. 4,345 µm. La beta mantiene 6 µm en el TIFF siguiente y Rust deja la escala vacía.",
    )


def sensor(folder, cli, payload):
    data = read(folder / "sensor.json")
    assert data["cli"] == cli and len(data["exiftool"]) == 64
    camera(folder, data)
    if folder.name == "windows":
        assert data["exiftool"] == payload["tools/exiftool/exiftool.exe"]
    series = data["series"]
    assert set(series) == {"old", "python", "rust", "race"}
    old, beta, app, race = [series[k] for k in ("old", "python", "rust", "race")]
    assert beta["probe"] is None and app["probe"] == race["probe"] != old["probe"]
    for row in series.values():
        assert row["source"] == app["source"] and len(set(row["source"].values())) == 6
        assert all(len(v["capture"]) == 64 for v in row["states"].values())
        if row is not beta:
            assert all(v["fullLabel"] for v in row["states"].values())
    states = app["states"]
    assert (
        len(states) == 19
        and states.keys() == beta["states"].keys() == old["states"].keys()
    )
    for key, actual in states.items():
        expected = beta["states"][key]
        differences = {"slider", "pitch", "capture", "fullLabel"}
        if key in ("vaciar", "sinEscala"):
            assert (
                expected["scale"]
                == old["states"][key]["scale"]
                == "Pitch: pendiente de metadatos"
            )
            assert actual["scale"] == "Pitch: sin dato (solo ciclos/píxel)"
            differences.add("scale")
        assert {k for k, v in actual.items() if v != expected.get(k)} == differences
        assert expected.keys() | {"fullLabel"} == actual.keys()
    assert len(states["medir"]["metrics"]) == 20
    focal = "focal_plane_resolution"
    manual = "manual_pixel_pitch"
    for key, pitch, origin in [
        ("pulgadas", 5, focal),
        ("otro", 5, "35mm_equivalent"),
        ("cm", 4, focal),
        ("mm", 8, focal),
        ("unicode", 4.5, focal),
        ("vacio", 0, ""),
        ("manual", 4, manual),
        ("restaurar", 4, manual),
    ]:
        v = states[key]
        assert (v["value"], v["origin"]) == (pitch, origin)
        if origin not in (manual, ""):
            assert old["states"][key]["value"] == 0
    mm = "manual_sensor_size"
    assert {k: (v["value"], v["origin"]) for k, v in race["states"].items()} == {
        "ignorar": (7.25, manual),
        "cambiar": (0, ""),
        "ancho": (5, mm),
        "alto": (5, mm),
        "borrarX": (5, mm),
        "borrarY": (0, ""),
        "otra": (4.5, focal),
        "interrumpir": (5, focal),
        "esperar": (4, focal),
        "consulta": (4, focal),
        "vaciar": (0, ""),
        "sinEscala": (0, ""),
        "reponer": (4, manual),
    }
    for key in ("borrarY", "vaciar", "sinEscala"):
        assert race["states"][key]["scale"] == "Pitch: sin dato (solo ciclos/píxel)"
    empty = race["files"]["sinEscala"]["summary"]
    assert empty["pixel_pitch_um"] is None and empty["pixel_pitch_source"] is None
    for key, value in empty.items():
        if key.endswith("_lp_per_mm"):
            assert value is None
        elif not key.startswith("pixel_pitch_"):
            assert value == race["files"]["consulta"]["summary"][key]
    assert race["states"]["cambiar"]["source"] == states["vacio"]["source"]
    assert old["files"]["copia"]["summary"]["mtf50_lp_per_mm"] is None
    assert (
        beta["files"].keys()
        == app["files"].keys()
        == {"copia", "ajustada", "guardada", "sidecar", "sinEscala", "csv"}
    )
    for k, item in app["files"].items():
        control = beta["files"][k]
        assert (
            item["direct"] != control["direct"]
            and item["diagnostic"] == control["diagnostic"]
        )
        if k == "csv":
            assert control["records"] == item["records"] == 1613 and item["blanks"] == 0
            assert control["blanks"] == (1613 if folder.name == "windows" else 0)
        else:
            assert item == {**control, "direct": item["direct"]}
    for sample, key, step, kind in [
        (app, "copia", 5, focal),
        (app, "ajustada", 4, manual),
        (app, "guardada", 4, manual),
        (app, "sidecar", 4, manual),
        (race, "consulta", 4, focal),
        (race, "sidecar", 4, focal),
    ]:
        entry = sample["files"][key]
        v = entry["summary"]
        assert v["roi"] == [190, 110, 99, 99]
        assert v["pixel_pitch_um"] == step and v["pixel_pitch_source"] == kind
        assert (
            v["nyquist_cycles_per_pixel"] == 0.5
            and v["nyquist_lp_per_mm"] == 500 / step
        )
        assert v["mtf50"] == 0.07657281294958429
        for label in ("mtf50", "mtf50p", "mtf30", "mtf10"):
            # Cálculo independiente de las unidades. La comparación de motores arriba es exacta.
            assert math.isclose(
                v[label + "_lp_per_mm"], v[label] * 1000 / step, rel_tol=1e-15
            )
        if key == "sidecar":
            assert entry["source"] == (
                "Borde.tiff" if sample is app else "Detalle.tiff"
            )
            assert entry["source_sha256"] is None
            clip = sample["files"]["guardada" if sample is app else "consulta"]
            assert clip["summary"] == v and clip["curves"] == entry["curves"]
    assert app["files"]["ajustada"]["curves"] == app["files"]["guardada"]["curves"]
    assert (
        hashlib.sha256(json.dumps(data["curves"], sort_keys=True).encode()).hexdigest()
        == app["files"]["copia"]["curves"]
    )
    print(
        folder.name,
        "· Nitidez. 19 pasos, dos avisos corregidos, 13 controles adicionales, 6 archivos distintos en comparación directa.",
    )
    return len(app["files"])


def route_width(folder, desktop):
    from mandos.comprobar import PANELS

    paths = read(folder / "rutas.json")
    win = folder.name == "windows"
    assert paths.keys() == {"short", "thin", "wide", "long"}
    assert (
        paths["short"]["length"]
        < paths["thin"]["length"]
        == paths["wide"]["length"]
        < paths["long"]["length"]
    )
    shifts = (
        {"short": 48, "thin": 64, "wide": 80, "long": 112}
        if win
        else {"short": 0, "thin": 0, "wide": 28, "long": 42}
    )
    for name, path in paths.items():
        assert path["desktop"] == desktop
        assert path["sizes"].keys() == {"1280x700", "1366x768"}
        for size, sample in path["sizes"].items():
            session = not win and name == "thin"
            extra = {"dir_tree"} if shifts[name] else set()
            if session:
                extra = {
                    "recent_sessions_combo",
                    "session_name_edit",
                    "session_root_path",
                    "session_capture_edit",
                    "session_dir_exports",
                }
            a, b = sample["python"], sample["native"]
            assert len(a) == len(b) == 25 and a.keys() == b.keys()
            differences = {key: [a[key], b[key]] for key in a if a[key] != b[key]}
            assert (
                differences == sample["differences"]
                and differences.keys() == PANELS | extra
            )
            assert b["dir_tree"][1] - a["dir_tree"][1] == shifts[name]
            assert b["dir_tree"][3] - a["dir_tree"][3] == -shifts[name]
            w = 1401 if win and name == "long" else int(size.split("x")[0])
            h = 890 if win else 858
            assert sample["requested"] == f"{w}x{h}"
            assert bool(sample["windows"]["0"]["different_pixels"]) == session
    print(
        folder.name,
        "· Cuatro rutas y dos tamaños. Desplazamiento vertical del árbol en píxeles",
        shifts,
    )


def platforms():
    def leaves(v):
        if isinstance(v, list):
            for item in v:
                yield from leaves(item)
        elif isinstance(v, dict):
            for key in sorted(v):
                yield from leaves(v[key])
        else:
            yield v

    a, b = [read(HERE / "results" / k / "sensor.json") for k in ("windows", "linux")]
    left, right = [v["series"]["rust"] for v in (a, b)]
    assert left["source"] == right["source"]
    for key in ("copia", "ajustada", "guardada", "sidecar"):
        assert left["files"][key]["summary"] == right["files"][key]["summary"]
    diffs = {}
    for k, group in a["curves"].items():
        values = [
            abs(x - y)
            for x, y in zip(leaves(group), leaves(b["curves"][k]), strict=True)
            if x != y
        ]
        if values:
            diffs[k] = (len(values), max(values))
    assert diffs == {"mtf": (18, 2**-53), "mtf_extended": (60, 2**-53)}
    assert {k for k, v in a["post_nyquist"].items() if v != b["post_nyquist"][k]} == {
        "peak_modulation",
        "mean_modulation",
        "rms_modulation",
        "energy",
        "energy_ratio",
    }
    print(
        "Entre sistemas hay diferencias en las curvas MTF y en cinco campos posteriores a Nyquist.",
        diffs,
    )
    return len(diffs)


def paired(folder, before, after):
    pairs = read(folder / "parejas.json")
    visual = read(folder / "visual.json")
    assert pairs.keys() == {"1800x1020", "1440x900", "1366x768", "1280x700"}
    areas = read(folder / "areas.json")
    assert areas.keys() == pairs.keys()
    if folder.name == "linux":
        additional = read(folder / "sesion.json")
        assert additional.keys() == pairs.keys()
        session = {
            "recent_sessions_combo",
            "session_name_edit",
            "session_root_path",
            "session_capture_edit",
            "session_dir_exports",
        }
        for requested, demo in additional.items():
            assert demo["before"] == before and demo["after"] == after
            assert (
                demo["previous"] == demo["native"]
                and demo["actual"] == pairs[requested]["actual"]
            )
            difference = {
                k for k in demo["native"] if demo["beta"][k] != demo["native"][k]
            }
            extra = session if requested != demo["actual"] else set()
            assert (
                difference
                == demo["differences"].keys()
                == pairs[requested]["differences"].keys() | extra
            )
            assert demo["differences"] == demo["old_differences"]
            assert all(
                demo["differences"][k] == [demo["beta"][k], demo["native"][k]]
                for k in difference
            )
        print(
            "Ubuntu · Con la segunda ruta coinciden 15 de 25 controles en las dos ventanas pequeñas."
        )
    changed = strips = labels = 0
    for size, entry in pairs.items():
        shot = visual[entry["actual"]]
        assert entry["before"] == before and entry["after"] == after
        assert entry["requested"] == size
        assert (
            entry["beta"] == shot["python"]
            and entry["native"] == entry["previous"] == shot["native"]
        )
        assert entry["old_differences"] == entry["differences"] == shot["differences"]
        prefixes = ("",) if size == entry["actual"] else ("", "compact/")
        assert entry["frames"].keys() == {
            f"{p}native{i}.png" for p in prefixes for i in range(8)
        }
        assert entry["frames"].keys() == areas[size].keys()
        for file, s in entry["frames"].items():
            section = areas[size][file]
            assert (
                section["outside"] == 0
                and 0 <= section["status"] <= 801
                and section["pitch"] in (0, 739)
                and section["strip"] in (0, 5408)
            )
            assert sum(section.values()) == s["pixels"]
            strips += int(bool(section["strip"]))
            labels += int(bool(section["pitch"]))
            assert bool(s["pixels"]) == bool(s["bounds"]) == (s["before"] != s["after"])
            if not s["pixels"]:
                continue
            changed += 1
    assert (changed, strips, labels) == (
        (16, 3, 5) if folder.name == "windows" else (9, 1, 0)
    )
    print(
        folder.name,
        "· Se conservan las 25 posiciones de Rust por tamaño.",
        48 - changed,
        "de 48 capturas idénticas a la versión anterior.",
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
    added = {k for k in ui["normal"] if k.startswith("editor::pitch::tests::")}
    assert ui["clippy"] and len(added) == 6
    assert ui["nef"] == [
        "editor::profiles::tests::selected_raw_clipboard_preserves_target_measurements_and_source",
        "editor::transfer::tests::saved_raw_settings_keep_target_history_and_reject_a_changed_input",
    ]
    assert set(ui["normal"]).isdisjoint(ui["nef"])
    assert len(set(ui["normal"])) == len(ui["normal"]) == (140 if win else 142)
    assert set(ui["normal"]) == set(past["normal"]) | added
    if not win:
        last_release.keyboard(folder)
    route_width(folder, current["desktop"])
    parent.design(folder)
    paired(folder, previous["desktop"], current["desktop"])
    direct = sensor(folder, current["cli"], payload)
    print("Comprobación de los registros de la consola sin cambios.")
    oldcli = read(old / "reperfilado.json")["previous"]
    parent.controlled(old)
    return (
        history.earlier.direct(old),
        prior.balances(old, oldcli, current["cli"]),
        parent.profiling(old, oldcli, current["cli"]),
        parent.independent(old, current["cli"]),
        direct,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packages", action="store_true")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    sources()
    prior.check_sessions()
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
    drift += parent.cross() + platforms()
    rows = list(frames())
    assert len(rows) == 96 and sum(not r[-1] for r in rows) == 16
    if args.packages:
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
            "Pendientes de revisión la nitidez, las mediciones, los archivos anteriores, las rutas, los lotes, las muestras, los perfiles ICC, las diferencias de ProPhoto entre sistemas, las sesiones, las recetas, los informes, los mensajes, las salidas y el diseño en Windows y Ubuntu."
        )
        return 1
    return 0


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O.")
    raise SystemExit(main())
