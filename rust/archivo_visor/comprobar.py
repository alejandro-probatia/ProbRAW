"""Contrasta selección, contenido mostrado, destino de edición y distribución."""

import argparse
import sys
from pathlib import Path

from PIL import Image, ImageChops

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
OLD = RUST / "informes_qa"
RELEASE = RUST / "target/archivo-visor-12tp76sh"
sys.path[:0] = [str(RUST), str(RUST.parent)]
from informes_qa import comprobar as previous_run

read, digest, manifest = previous_run.read, previous_run.digest, previous_run.manifest
pkg, lab, last = previous_run.pkg, previous_run.lab, previous_run.last
check, MANUALS = previous_run.check, previous_run.MANUALS


def sources():
    assert (
        digest(OLD / "SHA256SUMS")
        == "9646378e80053d469dde815dcab81b1de67e7c8af55259551d022d2583db3134"
    )
    for directory in (HERE, OLD):
        pkg.prior.receipts(directory, manifest(directory / "SHA256SUMS"))
    old, now = (read(d / "sources.json") for d in (OLD, HERE))
    assert len(now) == 950 and now.keys() == old.keys() | {
        "rust/informes_qa/SHA256SUMS"
    }
    assert {p for p in old if old[p] != now[p]} == {
        "rust/desktop/src/widgets.cpp",
        "rust/desktop/src/editor.rs",
        "rust/desktop/src/filmstrip.inc",
        "rust/desktop/src/tests.rs",
        "rust/README.md",
        "rust/HANDOFF.md",
    }
    pkg.prior.receipts(RUST.parent, now)


def selection(folder, previous, current):
    beta, before, after = (
        read(folder / (k + ".json")) for k in ("beta", "anterior", "actual")
    )
    assert beta["originals"] == before["originals"] == after["originals"]
    error, b, c, d = sorted(after["originals"])
    assert len(set(after["originals"].values())) == 4
    ref, old, states = (record["states"] for record in (beta, before, after))
    assert ref.keys() == old.keys() == states.keys() and len(states) == 28
    assert before["probe"] != after["probe"]
    for record, package, raw in (
        (before, previous, "A.dng"),
        (after, current, "B.dng"),
    ):
        assert (
            record["desktop"] == package["desktop"] and record["cli"] == package["cli"]
        )
        edit = record["edit"]
        assert edit["selected"] == "B.dng" and edit["active"] == edit["tip"] == raw
        assert edit["enabled"] and not edit["queue"] and edit["start"] == 0
        assert (
            edit["originals"].keys() == {"A.dng", "B.dng"}
            and len(set(edit["originals"].values())) == 2
        )
        name = raw + ".probraw.json"
        assert edit["automatic"] == name and edit["files"].keys() == {name}
        saved = edit["files"][name]
        assert saved["source"] == edit["originals"][raw]
        assert len(saved["document"]) == 64 and saved["sharpen"] == edit["value"] == 73
        assert edit["afterClear"] == edit["saveAfterClear"] == (raw == "A.dng")
    assert before["edit"]["originals"] == after["edit"]["originals"]
    assert after["edit"]["afterClearTitle"] == states["inicio"]["title"]
    assert before["edit"]["image"] != after["edit"]["image"]

    # La imagen válida se contrasta con la misma apertura aislada en las tres versiones.
    photos = {}
    for name, case in [(b, "primera"), (c, "recuperada"), (d, "otra")]:
        image = ref[case]["pixels"]
        assert image == old[case]["pixels"] == states[case]["pixels"]
        assert image["size"] == [360, 240]
        photos[name] = image
    assert len({v["rgb"] for v in photos.values()}) == 3
    for past in [ref, old]:
        assert past["restante"]["selected"] == [b]
        assert (
            past["restante"]["active"] == c and past["restante"]["pixels"] == photos[c]
        )
    assert states["doble"]["selected"] == [c, b]
    for case in ("primera_mala", "fallo", "larga_fallo"):
        assert (
            ref[case]["active"] == error and old[case]["tip"] == "$ROOT/Tomas/" + error
        )
        assert (
            states[case]["status"]
            == ref[case]["status"]
            == "Error de vista previa: " + error
        )
    assert {k for k in ref if states[k]["pixels"] != ref[k]["pixels"]} == {
        "anular",
        "detener",
        "ninguna",
        "restante",
    }
    assert {k for k in old if states[k]["pixels"] != old[k]["pixels"]} == {
        "ninguna",
        "restante",
    }
    desired = {}
    for photo, keys in [
        (b, "amplia corta estrecha fallo normal primera restante volver"),
        (
            c,
            "doble durante larga larga_estrecha larga_fallo larga_normal larga_volver rapida recuperada",
        ),
        (d, "distinta final otra"),
    ]:
        desired.update(dict.fromkeys(keys.split(), photo))
    empty = {
        "inicio",
        "inicio_corta",
        "inicio_amplia",
        "inicio_estrecha",
        "primera_mala",
        "ninguna",
        "anular",
        "detener",
    }
    assert len(desired) == 20 and states.keys() == empty | desired.keys()
    for key, s in states.items():
        assert not (s["queue"] or s["dialog"] or s["hasChoice"])
        assert (
            0 < s["textWidth"] <= s["rect"][2]
            and s["rect"][0] + s["rect"][2] <= s["bar"][0]
        )
        assert len(s["tools"]) == 14
        for control in ("action", "controls", "loaded", "save", "metadata"):
            assert s[control] == (key in desired)
        if key in empty:
            assert not (s["selected"] or s["active"] or s["tip"] or s.get("copy"))
            assert s["accessible"] == "Sin archivo seleccionado" and s["label"] in (
                s["accessible"],
                "Sin archivo",
                "—",
            )
            assert s["icc"].startswith("Imagen seleccionada: ninguna\n")
            assert s["title"] == "ProbRAW - Ajuste paramétrico RAW"
            assert s["pixels"] == photos.get(
                {"ninguna": b, "anular": d, "detener": c}.get(key)
            )
            continue
        photo = desired[key]
        assert s["active"] == s["row"] == photo and s["pixels"] == photos[photo]
        if key != "doble":
            assert s["selected"] == [photo]
        assert s["title"] == photo + "  ·  ProbRAW" and s["icc"].startswith(
            "Imagen seleccionada: " + photo + "\n"
        )
        assert s["tip"] == "$ROOT/Tomas/" + photo
        native = s["tip"].replace("/", "\\") if folder.name == "windows" else s["tip"]
        assert s["accessible"] == s["copy"] == native
        assert s["label"].endswith(
            "02"
            if key == "larga_estrecha"
            else "B ñ"
            if key == "estrecha"
            else "02.tiff"
            if photo == c
            else photo
        )
    for key in ("inicio", "inicio_amplia", "inicio_corta", "inicio_estrecha"):
        assert (
            states[key]["tools"] == old[key]["tools"]
            and states[key]["rect"] == old[key]["rect"]
        )
    for bar in (folder / "actual").glob("*-barra.png"):
        key = bar.name.removesuffix("-barra.png")
        assert digest(bar) == states[key]["screenshot"]
        with Image.open(bar) as im:
            assert list(im.size) == states[key]["bar"]
    mismatches = {key for key in ref if states[key]["active"] != ref[key]["active"]}
    assert mismatches == {
        "primera_mala",
        "fallo",
        "larga_fallo",
        "restante",
        "ninguna",
        "anular",
        "detener",
    }
    print(
        folder.name,
        "· 28 estados, 20 rutas comprobadas. Nitidez 73 solo en B. Difieren de la beta",
        len(mismatches),
        "selecciones.",
    )
    return after["edit"]["originals"]


