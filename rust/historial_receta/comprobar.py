"""Verifica la edición de recetas, sus archivos, el visor y los paquetes."""

import argparse
import sys
from pathlib import Path

import yaml
from PIL import Image, ImageChops

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
OLD = RUST / "marcadores_lab"
RELEASE = RUST / "target/historial-receta-dahcinr8"
sys.path[:0] = [str(RUST), str(RUST.parent)]
from archivo_visor import comprobar as visor
from historial_receta import cobertura as dashboard
from marcadores_lab import comprobar as markers

previous_run = visor.previous_run
RAW_CONTROLS = previous_run.RAW_CONTROLS

read, digest, manifest = previous_run.read, previous_run.digest, previous_run.manifest
pkg, lab, last = previous_run.pkg, previous_run.lab, previous_run.last
check, MANUALS = previous_run.check, previous_run.MANUALS


def sources():
    assert (
        digest(OLD / "SHA256SUMS")
        == "d85ce6f1a02e21d3888c32abfd5f00ab286806cddda992d40569a9fa9e408d48"
    )
    for directory in (HERE, OLD):
        pkg.prior.receipts(directory, manifest(directory / "SHA256SUMS"))
    old, now = (read(d / "sources.json") for d in (OLD, HERE))
    assert len(now) == 952 and now.keys() == old.keys() | {
        "rust/marcadores_lab/SHA256SUMS"
    }
    assert {p for p in old if old[p] != now[p]} == {
        "rust/desktop/src/editor.rs",
        "rust/desktop/src/tests.rs",
        "rust/desktop/src/main.rs",
        "rust/desktop/src/widgets.cpp",
        "rust/README.md",
        "rust/HANDOFF.md",
    }
    pkg.prior.receipts(RUST.parent, now)


