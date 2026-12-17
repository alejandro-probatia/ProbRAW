"""Verify the standalone distributions, RAW settings and strict comparisons."""

import argparse
import hashlib
import sys
from pathlib import Path

from PIL import Image, ImageChops

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
sys.path[:0] = [str(HERE), str(RUST / "informes"), str(RUST), str(RUST.parent)]
from diseno import comprobar as last
from manual_nativo.documentos import MANUALS, check
from recetas import cases

OLD = last.HERE
RELEASE = RUST / "target/cotejo-jp0v3ln2"
read, digest, manifest = last.read, last.digest, last.manifest
pkg, lab, prior, history = last.pkg, last.lab, last.prior, last.history
EMPTY = hashlib.sha256(b"").hexdigest()


def sources():
    for path in (HERE, OLD, last.OLD, last.batch.HERE):
        pkg.prior.receipts(path, manifest(path / "SHA256SUMS"))
    assert (
        digest(OLD / "sources.json")
        == "3233f2366cc267ab53d459719eca5e5c63f653883ba01ac0b38beac714c52486"
    )
    old, now = read(OLD / "sources.json"), read(HERE / "sources.json")
    assert len(now) == 934 and now.keys() == old.keys() | {
        "rust/diseno/SHA256SUMS",
        "rust/shared/white_balance.rs",
    }
    assert {k for k in old if old[k] != now[k]} == {
        "rust/README.md",
        "rust/HANDOFF.md",
        "rust/app/src/main.rs",
        "rust/app/src/raw.rs",
        "rust/app/src/raw/camera.rs",
        "rust/app/src/raw/cache.rs",
        "rust/app/src/develop.rs",
        "rust/app/src/workflow.rs",
        "rust/desktop/src/main.rs",
        "rust/desktop/src/editor.rs",
        "rust/desktop/src/tests.rs",
    }
    pkg.prior.receipts(RUST.parent, now)