def mouse(folder, previous, current, inputs):
    for key, expected, run in [
        ("anterior", "A.dng", previous),
        ("actual", "B.dng", current),
    ]:
        base = folder / ("x11-" + key)
        record = read(base / "x11.json")
        assert record["inputs"] == inputs and record["desktop"] == run["desktop"]
        assert record["copyB"] == (key == "actual")
        name = expected + ".probraw.json"
        assert record["files"].keys() == {name}
        doc = record["files"][name]
        assert doc["border"] == 5 and doc["original"] == inputs[expected]
        captures = record["captures"]
        areas = {}
        for scene, active in [
            ("inicial", "B.dng"),
            ("ambas", "A.dng"),
            ("restante", expected),
            ("borde", expected),
        ]:
            path = base / (scene + ".png")
            assert captures[scene] == {
                "image": digest(path),
                "title": active + "  ·  ProbRAW",
            }
            with Image.open(path) as im:
                areas[scene] = im.convert("RGB").crop((335, 205, 950, 590))
        for scene, active in [("inicial", "B.dng"), ("ambas", "A.dng")]:
            diff = ImageChops.difference(areas[scene], areas["restante"])
            assert (diff.getbbox() is None) == (expected == active)
    print("X11 · Ctrl+clic, copia de B y borde 5 solo en B en el paquete actual.")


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
            assert counts[2] in (149728, 149729)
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
    assert [s for s in lines if s in baseline] == baseline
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
    assert set(tests["normal"]) == set(past["normal"]) | {
        "editor::tests::failed_strip_load_restores_the_displayed_profile_and_does_not_write_the_session"
    }
    assert len(set(tests["normal"])) == len(tests["normal"]) == (149 if win else 151)
    assert set(tests["normal"]).isdisjoint(tests["nef"])
    inputs = selection(folder, previous, current)
    if not win:
        mouse(folder, previous, current, inputs)
    previous_run.design(folder)
    previous_run.paired(folder, previous["desktop"], current["desktop"])
    return inputs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packages", action="store_true")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    sources()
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
    rows = list(frames())
    assert len(rows) == 96 and sum(not r[-1] for r in rows) == 16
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
    if args.strict and any(r[-1] for r in rows):
        print(
            "Pendientes de revisión la selección de imágenes, la presentación de rutas, el tratamiento de errores y las diferencias funcionales y visuales previas en Windows y Ubuntu."
        )
        return 1
    return 0


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O.")
    raise SystemExit(main())