def check_values(folder, previous, current, payload):
    observed = {}
    for kind in ("tiff", "dng"):
        raw = kind == "dng"
        name = "Carta.dng" if raw else "Borde.tiff"
        beta, old, new = [
            read(folder / f"{v}-{kind}.json") for v in ("beta", "anterior", "actual")
        ]
        assert beta["inputs"] == old["inputs"]
        assert new["inputs"] == {
            **beta["inputs"],
            "cientifica.yml": digest(
                RUST.parent / "testdata/recipes/scientific_recipe.yml"
            ),
            "Carta propia.json": digest(
                RUST.parent
                / "src/probraw/resources/references/colorchecker24_colorchecker2005_d50.json"
            ),
        }
        assert beta["inputs"][name] == (
            "4dc3af94d45547c0d287dec42ff7f3b8fad771b2edf0deededabd7a03a781832"
            if raw
            else "9fb9d907547b86b7a70e2c2255832b5b291c0090b353cb4f4f98ffdd5bd2493d"
        )
        for data, build in [(old, previous), (new, current)]:
            assert data["cli"] == build["cli"] and data["desktop"] == build["desktop"]
            assert len(bytes.fromhex(data["probe"])) == 32
        assert old["probe"] != new["probe"]
        rows = new["states"]
        originals = {"original", "reset", "redo_reset", "redo_after_error"}
        changes = {"edited", "undo_load", "undo_load_again"}
        loads = {
            "loaded",
            "redo_load",
            "redo_load_again",
            "undo_reset",
            "undo_reset_again",
            "back",
            "failed",
            "undo_branch",
        }
        branches = {"branch", "redo_branch"}
        common = originals | changes | loads | branches
        assert (
            len(common) == 17
            and beta["states"].keys() == old["states"].keys() == common
        )
        science = {"scientific", "redo_scientific"} if raw else set()
        dialog = {"dialog", "reopen"} | (
            {"active", "undo_scientific"} if raw else set()
        )
        assert rows.keys() == common | science | dialog

        def differences(result, beta=beta):
            return {
                k: sum(
                    result["states"][i][k] != r[k] for i, r in beta["states"].items()
                )
                for k in beta["states"]["original"]
            }

        before = {
            "edge": 8,
            "recipe_edge": 8,
            "method": 9,
            "recipe_method": 9,
            "exposure": 9,
            "control": 9,
            "undo": 13,
            "redo": 7,
            "samples": 15 if raw else 0,
            "file": 12,
        }
        assert differences(old) == before
        assert differences(new) == {**dict.fromkeys(before, 0), "file": 9}
        renamed = {i for i, r in beta["states"].items() if r["file"] != rows[i]["file"]}
        assert renamed == {
            "undo_load",
            "undo_load_again",
            "reset",
            "redo_reset",
            "redo_after_error",
            "back",
            "branch",
            "undo_branch",
            "redo_branch",
        }
        # Repeating an operation must recover the actual pixels and dimensions,
        # not only the previous integer on the spin box.
        groups = [
            (originals, "original", 0),
            (changes, "edited", 4),
            (loads, "loaded", 6),
            (branches | dialog, "branch", 3),
        ]
        if raw:
            groups.append((science, "scientific", 0))
        assert len({rows[k]["rgb"] for k in rows}) == (5 if raw else 2)
        for group, target, edge in groups:
            expected = rows[target]
            for key in group:
                entry = rows[key]
                assert entry["samples"] == 1 and entry["undo"]
                assert entry["edge"] == entry["recipe_edge"] == edge
                assert (
                    entry["method"]
                    == entry["recipe_method"]
                    == ("linear" if edge in (3, 6) else "dcb")
                )
                assert (
                    entry["control"]
                    == entry["exposure"]
                    == (1.25 if edge in (3, 6) else 0)
                )
                assert len(bytes.fromhex(entry["rgb"])) == 32
                for field in ["width", "height", "rgb"]:
                    assert entry[field] == expected[field], (kind, key, field)
                if key in dialog:
                    binding = "por dialogo.yml"
                elif key in science:
                    binding = "cientifica.yml"
                elif key in changes or key == "original":
                    binding = "recipe.yml"
                elif key in originals:
                    binding = ""
                else:
                    binding = "Acción 1.json"
                assert entry["file"] == binding, (key, binding, entry["file"])
                assert entry["title"] == (
                    "Ajustes iniciales"
                    if key in ("original", "edited")
                    else binding or "Receta por defecto"
                )
        assert rows["failed"] == rows["undo_reset_again"]
        assert new["sidecar"] == {
            "source": beta["inputs"][name],
            "samples": 1,
            "edge": 3 if raw else None,
            "method": "linear" if raw else None,
        }
        if raw:
            assert old["sidecar"] == {**new["sidecar"], "edge": 4, "method": "dcb"}
            assert beta["sidecar"] == new["sidecar"]
        else:
            assert beta["sidecar"] == {**new["sidecar"], "source": None}
        configs = []
        for version, record in [
            ("beta", beta),
            ("anterior", old),
            ("actual", new),
            ("dialogo", new),
        ]:
            path = folder / f"{version}-{kind}.yml"
            config = yaml.safe_load(path.read_bytes())
            assert len(config) == 37
            save = record["dialog" if version == "dialogo" else "saved"]
            assert save == {
                "edge": config["demosaic_edge_quality"],
                "method": config["demosaic_algorithm"],
                "exposure": config["exposure_compensation"],
                "sha256": digest(path),
            }
            configs.append(config)
        base, first, final, saved = configs
        assert first == {**base, "chart_reference": None, "argyll_colprof_args": None}
        assert base["chart_reference"] == "colorchecker24_colorchecker2005_d50.json"
        assert base["argyll_colprof_args"] == ["-qm", "-al", "-u", "-R"]
        if raw:
            assert final == {
                **base,
                "white_balance_mode": "camera_metadata",
                "output_linear": False,
                "output_space": "prophoto_rgb",
                "tone_curve": "gamma:1.8",
                "profiling_mode": False,
            }
            assert len([k for k in base if final[k] != base[k]]) == 5
            if folder.name == "linux":
                verify_recipe_keys(folder, current, beta["inputs"])
        else:
            assert base == final and beta["saved"] == new["saved"]
        assert saved["argyll_colprof_args"] == [
            "-qh",
            "-ag",
            "-D",
            "Serie A",
            "-u",
            "-R",
        ]
        check = rows["reopen"]
        assert saved["chart_reference"] == check["reference"] == "Carta propia.json"
        assert (check["quality"], check["model"], check["extra"]) == (
            "h",
            "-ag",
            "-D 'Serie A' -u -R",
        )
        assert new["dialog"] == {
            "method": "linear",
            "edge": 3,
            "exposure": 1.25,
            "sha256": new["dialog"]["sha256"],
        }
        observed[kind] = (
            configs,
            {
                key: tuple(
                    row[k]
                    for k in (
                        "edge",
                        "method",
                        "samples",
                        "exposure",
                        "file",
                        "undo",
                        "redo",
                    )
                )
                for key, row in rows.items()
            },
        )
    print(
        folder.name,
        "· 34 estados coincidentes en edición y muestras. YAML TIFF idéntico. Cinco ajustes RAW y nueve rutas por formato pendientes de revisión.",
    )
    return observed


