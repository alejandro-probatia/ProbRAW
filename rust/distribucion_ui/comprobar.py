"""Comprueba la sesión, las rutas, las capturas y los paquetes de escritorio."""

import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
OLD = RUST / "sensor"
sys.path[:0] = [str(RUST), str(RUST.parent)]
from distribucion_ui import galeria
from mandos.comprobar import PANELS
from manual_nativo.documentos import MANUALS, check
from sensor import comprobar as sensor

parent = sensor.parent

last_release = parent.last_release

earlier = last_release.earlier

prior = earlier.prior
last, lab, pkg, history = prior.last, prior.lab, prior.pkg, prior.history
read, digest, manifest, EMPTY = prior.read, prior.digest, prior.manifest, prior.EMPTY
RELEASE = RUST / "target/distribucion-ui-x83p18ky"


def sources():
    for folder in (
        HERE,
        OLD,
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
        == "ee941218baff98235034d9f8637457bde9ca154cae254956909fd94e1a4e14a6"
    )
    old, now = read(OLD / "sources.json"), read(HERE / "sources.json")
    assert len(now) == 943 and now.keys() == old.keys() | {"rust/sensor/SHA256SUMS"}
    assert {k for k in old if old[k] != now[k]} == {
        "rust/README.md",
        "rust/HANDOFF.md",
        "rust/desktop/src/layout.h",
        "rust/desktop/src/widgets.cpp",
    }
    pkg.prior.receipts(RUST.parent, now)


SESSION = {
    "recent_sessions_combo",
    "session_name_edit",
    "session_root_path",
    "session_capture_edit",
    "session_dir_exports",
}
SMALL = {"1366x768", "1280x700"}


def actions(folder, current):
    data = read(folder / "acciones.json")
    assert len(data["probe"]) == 64 and data["probe"] != current["desktop"]
    assert all(data[k] == current[k] for k in ("desktop", "cli"))
    assert data["series"].keys() == {"1", "1.25", "1.5", "2"}
    count = 0
    for series in data["series"].values():
        assert series["active"] and series["keyboard"]
        assert series["normal"] == series["restored"]
        for step in ("normal", "small", "restored"):
            form = series[step]
            assert form["summary"] >= form["required"] > 0
            assert form["active"] >= form["activeRequired"] > 0
            assert form["height"] == max(form["available"], form["minimum"])
            assert form["vertical"] == form["height"] - form["available"]
            assert (form["vertical"] > 0) == (step == "small")
            assert form["horizontal"] == 0
        rows = series["states"]
        assert [item["requested"] for item in rows] == [235, 282, 460, 282] * 4
        for item in rows:
            assert all(
                item[k] is True
                for k in (
                    "accessible",
                    "popup",
                    "cancel",
                    "action",
                    "focused",
                    "shortcut",
                    "suffix",
                    "text",
                    "tip",
                    "vertical",
                )
            )
            assert item["full"] != item["ellipsis"] and item["excess"] == 0
            assert min(item[k] for k in ("width", "height", "tree")) > 0
            count += int(item["ellipsis"])
    assert count == (60 if folder.name == "windows" else 16)
    print(
        folder.name,
        "· 64 copias por teclado, acción y menú, con cancelación. Rutas abreviadas en",
        count,
        "casos.",
    )


def menu_x11(folder, desktop):
    menu = folder / "menu"
    data = read(menu / "x11.json")
    assert data["exe"] == desktop
    assert data["cases"] == {
        kind: {
            "length": length,
            "mouse": True,
            "menu": True,
            "shortcut": True,
            "cancel": True,
        }
        for kind, length in (("corta", 60), ("larga", 141))
    }
    assert data["frames"] == {
        name: digest(menu / name)
        for name in (
            "corta-menu.png",
            "corta-path.png",
            "larga-menu.png",
            "larga-path.png",
        )
    }
    assert len(set(data["frames"].values())) == 4
    print(
        "Ubuntu · Menú de ruta en X11, ratón, teclado y cancelación con el binario del paquete."
    )


def compare(entry, shot, size, before, after, extra):
    assert (
        entry["before"] == before and entry["after"] == after and not entry["reverse"]
    )
    assert entry["requested"] == size and entry["actual"] == shot["requested"]
    assert entry["beta"] == shot["python"] and entry["native"] == shot["native"]
    assert len(entry["beta"]) == 25
    assert entry["differences"] == shot["differences"]
    for key, diff, names in (
        ("native", "differences", PANELS),
        ("previous", "old_differences", PANELS | extra),
    ):
        data = entry[key]
        assert data.keys() == entry["beta"].keys()
        observed = {k: [v, data[k]] for k, v in entry["beta"].items() if v != data[k]}
        assert observed.keys() == names and observed == entry[diff]
    assert entry["beta"]["dir_tree"] == entry["native"]["dir_tree"]
    prefixes = ("",) if size == entry["actual"] else ("", "compact/")
    assert entry["frames"].keys() == {
        f"{p}native{i}.png" for p in prefixes for i in range(8)
    }
    for file, s in entry["frames"].items():
        assert len(s["before"]) == len(s["after"]) == 64
        assert (s["pixels"] > 0) == bool(s["bounds"]) == (s["before"] != s["after"])
        if file.endswith("native2.png"):
            assert not s["pixels"]
    assert bool(entry["frames"]["native0.png"]["pixels"]) == (extra == SESSION)
    assert bool(entry["frames"]["native1.png"]["pixels"]) == ("dir_tree" in extra)