def balances(folder, previous, current):
    data = read(folder / "recetas.json")
    batch = read(folder / "lotes.json")
    assert data["cli"] == batch["cli"] == {"before": previous, "current": current}
    assert len(data["dng"]) == 64 and data["dng"] == batch["dng"]
    examples = cases()
    tests = data["cases"]
    assert len(tests) == 31 and tests.keys() == examples.keys()
    renamed = {"alias", "libraw", "mixto", "yml", "alias-otros", "libraw-otros"}
    text = {"texto", "mezcla", "texto-yml", "cache-texto"}
    wrong = {
        "sin-modo",
        "desconocido",
        "daylight",
        "sin-valores",
        "incompleto",
        "cero",
        "exceso",
        "no-numero",
        "negro",
    }
    old_codes = wrong - {"exceso"} | text
    invalid = wrong | {"nivel", "blanco"}
    assert {
        n for n, t in tests.items() if t["before"]["first"]["code"] == 125
    } == old_codes
    assert {n for n, t in tests.items() if t["before"] != t["python"]} == old_codes
    assert {
        n for n, t in tests.items() if t["current"] != t["python"]
    } == renamed | wrong
    notice = "balance automatico LibRaw habilitado en profiling_mode"
    nl = "\r\n" if folder.name == "windows" else "\n"
    for name, test in tests.items():
        assert test["recipe"] == examples[name]
        assert test["args"][0:3] == ["develop", "carta.dng", "--recipe"]
        a, b, c = [test[k]["first"] for k in ("python", "before", "current")]
        assert not any(x["code"] == 125 for x in (a, c))
        assert hashlib.sha256(c["message"].encode()).hexdigest() == c["stderr"]
        if name in invalid:
            assert c["code"] == 2 and c["stdout"] == EMPTY and c["files"] == {}
            if name in wrong:
                assert a["code"] == (2 if name == "no-numero" else 0)
                if a["code"] == 0:
                    assert a["guard"]["is_scientific_safe"] and set(a["files"]) == {
                        "lineal.tiff",
                        "final.tiff",
                    }
                assert c["message"].startswith(
                    "ERROR: Receta no ejecutable fielmente por LibRaw/rawpy: "
                )
                if name == "negro":
                    assert "black_level_mode" in c["message"]
                elif name in {"daylight", "desconocido", "sin-modo"}:
                    assert "white_balance_mode" in c["message"]
                else:
                    assert c["message"].endswith(
                        "Introduzca tres o cuatro multiplicadores positivos R, G, B, G"
                        + nl
                    )
            continue
        assert c["code"] == a["code"] == 0 and c["stderr"] == EMPTY and not c["message"]
        assert (
            c["size"] == [720, 480]
            and c["files"] == a["files"]
            and {"lineal.tiff", "final.tiff"} <= c["files"].keys()
        )
        assert c["other_fields"] == a["other_fields"]
        if name.startswith("cache"):
            assert test["current"]["repeat"] == c and len(c["files"]) == 3
            assert any(
                k.startswith("cache/demosaic/") and k.endswith(".npy")
                for k in c["files"]
            )
        else:
            assert len(c["files"]) == 2
        if name in renamed:
            reference = tests["auto-otros" if name.endswith("-otros") else "auto"][
                "current"
            ]["first"]
            assert a == b and a["stdout"] != c["stdout"]
            assert c["guard"] == reference["guard"] and c["files"] == reference["files"]
            assert (
                c["guard"]["warnings"].count(notice) == 1
                and not c["guard"]["is_scientific_safe"]
            )
            assert [s for s in c["guard"]["warnings"] if s != notice] == a["guard"][
                "warnings"
            ]
            if not name.endswith("-otros"):
                assert a["guard"]["is_scientific_safe"]
        if name in {"fijo", "camara", "auto-normal", "alias-normal", "libraw-normal"}:
            assert c["guard"] == {"is_scientific_safe": True, "warnings": []}

    def outputs(name):
        return tests[name]["current"]["first"]["files"]

    assert outputs("cache-texto") == outputs("cache")
    assert outputs("fijo") != outputs("auto")
    for key in ("texto", "texto-yml", "cuatro", "mezcla"):
        assert outputs(key) == outputs("tres")
    jobs = batch["cases"]
    assert set(jobs) == {
        "fijo",
        "camara",
        "auto",
        "alias",
        "libraw",
        "tres",
        "texto",
        "texto-yml",
        "cero",
        "incompleto",
        "desconocido",
    }
    for name, test in jobs.items():
        py, old, new = [test[k] for k in ("python", "before", "current")]
        assert py["code"] == 0 and py["proof"]["current"] == py["proof"]["python"]
        if name in wrong:
            assert old["code"] == 125 and new["code"] == 2 and new["files"] == {}
            continue
        assert new["code"] == 0 and new["proof"]["python"] == new["proof"]["current"]
        assert new["proof"]["current"]["code"] == 0
        assert len(new["files"]) == 6 and py["files"].keys() == new["files"].keys()
        assert {k for k in py["files"] if py["files"][k] != new["files"][k]} == {
            "sensor/chart.dng.probraw.json",
            "renders/chart.tiff.probraw.proof.json",
            "renders/batch_manifest.json",
        }
        assert new["recipe"] == py["recipe"] and new["wb"] == py["wb"]
        assert new["recipe"] == {
            "white_balance_mode": examples[name].get("white_balance_mode", "fixed"),
            "wb_multipliers": examples[name].get("wb_multipliers", [1.0] * 4),
        }
        if name in {"auto", "alias", "libraw"}:
            assert new["wb"] == {
                "use_auto_wb": True,
                "use_camera_wb": False,
                "user_wb": None,
            }
        elif name == "camara":
            assert new["wb"] == {
                "use_auto_wb": False,
                "use_camera_wb": True,
                "user_wb": None,
            }
        else:
            assert new["wb"] == {
                "use_auto_wb": False,
                "use_camera_wb": False,
                "user_wb": [1.0] * 4 if name == "fijo" else [1.125, 1.0, 0.875, 1.0],
            }
        if name in text:
            assert old["code"] == 125
    print(
        folder.name,
        "· 31 recetas, 16 idénticas y 20 pares de TIFF exactos. Ocho lotes con Proof verificado y tres rechazados sin publicar archivos.",
    )
    return len(renamed | wrong)


