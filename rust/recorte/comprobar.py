"""Verifica el segundo recorte, el giro, el nivelado, el zoom, las muestras, la selección, las capturas y los paquetes."""

import argparse
import sys
from hashlib import sha256
from math import ceil, floor, isclose
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
OLD = RUST / "pixel_real"
RELEASE = RUST / "target/recorte-fd228owr"
sys.path[:0] = [str(RUST), str(RUST.parent)]
from archivo_visor import comprobar as visor
from marcadores_lab import comprobar as markers
from recorte import cobertura as dashboard
from recorte import comparar, contrastar

previous_run = visor.previous_run
RAW_CONTROLS = previous_run.RAW_CONTROLS

read, digest, manifest = previous_run.read, previous_run.digest, previous_run.manifest
pkg, lab, last = previous_run.pkg, previous_run.lab, previous_run.last
check, MANUALS = previous_run.check, previous_run.MANUALS


def sources():
    assert (
        digest(OLD / "SHA256SUMS")
        == "3e644499f5aa57cb3330568452eeff2145d9fa9807128f9519a230b37b8a522b"
    )
    for directory in (HERE, OLD):
        pkg.prior.receipts(directory, manifest(directory / "SHA256SUMS"))
    old, now = (read(d / "sources.json") for d in (OLD, HERE))
    assert len(now) == 956 and now.keys() == old.keys() | {"rust/pixel_real/SHA256SUMS"}
    assert {p for p in old if old[p] != now[p]} == {
        "rust/desktop/src/main.rs",
        "rust/desktop/src/widgets.cpp",
        "rust/desktop/src/edit_tools.inc",
        "rust/desktop/src/geometry.rs",
        "rust/README.md",
        "rust/HANDOFF.md",
    }
    pkg.prior.receipts(RUST.parent, now)


def check_x11(folder, level, reference, current):
    """Recalculate the black/white test independently from the saved screen."""
    y, x = np.indices((144, 256))
    bright = (x * 29 + y * 13 + x * y) % 31 >= 13
    bright[[0, -1], :] = True
    bright[:, [0, -1]] = True
    for key, expected in [("antesX", reference), ("realX", current)]:
        base = folder / key / str(level)
        report = read(base / "medida.json")
        scale = level / 100
        assert report["binary"] == expected["desktop"] and report["scale"] == scale
        assert (
            report["original"]
            == "79ea4f9b89973822e2190b84c626d683b6a36e1fe6bcf0b4dbe4476b108384d0"
        )
        screens = [("fit", "encaje.png"), ("actual", "real.png")]
        if key == "realX":
            screens.append(("lab", "armado.png"))
        for state, file in screens:
            snap = report[state]
            assert digest(base / file) == snap["png"]
            with Image.open(base / file) as screen:
                assert screen.size == (int(1440 * scale), int(900 * scale))
                patch = np.asarray(
                    screen.convert("RGB").crop(
                        tuple(round(i * scale) for i in (358, 224, 984, 588))
                    )
                )
            rows, cols = np.nonzero(patch[:, :, 0] > 185)
            pixels = patch[rows.min() : rows.max() + 1, cols.min() : cols.max() + 1]
            assert list(pixels.shape[:2]) == snap["shape"]
            assert sha256(pixels.tobytes()).hexdigest() == snap["rgb"]
            if key == "realX":
                assert snap["origin"] == [
                    int(cols.min()) + round(358 * scale),
                    int(rows.min()) + round(224 * scale),
                ]
            if state == "fit":
                assert snap["mismatches"] is None
                continue
            factor = scale if key == "antesX" else 1
            assert snap["shape"] == [144 * factor, 256 * factor]
            if factor == 1:
                assert snap["mismatches"] == 0
                assert np.array_equal(pixels[:, :, 0] > 150, bright)
            else:
                assert snap["mismatches"] is None

        if key == "realX":
            assert report["lab"]["rgb"] == report["actual"]["rgb"]
            assert report["lab"]["origin"] == report["actual"]["origin"]
            left, top = report["lab"]["origin"]
            control = read(folder / "realX/100/medida.json")["samples"]
            expected = [[51, 41], [98, 88], [143, 53], [219, 112]]
            for point, row, first in zip(
                expected, report["samples"], control, strict=True
            ):
                assert row["saved"] == row["expected"] == point
                assert row["device"] == [left + point[0], top + point[1]]
                assert row["matrix"] == "5x5" and row["count"] == 25
                for space in ("rgb", "lab"):
                    assert len(row[space]) == 3 and np.isfinite(row[space]).all()
                    assert row[space] == first[space]