def paths(folder, before, after):
    win = folder.name == "windows"
    visual = read(folder / "visual.json")
    pairs = read(folder / "parejas.json")
    assert pairs.keys() == SMALL | {"1800x1020", "1440x900"}
    for size, entry in pairs.items():
        extra = {"dir_tree"} if win else SESSION if size in SMALL else set()
        compare(entry, visual[entry["actual"]], size, before, after, extra)
    records = read(folder / "rutas.json")
    assert records.keys() == {"short", "thin", "wide", "long"}
    lengths = {"short": 1, "thin": 36, "wide": 36, "long": 70}
    initial = final = trees = sessions = 0
    for name, record in records.items():
        assert record["length"] == (108 if win else 63) + lengths[name]
        assert record["desktop"] == after and record["sizes"].keys() == SMALL
        extra = (
            {"dir_tree"}
            if win or name in ("wide", "long")
            else SESSION
            if name == "thin"
            else set()
        )
        for size, shot in record["sizes"].items():
            pair = shot["comparison"]
            compare(pair, shot, size, before, after, extra)
            w = 1399 if win and name == "long" else int(size.split("x")[0])
            h = 890 if win else 858
            assert shot["requested"] == f"{w}x{h}"
            for key in ("windows", "prior"):
                windows = shot[key]
                assert windows.keys() == set("0123567")
                for frame in windows.values():
                    assert frame["size"] == [w, h] and frame["pixels"] == w * h
                    assert 0 <= frame["different_pixels"] <= w * h
            assert shot["windows"]["0"]["different_pixels"] == 0
            assert (
                0
                < shot["windows"]["1"]["different_pixels"]
                <= shot["prior"]["1"]["different_pixels"]
            )
            assert bool(shot["prior"]["0"]["different_pixels"]) == (extra == SESSION)
            initial += 25 - len(pair["old_differences"])
            final += 25 - len(pair["differences"])
            trees += int("dir_tree" not in pair["old_differences"])
            sessions += int(not shot["prior"]["0"]["different_pixels"])
    assert (initial, final, trees, sessions) == (
        (152, 160, 0, 8) if win else (146, 160, 4, 6)
    )
    print(
        folder.name,
        "· Posiciones coincidentes al cambiar de ruta,",
        initial,
        "antes y",
        final,
        "ahora sobre 200. Sesión idéntica en 8 de 8.",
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
        assert set(scene["differences"]) == PANELS
        assert {
            k for k in scene["native"] if scene["native"][k] != scene["python"][k]
        } == set(scene["differences"])
        for key in scene["differences"]:
            assert scene["differences"][key] == [
                scene["python"][key],
                scene["native"][key],
            ]
            if key in PANELS:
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
        menu_x11(folder, current["desktop"])
    design(folder)
    paths(folder, previous["desktop"], current["desktop"])
    actions(folder, current)
    print("Revisión de registros previos con la misma consola.")
    older = parent.HERE / "results" / system
    oldcli = read(older / "reperfilado.json")["previous"]
    parent.controlled(older)
    return (
        history.earlier.direct(older),
        prior.balances(older, oldcli, current["cli"]),
        parent.profiling(older, oldcli, current["cli"]),
        parent.independent(older, current["cli"]),
        sensor.sensor(old, current["cli"], payload),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packages", action="store_true")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    sources()
    prior.check_sessions()
    assert read(HERE / "results/navegador.json") == {
        "cases": [
            {"width": w, "height": h, "changes": 32, "details": 96, "fit": 96}
            for w, h in [(1440, 900), (390, 844)]
        ],
        "errors": [],
    }
    hashes = manifest(HERE / "paquetes.sha256")
    previous = manifest(OLD / "paquetes.sha256")
    assert set(hashes) == set(previous) | {galeria.HTML}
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
            "Pendientes de revisión la nitidez, las mediciones, los archivos anteriores, las rutas, los lotes, las muestras, los perfiles ICC, las diferencias de ProPhoto entre sistemas, las sesiones, las recetas, los informes, los mensajes, las salidas y el diseño en Windows y Ubuntu."
        )
        return 1
    return 0


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O.")
    raise SystemExit(main())
