"""Check the native desktop sessions, strict outputs, archives and offscreen controls."""

import argparse
import hashlib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
OLD = RUST / "cotejo"
sys.path[:0] = [
    str(HERE),
    str(OLD),
    str(RUST / "informes"),
    str(RUST),
    str(RUST.parent),
]
from cotejo import comprobar as prior
from manual_nativo.documentos import MANUALS, check
from recetas import cases
from restauracion.galeria import check as check_sessions

last, lab, pkg, history = prior.last, prior.lab, prior.pkg, prior.history
read, digest, manifest, EMPTY = prior.read, prior.digest, prior.manifest, prior.EMPTY
RELEASE = RUST / "target/restauracion-2tvzd7im"


def sources():
    for path in (HERE, OLD, prior.OLD, last.OLD, last.batch.HERE):
        pkg.prior.receipts(path, manifest(path / "SHA256SUMS"))
    assert (
        digest(OLD / "sources.json")
        == "793e62f45ae62300ff15e6a9037bf9011800105d7e796c419074bff103c77431"
    )
    old, now = read(OLD / "sources.json"), read(HERE / "sources.json")
    assert len(now) == 935 and now.keys() == old.keys() | {"rust/cotejo/SHA256SUMS"}
    assert {k for k in old if old[k] != now[k]} == {
        "rust/README.md",
        "rust/HANDOFF.md",
        "rust/app/src/raw.rs",
        "rust/app/src/raw/cache.rs",
        "rust/desktop/src/editor.rs",
        "rust/desktop/src/editor/cache.rs",
        "rust/desktop/src/main.rs",
        "rust/desktop/src/photo/queue.rs",
        "rust/desktop/src/tests.rs",
        "rust/desktop/src/widgets.cpp",
        "rust/shared/white_balance.rs",
    }
    pkg.prior.receipts(RUST.parent, now)


def sensor(folder, cli):
    data = read(folder / "nef.json")
    assert data["cli"] == cli
    assert data["bytes"] == 53979691
    assert (
        data["source"]
        == "6fcf5d4079368f7a2ac1c4c9b7638b524bcfe83c8209a2a91d3afed5d12e8cc7"
    )
    planes = data["planes"]
    assert (
        planes["rgb"]
        == "2f9df7bed0fa0d09f8b5b1278c9ae59f770954b1e31a9e09bc7f1696a3f31e95"
    )
    other = read(
        folder.parent
        / ("linux" if folder.name == "windows" else "windows")
        / "nef.json"
    )
    tags = planes["tags"]
    assert len(tags) == 15 and tags.keys() == other["planes"]["tags"].keys()
    assert {k for k in tags if tags[k] != other["planes"]["tags"][k]} == {
        "273",
        "34675",
    }
    assert tags["34675"]["bytes"] == (2748 if folder.name == "windows" else 2948)
    assert data["export"]["tiff"] != other["export"]["tiff"]
    steps = data["steps"]
    assert steps.keys() == {
        "inicial",
        "siguiente",
        "volver",
        "repetir",
        "directa",
        "exportar",
    }
    for name, state in steps.items():
        assert state["size"] == [8288, 5520] and len(state["rgb"]) == 64
        bright = name in {"inicial", "volver"}
        assert state["bright"] == (1 if bright else 0.35)
        assert state["rgb"] == steps["inicial" if bright else "directa"]["rgb"]
    assert steps["inicial"]["rgb"] != steps["directa"]["rgb"]
    assert steps["volver"]["cache"] and steps["repetir"]["cache"]
    export = data["export"]
    assert export["verified"] == 0 and export["shape"] == [5520, 8288, 3]
    assert export["bits"] == 16 and export["bright"] == 0.35
    assert len(export["tiff"]) == len(export["proof"]) == 64
    print(folder.name, "· NEF de 8288 × 5520, navegación, TIFF y Proof verificados.")


