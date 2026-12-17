"""Verifica el color del marcador, las mediciones, el visor y los paquetes."""

import argparse
import sys
from ctypes import c_float
from pathlib import Path

from PIL import Image, ImageChops

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
OLD = RUST / "archivo_visor"
RELEASE = RUST / "target/marcadores-lab-moweh6s6"
sys.path[:0] = [str(RUST), str(RUST.parent)]
from archivo_visor import comprobar as visor
from marcadores_lab import cobertura as dashboard

previous_run = visor.previous_run
RAW_CONTROLS = previous_run.RAW_CONTROLS

read, digest, manifest = previous_run.read, previous_run.digest, previous_run.manifest
pkg, lab, last = previous_run.pkg, previous_run.lab, previous_run.last
check, MANUALS = previous_run.check, previous_run.MANUALS


def sources():
    assert (
        digest(OLD / "SHA256SUMS")
        == "5ca7211a930e94f7aab6c39161f56534271dcf3887b02398b9b52bdcff6cc650"
    )
    for directory in (HERE, OLD):
        pkg.prior.receipts(directory, manifest(directory / "SHA256SUMS"))
    old, now = (read(d / "sources.json") for d in (OLD, HERE))
    assert len(now) == 951 and now.keys() == old.keys() | {
        "rust/archivo_visor/SHA256SUMS"
    }
    assert {p for p in old if old[p] != now[p]} == {
        "rust/desktop/src/editor/samples.rs",
        "rust/README.md",
        "rust/HANDOFF.md",
    }
    pkg.prior.receipts(RUST.parent, now)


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

        assert report["visual"].keys() == old[size]["lab"]["visual"].keys()
        assert (
            report["differences"][:16] + report["differences"][17:18]
            == old[size]["lab"]["differences"]
            and len(report["differences"]) == 19
            and report["differences"][16::2]
            == [
                [n, "samples", 1, "marker_manual", None, True]
                for n in ("edited", "refreshed")
            ]
        )
    lab.verify_zoom(folder)
    print(
        folder.name,
        "· 8 de 48 ventanas completas idénticas.",
    )