def verify_recipe_keys(folder, current, inputs):
    root = folder / "teclado-receta"
    data = read(root / "x11.json")
    assert data["desktop"] == current["desktop"]
    assert (
        data["icc"]
        == "45150dedf2140a39e86f134515849e7bffcac33f1b65729ff00aa2aba9519ddc"
    )
    assert (
        data["original"] == inputs["Carta.dng"]
        and data["recipe"] == inputs["Acción 1.json"]
    )
    expected = {
        "edited": 4,
        "loaded": 6,
        "undo_load": 4,
        "redo_load": 6,
        "reset": 0,
        "undo_reset": 6,
        "redo_reset": 0,
        "previous": 6,
        "branch": 3,
        "after_branch": 3,
        "reopen": 3,
        "new": 2,
        "restored": 3,
    }
    assert data["steps"] == {
        k: ["dcb", edge, 0] if edge in (0, 4) else ["linear", edge, 1.25]
        for k, edge in expected.items()
    }
    assert data["frames"].keys() == {k + ".png" for k in expected}
    assert data["frames"] == {p.name: digest(p) for p in root.glob("*.png")}
    for f in data["frames"]:
        with Image.open(root / f) as img:
            assert img.format == "PNG" and img.size == (1366, 858)
            img.verify()
    print(
        "Ubuntu · 13 estados con teclado, ratón y reinicio del ejecutable empaquetado."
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
            assert counts[2] == {"deb1": 149728, "deb2": 149730}[folder.name]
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
        "editor::tests::default_recipe_preserves_history_without_closing_image",
        "editor::tests::load_recipe_is_one_edit_and_failed_or_identical_load_keeps_redo",
        "editor::tests::load_recipe_rejects_a_pending_open_without_changing_the_document",
        "editor::tests::recipe_file_follows_undo_without_reopening_a_changed_recipe",
        "editor::tests::recipe_rejects_an_original_replaced_before_a_raw_read_or_undo",
        "editor::tests::save_visible_chart_controls_roundtrips_without_applying_or_overwriting",
    }
    removed = {"editor::tests::default_recipe_clears_history_without_closing_image"}
    assert set(tests["normal"]) - set(past["normal"]) == added
    assert set(past["normal"]) - set(tests["normal"]) == removed
    assert len(set(tests["normal"])) == len(tests["normal"]) == (155 if win else 157)
    assert set(tests["normal"]).isdisjoint(tests["nef"])
    earliest = next(
        iter(read(RUST / "informes_qa/results" / system / "packages.json").values())
    )["run"]
    inputs = visor.selection(folder, earliest, current)
    if not win:
        visor.mouse(folder, earliest, current, inputs)
    markers.design(folder)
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
            "Pendientes de revisión el restablecimiento de RAW, la ruta de la receta, los marcadores, las mediciones, la selección de imágenes y las diferencias funcionales y visuales previas en Windows y Ubuntu."
        )
        return 1
    return 0


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O.")
    raise SystemExit(main())