def sessions(folder, cli):
    sensor(folder, cli)
    record = read(folder / "sesion.json")
    assert record["cli"] == cli and len(record["raw"]) == 64
    runs = record["runs"]
    assert set(runs) == {
        "prevC",
        "postC",
        "betaC",
        "postControl",
        "betaControl",
        "postU",
        "betaU",
        "postE",
    }
    for name, case in runs.items():
        for result in case["outputs"].values():
            assert result["verified"] == 0
            assert all(len(result[k]) == 64 for k in ("tiff", "proof", "pixels"))
        if name.endswith("C"):
            assert len(case["steps"]) == (29 if name == "betaC" else 40)
            assert len(case["outputs"]) == 8
    before, actual, beta = (runs[n] for n in ("prevC", "postC", "betaC"))
    assert before["navigation_pixels"] == before["identity_pixels"] == 720 * 480
    assert actual["navigation_pixels"] == actual["identity_pixels"] == 0
    s = actual["steps"]
    assert s["adyacente/02"]["bright"] == 0.35 and s["adyacente/01"]["bright"] == 1
    assert (
        s["adyacente/02"]["rgb"]
        == s["directa/02"]["rgb"]
        == s["adyacente/repetir"]["rgb"]
    )
    assert (
        s["adyacente/01"]["rgb"] == s["directa/01"]["rgb"] != s["adyacente/02"]["rgb"]
    )
    assert s["adyacente/volver"]["rgb"] == s["adyacente/01"]["rgb"]
    assert s["adyacente/volver"]["cached"] and s["adyacente/repetir"]["cached"]
    assert before["steps"]["directa/02"]["rgb"] == s["directa/02"]["rgb"]
    assert beta["steps"]["adyacente/01"]["rgb"] == beta["steps"]["adyacente/02"]["rgb"]
    assert s["original/03"]["mode"] == s["original/04"]["mode"] == "camera_metadata"
    assert s["original/04"]["values"] == [" 1.0 ", "1e0", "1", "1.000"]
    assert s["original/07"]["rgb"] == s["original/08"]["rgb"] != s["original/03"]["rgb"]
    assert s["editar/fijo"]["rgb"] != s["editar/07"]["rgb"] == s["editar/atras"]["rgb"]
    for stage in [
        "editar/fijo",
        "editar/adelante",
        "editar/volver",
        "recuperar/07",
        "recuperar/volver",
    ]:
        assert (
            s[stage]["values"] == [1.3, 1, 1.1]
            and s[stage]["rgb"] == s["editar/fijo"]["rgb"]
        )
    assert actual["sidecars"] == {
        "adyacente": [],
        "directa": [],
        "original": [],
        "recuperar": [],
        "exportar": [f"{n:02}.dng.probraw.json" for n in range(1, 9)],
        "editar": ["07.dng.probraw.json"],
    }
    for stage in ["recuperar/auto", "recuperar/otro", "original/05", "original/06"]:
        assert s[stage]["hint"] == "Balance automático de LibRaw"
        assert before["steps"][stage]["hint"] == "Balance fijo"
        warning = (
            "balance automatico LibRaw habilitado en profiling_mode"
            if stage.startswith("recuperar/")
            else ""
        )
        assert s[stage]["warning"] == warning
    assert s["recuperar/auto"]["rgb"] == s["recuperar/otro"]["rgb"]
    invalid = runs["postE"]["steps"]
    assert invalid["invalid/09"]["error_in_log"]
    assert (
        invalid["invalid/09"]["current"]
        == invalid["invalid/09"]["selection"]
        == "08.dng"
    )
    assert (
        invalid["invalid/09"]["rgb"]
        == invalid["invalid/08"]["rgb"]
        != invalid["invalid/01"]["rgb"]
    )
    assert runs["postE"]["sidecars"] == {"invalid": []} and not runs["postE"]["outputs"]
    final = actual["outputs"]
    assert final["01"]["pixels"] != final["02"]["pixels"]
    assert final["03"]["tiff"] == final["04"]["tiff"] == final["01"]["tiff"]
    assert final["07"]["tiff"] == final["08"]["tiff"] != final["01"]["tiff"]
    assert final["05"]["mode"] == "auto_wb" and final["06"]["mode"] == " LIBRAW_AUTO "
    for key in ("05", "06"):
        assert final[key]["pixels"] != final["01"]["pixels"]
        for side in ("betaControl", "postControl"):
            control = runs[side]["outputs"]["05"]
            assert control["mode"] == "auto" and control["tiff"] == final[key]["tiff"]
    assert runs["postU"]["outputs"]["01"]["tiff"] == final["01"]["tiff"]
    if folder.name == "windows":
        assert runs["betaU"]["io_error"] and not runs["betaU"]["outputs"]
    else:
        assert runs["betaU"]["outputs"]["01"]["tiff"] == final["01"]["tiff"]
    comparison = record["comparison"]
    assert comparison.keys() == final.keys()
    for key, row in comparison.items():
        assert row["tiff_equal"] == (beta["outputs"][key]["tiff"] == final[key]["tiff"])
        assert row["tiff_equal"] == (key not in {"05", "06"})
        assert row["preview_pixels"] == (720 * 480 if key in {"02", "05", "06"} else 0)
        assert (
            row["proof_differences"]
            and final[key]["proof"] != beta["outputs"][key]["proof"]
        )
    print(
        folder.name,
        "· 47 pasos de escritorio, 10 TIFF y firmas válidos. Comparación directa de la serie de ocho fotos con Python, 5 vistas y 6 TIFF idénticos.",
    )
    return sum(not row["tiff_equal"] for row in comparison.values())