def check_values(folder, previous, current, payload):
    converted = read(folder / "conversion.json")
    win = folder.name == "windows"
    assert converted["cli"] == current["cli"] == previous["cli"]
    assert converted["libraw"] == ([0, 18, 7] if win else [0, 22, 2])
    assert converted["recipe"] == {
        "white_balance_mode": "camera_metadata",
        "output_space": "prophoto_rgb",
        "output_linear": True,
        "tone_curve": "linear",
        "profiling_mode": False,
    }
    reference = converted["rust"]
    assert (
        reference["prophoto"]["sha256"]
        == "353eff7d63bddaadfd40f85966984b31cede2d12e62b28bf48c90ce784170423"
    )
    assert (
        reference["camera"]["sha256"]
        == "6d7f0825e3e4ce894062b879e2dde7663050706d0defa3c4da2cad399febe1b8"
    )
    assert converted["beta"]["camera"] == reference["camera"]
    assert converted["beta"]["prophoto"] == reference["camera" if win else "prophoto"]
    assert (
        converted["source"]
        == "6fcf5d4079368f7a2ac1c4c9b7638b524bcfe83c8209a2a91d3afed5d12e8cc7"
    )
    independent = read(folder / "calculo.json")
    assert (
        independent["lcms"] == 2120
        and independent["icc"] == payload["tools/argyll/ref/ProPhoto.icm"]
    )
    rows_total = wrong_beta = converted_diff = 0
    max_delta = 0
    for kind in ("tiff", "nef"):
        tiff = kind == "tiff"
        samples = {}
        for version, run in [
            ("beta", None),
            ("anterior", previous),
            ("actual", current),
        ]:
            key = version + "-" + kind
            file = folder / (key + ".json")
            data = read(file)
            assert data["input"] == (
                "bc2d4bf3984f93c45f7531dcd63e56900a1ca878d2947817c978870b59263632"
                if tiff
                else converted["source"]
            )
            if run:
                assert data["cli"] == run["cli"] and data["desktop"] == run["desktop"]
                assert len(data["probe"]) == 64
            states = samples[version] = data["states"]
            assert states.keys() == {
                "original",
                "table",
                "cards",
                "cancel",
                "reference",
                "shortcut",
                "append",
                "gamut",
                "note",
                "other",
                "reopen",
                "cold",
            } | ({"undo", "redo", "exposure"} if tiff else set())
            if run:
                assert (
                    states["shortcut"]["shortcut"] == "F5"
                    and states["shortcut"]["fired"] == 1
                )
            assert states["other"]["rows"] == [] and states["other"]["table"] == []
            assert (
                states["append"]["rows"][0]["label_b"] == "sRGB"
                and states["gamut"]["rows"][0]["label_b"] == "Adobe RGB (1998)"
            )
            report = independent["runs"][key]
            assert report["sha256"] == digest(file)
            assert report["states"].keys() == states.keys()
            rows = 0
            for name, state in states.items():
                late = name in (
                    "append",
                    "gamut",
                    "note",
                    "other",
                    "reopen",
                    "cold",
                    "exposure",
                )
                assert state["reference"] == (
                    "Patrón"
                    if (late and name != "other") or name in ("reference", "shortcut")
                    else "Conjunto 1"
                )
                assert len(state["rows"]) == (
                    0 if name == "other" else 4 if late else 3
                )
                assert state["markers"] == [r["marker_color"] for r in state["rows"]]
                if run:
                    assert state["cards"] == state["markers"]
                metrics = report["states"][name]
                for i, (r, display, expected, lab, via_icc) in enumerate(
                    zip(
                        state["rows"],
                        state["table"],
                        metrics["expected"],
                        metrics["lab"],
                        metrics["converted"],
                        strict=True,
                    )
                ):
                    rows += 1
                    assert (
                        r["reading_status"] == "ok"
                        and r["icc_sha256"] == independent["icc"]
                    )
                    assert r["matrix"] == ["17x17", "17x17", "5x5", "1x1"][i]
                    index = max(0, i - 1)
                    if tiff:
                        # The clipped corner has 81 values. Pairwise symmetry about (4,4) gives its median.
                        x, y, count, rgb = [
                            (0, 0, 81, [8776, 9592, 32056]),
                            (160, 130, 25, [52119, 32333, 3175]),
                            (600, 420, 1, [12500, 11844, 28513]),
                        ][index]
                        gain = 0.5 if run and name in ("exposure", "note") else 1
                        assert [c_float(v * gain / 65535).value for v in rgb] == r[
                            "rgb"
                        ], (key, name, i, r["rgb"])
                    else:
                        patch = converted["rust" if run else "beta"]["prophoto"][
                            "patches"
                        ][index]
                        x, y, count = patch["x"], patch["y"], patch["count"]
                        assert (x, y, count) == [
                            (4144, 2760, 289),
                            (2144, 1760, 25),
                            (6144, 3560, 1),
                        ][index]
                        assert [round(x**1.8 * 65535) for x in r["rgb"]] == patch[
                            "rgb16"
                        ]
                    assert (r["x"], r["y"], r["count"]) == (x, y, count)
                    assert len(display) == 15 and len(expected) == 3
                    mismatch = sum(
                        a != b for a, b in zip(display[12:], expected, strict=True)
                    )
                    if not run and name in ("reference", "shortcut"):
                        assert mismatch == 3
                        wrong_beta += mismatch
                    else:
                        assert not mismatch
                    if version == "actual":
                        max_delta = max(
                            max_delta,
                            *[abs(x - y) for x, y in zip(lab, r["lab"], strict=True)],
                        )
                        converted_diff += sum(
                            a != b for a, b in zip(via_icc, expected, strict=True)
                        )
                    chosen = (
                        i == 0
                        and name != "original"
                        or i == 2
                        and name not in ("original", "table", "undo")
                    )
                    if version != "actual":
                        chosen = chosen and name not in (
                            "gamut",
                            "note",
                            "exposure",
                            "cold",
                            "reopen",
                        )
                    if chosen and version == "actual":
                        assert r.get("marker_manual") is True
                        assert r["marker_text_color"] == (
                            "#ffffff" if i == 0 else "#202020"
                        )
                    else:
                        assert "marker_manual" not in r
                    if chosen:
                        assert r["marker_color"] == ("#ff00ff" if i == 0 else "#ffff80")
                    else:
                        assert r["marker_color"] not in ("#ff00ff", "#ffff80")
            assert rows == (48 if tiff else 38)
            edit = data["saved"]["edit"]
            assert edit == data["saved"]["cold"]
            assert edit["schema"] == "org.probatia.probraw.color-samples.v1"
            assert edit["source"] == (data["input"] if run else None)
            assert (
                edit["reference"] == "Patrón" and edit["rows"] == states["note"]["rows"]
            )
            assert edit["rows"][0]["note"] == "Control de color"
        before = samples["anterior"]
        for name, state in samples["actual"].items():
            assert state["table"] == before[name]["table"]
            for i, (a, b) in enumerate(
                zip(state["rows"], before[name]["rows"], strict=True)
            ):
                rows_total += 1
                if i in (1, 3):
                    assert a == b
                else:
                    assert {k for k in a.keys() | b.keys() if a.get(k) != b.get(k)} <= {
                        "marker_manual",
                        "marker_color",
                        "marker_text_color",
                    }
        if tiff:
            assert samples["actual"]["exposure"]["markers"][1] == "#001854"
            assert samples["actual"]["gamut"]["markers"][1] == "#003299"
    assert rows_total == 86 and wrong_beta == 36
    print(
        folder.name,
        "· 86 lecturas y 258 celdas verificadas. Beta con 36 diferencias. Al sustituir Argyll por Little CMS cambian",
        converted_diff,
        "celdas. Máximo por componente Lab",
        max_delta,
    )
    return reference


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
            assert counts[2] == {"deb1": 149730, "deb2": 149729}[folder.name]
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
    assert set(tests["normal"]) == set(past["normal"]) | {
        "editor::samples::tests::recalculation_keeps_manual_markers_and_remeasures_every_pixel"
    }
    assert len(set(tests["normal"])) == len(tests["normal"]) == (150 if win else 152)
    assert set(tests["normal"]).isdisjoint(tests["nef"])
    earliest = next(
        iter(read(RUST / "informes_qa/results" / system / "packages.json").values())
    )["run"]
    inputs = visor.selection(folder, earliest, current)
    if not win:
        visor.mouse(folder, earliest, current, inputs)
    design(folder)
    previous_run.paired(folder, previous["desktop"], current["desktop"])
    return inputs, check_values(folder, previous, current, payload)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packages", action="store_true")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    sources()
    assert (HERE / "cobertura.html").read_text("utf8") == dashboard.render()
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
            "Pendientes de revisión los marcadores, las mediciones, la selección de imágenes y las diferencias funcionales y visuales previas en Windows y Ubuntu."
        )
        return 1
    return 0


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O.")
    raise SystemExit(main())