def check_samples(scene, state):
    image = state["result"]
    width, height = image["port"]
    ox, oy = image["origin"]
    points = state["clicks"]
    assert len(points) == 16
    assert {tuple(p["device"]) for p in points} == {
        (width // 2 + i, height // 2 + j) for i in range(-2, 2) for j in range(-2, 2)
    }
    assert len({tuple(p["sample"]) for p in points}) == 16
    for p in points:
        x, y = p["device"]
        u, v = x - ox, y - oy
        cell = [image["image"][0] - 1 - v, u] if scene == "girar" else [u, v]
        assert p["mapped"] == p["sample"] == cell
        assert p["source"] == p["display"] and len(p["source"]) == 3


def check_pixels(states):
    measured = 0
    total = 0
    for name, state in states.items():
        assert ("original" in state) == state["dual"]
        for key in ["result", "original"] if state["dual"] else ["result"]:
            pane = state[key]
            assert isclose(pane["scale"] * pane["ratio"], pane["physical"])
            if not isclose(pane["physical"], 1):
                assert "pixels" not in pane
                continue
            assert state["zoom"] == "100%" and pane["different"] == 0
            size = pane["image"][::-1] if name == "girar" else pane["image"]
            assert all(isclose(a, b) for a, b in zip(pane["draw"], size, strict=True))
            frame = int(not state["dual"])
            area = 1
            for start, pos, n, m in zip(
                pane["origin"], pane["xy"], size, pane["port"], strict=True
            ):
                assert start in (floor(pos), ceil(pos))
                area *= max(0, min(m - frame, start + n) - max(start, frame))
            assert pane["pixels"] == area > 0
            measured += 1
            total += area
    assert measured == 36
    return total


def check_values(folder, previous, current):
    originals = None
    probes = set()
    pixels = 0
    for level, cells in zip((100, 125, 150, 175, 200), (16, 12, 9, 9, 9), strict=True):
        root = folder / "pixel"
        paths = [root / tag / str(level) for tag in ("beta", "anterior", "actual")]
        beta, old, now = [read(d / "resultado.json") for d in paths]
        originals = originals or beta["originals"]
        assert set(originals) == {"Carta.dng", "Mini.tiff", "Patrón.tiff"}
        for record, release in ((beta, None), (old, previous), (now, current)):
            assert record["originals"] == originals and record["percent"] == level
            states = record["states"]
            assert len(states) == (45 if release else 40)
            assert record["side"] == ("rust" if release else "python")
            assert states["real"]["zoom"] == "100%"
            assert isclose(
                states["real"]["result"]["physical"],
                1 if record is now else level / 100,
            )
            assert all(s["result"]["ratio"] == level / 100 for s in states.values())
            if release:
                assert (
                    record["desktop"] == release["desktop"]
                    and record["cli"] == release["cli"]
                )
                probes.add(record["probe"])
        before = old["states"]
        states = now["states"]
        assert before.keys() == states.keys() and beta["states"].keys() <= states.keys()
        assert len({tuple(p["sample"]) for p in before["real"]["clicks"]}) == cells
        for name in ["real", "girar"]:
            for d in paths[1:]:
                with Image.open(d / f"{name}-panel.png") as screen:
                    assert screen.size == (192, 144)
                    if d == paths[2] or level == 100:
                        with Image.open(d / f"{name}-source.png") as image:
                            assert image.size == screen.size
                            assert (
                                ImageChops.difference(
                                    image.convert("RGB"), screen.convert("RGB")
                                ).getbbox()
                                is None
                            )
        for name in ("real", "girar", "comparar_real", "compacta_real", "raw_real"):
            check_samples(name, states[name])
        for name in ("compacta", "compacta_real", "panel"):
            controls = states[name]["rawPanel"]
            assert len(controls) == 3 and all(
                c["visible"] and c["accessible"] for c in controls
            )
        crop = states["compacta_real"]["crop"]
        assert (
            crop["actual"]
            == crop["expected"]
            == before["compacta_real"]["crop"]["expected"]
            == [492, 332, 644, 397]
        )
        assert before["compacta_real"]["crop"]["actual"][-2:] == [180, 96]
        for name, zoom in [
            ("ampliar", 1.25),
            ("rueda_mas", 1.15),
            ("mini_reducir", 0.8),
            ("volver", 1),
            ("mini_ampliar", 1),
            ("rueda_menos", 1),
        ]:
            assert isclose(states[name]["result"]["physical"], zoom)
        pixels += check_pixels(states)
        if folder.name == "linux":
            check_x11(folder, level, previous, current)
    assert len(probes) == 2
    assert pixels == {"windows": 88_067_726, "linux": 88_725_288}[folder.name]
    print(
        folder.name,
        "· 180 vistas a 1:1,",
        pixels,
        "posiciones, 400 clics y 5 recortes correctos.",
    )
    return originals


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


def verify_keys(folder, keys):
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
            assert list(diff.getbbox()) == info["bounds"] == [122, 154, 1436, 874]
            # The shorter empty caption is included in the full count.
            # Require every changed pixel in the centre to be in this label.
            areas = (
                (0, 285, (122, 176, 276, 210)),
                (285, 1066, (643, 158, 710, 169)),
                (1066, 1440, (0, 154, 370, 874)),
            )
            counts = []
            for x0, x1, bounds in areas:
                region = diff.crop((x0, 0, x1, 900))
                assert region.getbbox() == bounds
                r, g, b = region.split()
                counts.append(
                    sum(ImageChops.lighter(r, ImageChops.lighter(g, b)).histogram()[1:])
                )
            assert sum(counts) == info["pixels"] and counts[:2] == [2432, 351]
            assert counts[2] == {"deb1": 149729, "deb2": 149727}[folder.name]
            assert diff.crop((285, 180, 1066, 900)).getbbox() is None
        else:
            assert (
                info["pixels"] == 0
                and info["bounds"] is None
                and diff.getbbox() is None
            )
    print(
        "Ubuntu · Ctrl+R abre el mismo diálogo en las tres pestañas. La captura de Ajustar difiere en el explorador, en el aviso de selección y en el panel derecho."
    )


def verify_deb(root, package, archive, files):
    reports = []
    for name in ("deb1", "deb2"):
        folder = root / name
        data = read(folder / "result.json")
        assert (
            data["package"] == package["sha256"] and data["exercise"] == package["run"]
        )
        assert data["installed"]["query"] == "install ok installed 0.4.4~rust1 amd64"
        tree = data["installed"]["files"]
        assert len(tree) == 236 and len(data["installed"]["icons"]) == 8
        assert {
            k.removeprefix("/opt/probraw/"): v
            for k, v in tree.items()
            if k.startswith("/opt/probraw/")
        } == files
        for exe in ("probraw", "probraw-ui"):
            assert tree["/usr/bin/" + exe] == files[exe]
        assert (
            data["user_before"]
            == read(last.OLD / "results/linux/deb1/result.json")["user_before"]
        )
        assert data["user_after"] == {
            **data["user_before"],
            "resultado.tiff": package["run"]["editor"]["resultado.tiff"],
        }
        phases = ["--install", "--install", "--remove", "--install", "--purge"]
        for i, (kind, row) in enumerate(zip(phases, data["actions"], strict=True)):
            assert row["operation"] == kind and row["exit"] == 0 and not row["stderr"]
            assert row["user"] == data["user_after" if i else "user_before"]
        assert data["absent_after_purge"]
        assert data["keyboard"]["desktop"] == package["run"]["desktop"]
        verify_keys(folder, data["keyboard"])
        reports.append(data)
    assert reports[0]["installed"] == reports[1]["installed"]
    if archive:
        assert last.installed_files(archive) == tree
        last.modes(archive, files)
    print(
        "Ubuntu · Dos ciclos completos de dpkg con 236 archivos y enlaces en cada instalación. Se conserva la discrepancia de Ctrl+R."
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
        verify_deb(
            folder, records["deb"], RELEASE / pkg.DEB if packages else None, files
        )
    lines = read(folder / "autonomia.json")
    baseline = read(old / "autonomia.json")
    assert lines == baseline
    assert (
        len(lines) == 21
        and sum("all 4 files matched byte for byte" in s for s in lines) == 10
    )
    assert (
        "Inspector: 5 reports matched, including valid and mismatched TIFF, navigation and read-only inputs"
        in lines
    )
    assert (
        "DNG reference TIFF matched: f6dc2b5b87ce65ad4c1d69b2e27f94ba716d0321f70c2a3758ed85cf2d169746"
        in lines
    )
    assert (
        "NEF reference TIFF matched: 8fda6121e46938ee5b71f464db286d7260f9ab06f7c8254ddc8acffebcb2df5d"
        in lines
    )
    assert "Native matches: 40/40 (20 successful, 20 expected errors)" in lines
    tests = read(folder / "escritorio.json")
    past = read(old / "escritorio.json")
    assert tests["clippy"] and tests["nef"] == past["nef"] and len(tests["nef"]) == 2
    added = {
        "geometry::tests::four_clockwise_turns_restore_every_pixel_even_on_a_strip",
        "geometry::tests::non_right_angles_rotate_the_ramp_in_the_viewer_direction",
        "geometry::tests::pixel_boundaries_survive_sidecar_and_preview_scaling",
        "geometry::tests::quarter_turns_permute_the_cropped_rgb_triplets_without_borders",
    }
    assert set(tests["normal"]) == set(past["normal"]) | added
    assert len(set(tests["normal"])) == len(tests["normal"]) == (169 if win else 171)
    assert set(tests["normal"]).isdisjoint(tests["nef"])
    earliest = next(
        iter(read(RUST / "informes_qa/results" / system / "packages.json").values())
    )["run"]
    inputs = visor.selection(folder, earliest, current)
    if not win:
        visor.mouse(folder, earliest, current, inputs)
    markers.design(folder)
    previous_run.paired(folder, previous["desktop"], current["desktop"])
    # The DPI comparison predates both crop builds.
    reference = next(
        iter(
            read(RUST / "cola_interrumpida/results" / system / "packages.json").values()
        )
    )["run"]
    return inputs, check_values(folder, reference, current)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packages", action="store_true")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    sources()
    assert (HERE / "cobertura.html").read_text("utf8") == dashboard.render()
    assert (HERE / "comparar.html").read_text("utf8") == comparar.render()
    assert read(HERE / "results/visor.json") == {
        "results": [{"width": w, "count": 12, "pics": 72} for w in (1440, 390)],
        "errors": [],
    }
    hashes = manifest(HERE / "paquetes.sha256")
    previous = manifest(OLD / "paquetes.sha256")
    assert hashes.keys() == previous.keys() and len(previous) == 10
    assert {k for k in hashes if hashes[k] != previous[k]} == {
        pkg.WIN,
        pkg.LINUX,
        pkg.DEB,
        pkg.SETUP,
        lab.HTML,
    }
    if args.packages:
        pkg.prior.receipts(RELEASE, hashes)
    windows, linux = (
        validate(os, hashes, args.packages) for os in ("windows", "linux")
    )
    assert windows == linux
    contrastar.compare()
    rows = list(frames())
    assert len(rows) == 96 and sum(not r[-1] for r in rows) == 16
    assert read(HERE / "results/panel.json") == [
        {
            "width": w,
            "counts": {
                "win": "1137 de 1306 entradas",
                "linux": "1146 de 1306 entradas",
                "diff": "9 de 1306 entradas",
                "all": "1306 de 1306 entradas",
            },
            "overflow": 0,
        }
        for w in (1440, 390)
    ]
    assert read(HERE / "results/navegador.json") == {
        "cases": [
            {"width": w, "height": h, "fit": 96, "real": 96, "exact": 16}
            for w, h in ((1440, 900), (390, 844))
        ],
        "errors": [],
    }
    if args.packages:
        lab.viewer.check(RELEASE / lab.HTML, rows)
        lab.check_gallery(RELEASE / lab.HTML, HERE / "results")
    print("Integridad verificada. 16 de 96 capturas completas idénticas.")
    if args.strict:
        print(
            "Pendientes de revisión los TIFF de recorte y giro, el nivelado, la diferencia de color entre sistemas, el zoom 1:1 en pantallas ampliadas, el cuentagotas, el segundo recorte, los mensajes de lote, la compresión de la cola, las firmas y fechas, el restablecimiento de RAW, la ruta de la receta, los marcadores, las lecturas tras cambios rápidos, el retorno a TIFF, la selección de imágenes y las diferencias funcionales y visuales previas en Windows y Ubuntu."
        )
        return 1
    return 0


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O.")
    raise SystemExit(main())