def balances(folder, previous, current):
    data = read(folder / "recetas.json")
    batch = read(folder / "lotes.json")
    assert data["cli"] == batch["cli"] == {"before": previous, "current": current}
    assert len(data["dng"]) == 64 and data["dng"] == batch["dng"]
    examples = cases()
    tests = data["cases"]
    assert len(tests) == 31 and tests.keys() == examples.keys()
    renamed = {"alias", "libraw", "mixto", "yml", "alias-otros", "libraw-otros"}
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
    assert all(t["before"] == t["current"] for t in tests.values())
    invalid = wrong | {"nivel", "blanco"}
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
            assert b == c and a["stdout"] != c["stdout"]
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
            assert old["code"] == 2 and new["code"] == 2 and new["files"] == {}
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
        assert old["code"] == 0
        assert old["proof"]["current"] == old["proof"]["python"]
        assert old["recipe"] == new["recipe"] and old["wb"] == new["wb"]
        for path in new["files"]:
            if path.endswith(".tiff"):
                assert old["files"][path] == new["files"][path]
    print(
        folder.name,
        "· 31 recetas, 16 idénticas y 20 pares de TIFF exactos. Ocho lotes con Proof verificado y tres rechazados sin publicar archivos.",
    )
    return len(renamed | wrong)


def design(folder):
    from mandos.comprobar import PANELS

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
    ) == (132 if win else 133)
    assert set(desktop["nef"]) == {
        "editor::profiles::tests::selected_raw_clipboard_preserves_target_measurements_and_source",
        "editor::transfer::tests::saved_raw_settings_keep_target_history_and_reject_a_changed_input",
    }
    assert not set(desktop["normal"]) & set(desktop["nef"])
    prior_gui = read(old / "escritorio.json")
    shared = {
        "white_balance::tests::decoder_and_session_read_the_same_channels_without_truncation"
    }
    assert set(desktop["normal"]) - set(prior_gui["normal"]) == shared | {
        "editor::cache::neighbour_tests::cached_raw_requires_the_requested_source_and_full_decode_recipe",
        "photo::queue::white_balance_tests::standard_output_interprets_numeric_strings_but_never_hides_invalid_channels",
    }
    assert set(prior_gui["normal"]) - set(desktop["normal"]) == {
        "editor::cache::neighbour_tests::remembered_preview_is_scoped_to_source_content_and_display_settings"
    }
    tests = read(folder / "consola.json")
    assert tests["clippy"] and len(tests["tests"]) == (64 if win else 65)
    assert set(tests["tests"]) == set(read(old / "consola.json")["tests"]) | shared
    design(folder)
    original = read(old / "actual.json")
    new = read(folder / "actual.json")
    assert original.keys() == new.keys()
    for k, row in original.items():
        a, b = row["python"], row["rust"]
        assert a["status"] == b["status"] == new[k]["rust"]["status"]
        assert a["stderr"] == b["stderr"] and a["changed"] == b["changed"] == []
        assert (a == b) == (new[k]["python"] == new[k]["rust"])
    return (
        history.earlier.direct(folder),
        balances(folder, previous["cli"], current["cli"]),
        sessions(folder, current["cli"]),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packages", action="store_true")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    sources()
    check_sessions()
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
    assert differences == [(5, 15, 2), (4, 15, 2)]
    rows = list(frames())
    assert len(rows) == 96 and sum(not r[-1] for r in rows) == 16
    if args.packages:
        lab.viewer.check(RELEASE / lab.HTML, rows)
        lab.check_gallery(RELEASE / lab.HTML, HERE / "results")
        lab.galeria.render(RELEASE / lab.galeria.GALLERY)
        lab.pantallas.HERE = prior.prior.OLD
        lab.pantallas.render(RELEASE / lab.pantallas.HTML)
    if args.strict and (
        any(n for pair in differences for n in pair) or any(row[-1] for row in rows)
    ):
        print(
            "Pendientes de revisión las sesiones, las recetas, los informes, los mensajes, las salidas y el diseño en Windows y Ubuntu."
        )
        return 1
    return 0


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O.")
    raise SystemExit(main())