def first_pass(folder, scenes, panels):
    runs = read(folder / "primera.json")
    assert set(runs) == {"1800x1020", "1440x900", "1366x768"}
    for scene in runs.values():
        assert len(scene["native"]) == 25 and set(scene["differences"]) == panels
        assert scene["native"]["dir_tree"] == scene["python"]["dir_tree"]
        other = scenes[scene["requested"]]
        assert scene["native"]["dir_tree"] == other["native"]["dir_tree"]
        assert all(r["different"] == 0 for r in scene["rgb"].values())
    with (
        Image.open(folder / "antes-python.png") as a,
        Image.open(folder / "antes-native.png") as b,
    ):
        assert a.size == b.size == (1440, 900)
        r, g, b = ImageChops.difference(a.convert("RGB"), b.convert("RGB")).split()
        assert (
            sum(ImageChops.lighter(r, ImageChops.lighter(g, b)).histogram()[1:])
            == runs["1440x900"]["windows"]["1"]["different_pixels"]
        )


def rebuild(folder, current, archive):
    import zipfile

    for key, path, proof in (
        ("cli", "probraw.exe", "pe.json"),
        ("desktop", "probraw-ui.exe", "pe-ui.json"),
    ):
        stamps = read(folder / proof)
        assert len(stamps) == 2
        first, second = stamps
        assert second == current[key] and first != second
        assert stamps[first]["bytes"] == stamps[second]["bytes"]
        assert stamps[first]["timestamp"] < stamps[second]["timestamp"]
        assert stamps[first]["checksum"] != stamps[second]["checksum"]
        if not archive:
            continue
        with zipfile.ZipFile(archive) as z:
            content = z.read(path)
        assert hashlib.sha256(content).hexdigest() == second
        base = int.from_bytes(content[60:64], "little")
        assert content[:2] == b"MZ" and content[base : base + 4] == b"PE\0\0"
        assert int.from_bytes(content[base + 24 : base + 26], "little") == 0x20B
        stamp, check = base + 8, base + 24 + 64
        # Reconstruct the measured earlier file in memory, retaining both hashes.
        for key, info in stamps.items():
            data = bytearray(content)
            assert len(data) == info["bytes"]
            data[stamp : stamp + 4] = info["timestamp"].to_bytes(4, "little")
            data[check : check + 4] = info["checksum"].to_bytes(4, "little")
            assert hashlib.sha256(data).hexdigest() == key
            data[check : check + 4] = bytes(4)
            if len(data) % 2:
                data.append(0)
            total = sum(memoryview(data).cast("H"))
            while total >> 16:
                total = (total & 65535) + (total >> 16)
            assert total + len(content) == info["checksum"]
    variant = read(folder / "variante.json")
    original = read(folder / "visual.json")
    for size, scene in variant.items():
        assert scene["differences"].keys() == original[size]["differences"].keys() | {
            "dir_tree"
        }
        assert scene["native"]["dir_tree"] == original[size]["native"]["dir_tree"]
        assert [
            a - b
            for a, b in zip(
                scene["native"]["dir_tree"], scene["python"]["dir_tree"], strict=True
            )
        ] == [0, 16, 0, -16]
        assert scene["rgb"] == original[size]["rgb"]
    for side in ("python", "rust"):
        assert (
            digest(folder / f"variante-{side}.png")
            == variant["1440x900"]["windows"]["1"][side + "_sha256"]
        )


def design(folder):
    from mandos.comprobar import PANELS

    scenes = read(folder / "visual.json")
    old = read(OLD / "results" / folder.name / "visual.json")
    zones = read(folder / "zonas.json")
    assert old.keys() == scenes.keys() == zones.keys() and len(scenes) == 4
    first_pass(folder, scenes, PANELS)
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
        assert scene["native"]["dir_tree"] == old[size]["native"]["dir_tree"]
        difference = [
            a - b
            for a, b in zip(
                scene["native"]["dir_tree"], scene["python"]["dir_tree"], strict=True
            )
        ]
        assert difference == [0, 0, 0, 0]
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
        "· 8 de 48 ventanas completas idénticas. Primera apertura pendiente de revisión.",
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

        rebuild(folder, current, RELEASE / pkg.WIN if packages else None)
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
        prior.account(folder)
    assert current["cli"] != previous["cli"]
    lines = read(folder / "autonomia.json")
    assert lines == read(old / "autonomia.json")
    assert "Native matches: 40/40 (20 successful, 20 expected errors)" in lines
    assert sum("all 4 files matched byte for byte" in line for line in lines) == 8
    assert sum("exact saved session" in line for line in lines) == 6
    assert (
        f"Standalone checks passed with {5 if win else 8} pinned libraries and 23 command switches"
        in lines
    )
    desktop = read(folder / "escritorio.json")
    assert desktop["clippy"] and len(set(desktop["normal"])) == len(
        desktop["normal"]
    ) == (130 if win else 131)
    assert set(desktop["nef"]) == {
        "editor::profiles::tests::selected_raw_clipboard_preserves_target_measurements_and_source",
        "editor::transfer::tests::saved_raw_settings_keep_target_history_and_reject_a_changed_input",
    }
    assert not set(desktop["normal"]) & set(desktop["nef"])
    prior_gui = read(old / "escritorio.json")
    common = {
        "white_balance::tests::decoder_aliases_warn_once_without_rewriting_the_input",
        "white_balance::tests::warning_order_and_neutral_modes_are_preserved",
    }
    assert set(desktop["normal"]) == set(prior_gui["normal"]) | common | {
        "editor::tests::opening_auto_white_balance_shows_the_warning_without_changing_the_recipe"
    }
    tests = read(folder / "consola.json")
    assert tests["clippy"] and len(tests["tests"]) == (63 if win else 64)
    before = read(last.OLD / "results" / system / "pruebas.json")
    assert set(tests["tests"]) == set(before["tests"]) | common | {
        "raw::recipe_tests::quoted_multipliers_are_numbers_for_libraw_only",
        "raw::recipe_tests::unusable_fixed_balance_never_reaches_the_decoder",
    }
    design(folder)
    original = read(folder / "previa.json")
    new = read(folder / "actual.json")
    assert original.keys() == new.keys()
    for k, row in original.items():
        a, b = row["python"], row["rust"]
        assert a["status"] == b["status"] == new[k]["rust"]["status"]
        assert a["stderr"] == b["stderr"] and a["changed"] == b["changed"] == []
        assert (a == b) == (new[k]["python"] == new[k]["rust"])
    return history.earlier.direct(folder), balances(
        folder, previous["cli"], current["cli"]
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packages", action="store_true")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    sources()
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
    assert differences == [(5, 15), (4, 15)]
    rows = list(frames())
    assert len(rows) == 96 and sum(not r[-1] for r in rows) == 16
    if args.packages:
        lab.viewer.check(RELEASE / lab.HTML, rows)
        lab.check_gallery(RELEASE / lab.HTML, HERE / "results")
        lab.galeria.render(RELEASE / lab.galeria.GALLERY)
        lab.pantallas.HERE = prior.OLD
        lab.pantallas.render(RELEASE / lab.pantallas.HTML)
    if args.strict and (
        any(n for pair in differences for n in pair) or any(row[-1] for row in rows)
    ):
        print(
            "Pendientes de revisión las recetas, los informes, los mensajes, las salidas y el diseño en Windows y Ubuntu."
        )
        return 1
    return 0


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O.")
    raise SystemExit(main())
