"""Comprueba las rutas, los artefactos y las diferencias con la beta."""

import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
OLD = RUST / "parches"
sys.path[:0] = [str(HERE), str(RUST), str(RUST.parent)]
from manual_nativo.documentos import MANUALS, check
from parches import comprobar as earlier

prior = earlier.prior
last, lab, pkg, history = prior.last, prior.lab, prior.pkg, prior.history
read, digest, manifest, EMPTY = prior.read, prior.digest, prior.manifest, prior.EMPTY
RELEASE = RUST / "target/rutas-uxvzpcu9"


def sources():
    for folder in (
        HERE,
        OLD,
        earlier.OLD,
        prior.OLD,
        prior.prior.OLD,
        last.OLD,
        last.batch.HERE,
    ):
        pkg.prior.receipts(folder, manifest(folder / "SHA256SUMS"))
    assert (
        digest(OLD / "sources.json")
        == "60f612b26d4bb8ccb4f6fc4a9b95f84918d3320eeaca9d641a91edefd2fa15d9"
    )
    old, now = read(OLD / "sources.json"), read(HERE / "sources.json")
    assert len(now) == 938 and now.keys() == old.keys() | {
        "rust/parches/SHA256SUMS",
    }
    assert {k for k in old if old[k] != now[k]} == {
        "rust/README.md",
        "rust/HANDOFF.md",
        "rust/desktop/src/browser.rs",
        "rust/desktop/src/direct.inc",
        "rust/desktop/src/filmstrip.inc",
        "rust/desktop/src/main.rs",
        "rust/desktop/src/session.rs",
        "rust/desktop/src/widgets.cpp",
    }
    pkg.prior.receipts(RUST.parent, now)


def trials(folder, cli):
    doc = read(folder / "rutas.json")
    win = folder.name == "windows"
    assert doc["cli"] == cli
    series = doc["series"]
    origins = {
        "raw": "01_ORG",
        "charts": "01_ORG",
        "exports": "02_DRV",
        "config": "00_configuraciones",
        "profiles": "00_configuraciones/profiles",
        "work": "00_configuraciones/work",
    }
    actions = {"lista", "rapida", "doble", "leyendo"}
    names = {"vacio", "preferir", "recargar", *actions, *origins}
    exports = {name + "-1" for name in actions} | {"doble-2"}
    expected = {
        "betaU": set() if win else exports,
        "betaN": exports,
        "previaU": set(),
        "previaN": set(),
        "previaC": exports - {"leyendo-1"},
        "pruebaU": exports,
        "pruebaN": exports,
        "actualC": exports,
        "actualCancel": set(),
    }
    assert series.keys() == expected.keys()
    control = series["actualC"]
    proofs = set()
    assert len({f["file"] for f in control["files"].values()}) == 5
    assert len({f["pixels"] for f in control["files"].values()}) == 5
    prompt = [["Info", "Selecciona uno o más archivos para el lote."]]
    for tag, sd in series.items():
        states, inputs, files = sd["states"], sd["input"], sd["files"]
        assert files.keys() == expected[tag]
        assert (
            len(inputs)
            == len(set(inputs.values()))
            == (4 if tag == "actualCancel" else 15)
        )
        for v in states.values():
            assert v["queue"] == 0 and v["key"] == v["triggered"] and v["key"] in (0, 1)
            if "image" in v:
                assert len(v["image"]["pixels"]) == 64
        if tag == "actualCancel":
            assert states.keys() == {"cambio", "fallo", "recuperada"}
            for key, v in states.items():
                assert v["key"] == int(v["read"]) == int(key != "recuperada")
                assert (
                    not v["prompts"]
                    and "relative_report" not in v
                    and v["report_sha256"] == EMPTY
                )
                assert v["active"] == v["selected"]
            assert states["cambio"]["active"].endswith("/cambio-2.png")
            assert not states["fallo"]["active"] and "image" not in states["fallo"]
            assert states["recuperada"]["active"].endswith("/recuperada-1.png")
            continue
        assert states.keys() == names
        assert inputs == series["pruebaN" if tag.endswith("N") else "actualC"]["input"]
        assert {k for k, v in states.items() if v["read"]} == {"leyendo"}
        assert states["vacio"]["prompts"] == prompt
        assert {k for k, v in states.items() if v["key"]} == (
            {"vacio", *actions} - ({"leyendo"} if tag.startswith("previa") else set())
        )
        if tag in {"previaN", "previaU"}:
            assert all(not states[key]["active"] for key in origins)
            assert states["recargar"]["folder"].startswith("raw/")
            assert all(
                states[key]["prompts"] == prompt for key in actions - {"leyendo"}
            )
            assert not any("relative_report" in v for v in states.values())
            continue
        if tag == "previaC":
            assert (
                states["leyendo"]["report_sha256"] == states["doble"]["report_sha256"]
            )
        if tag.startswith("beta"):
            assert states["doble"]["active"].startswith("raw/")
            assert states["doble"]["selected"].startswith("01_ORG/")
        if tag in {"pruebaU", "pruebaN", "actualC"}:
            for key, v in states.items():
                prefix = origins.get(
                    key, "raw" if key in {"preferir", "vacio", "leyendo"} else "01_ORG"
                )
                suffix = "Serie n " if tag.endswith("N") else "Serie ñ "
                assert v["folder"] == prefix + "/" + suffix + key
                assert v["count"] == len(v["paths"]) == (2 if key == "doble" else 1)
                assert v["paths"] == v["tips"] and all(
                    f in inputs and f.startswith(v["folder"] + "/") for f in v["paths"]
                )
                assert (
                    v["active"]
                    == v["selected"]
                    == ("" if key in {"vacio", "recargar"} else v["paths"][0])
                )
                assert v["prompts"] == (prompt if key == "vacio" else [])
                assert ("relative_report" in v) == (key in actions)
                assert ("image" in v) == bool(v["active"])
                if key not in actions:
                    continue
                report = v["relative_report"]
                assert not report["errors"] and report["input_files"] == v["count"]
                assert sorted(it["source"] for it in report["outputs"]) == sorted(
                    v["paths"]
                )
                for it in report["outputs"]:
                    assert it["output"] == "02_DRV/" + Path(it["source"]).stem + ".tiff"
                    assert it["raw_sidecar"] == it["source"] + ".probraw.json"
                    assert it["proof"] == it["output"] + ".probraw.proof.json"
        for key, f in files.items():
            ref = control["files"][key]
            assert (f["file"], f["pixels"], f["brightness"]) == (
                ref["file"],
                ref["pixels"],
                0.45,
            )
            assert len(f["proof"]) == 64 and f["proof"] not in proofs
            proofs.add(f["proof"])
            source = next(
                h for n, h in inputs.items() if n.endswith("/" + key + ".dng")
            )
            for test, rc, status in (("actual", 0, "ok"), ("different", 2, "failed")):
                r = f[test]
                assert r["signature_valid"] and (r["code"], r["status"]) == (rc, status)
                assert (r["source"] == source) == (test == "actual") and r[
                    "source"
                ] in inputs.values()
                assert len(r["stdout"]) == 64
    for a, b in (("betaU", "pruebaU"), ("betaN", "pruebaN"), ("actualC", "pruebaU")):
        x, y = [series[t]["states"] for t in (a, b)]
        failed = actions if win and a == "betaU" else set()
        assert {
            k
            for k in names
            if x[k].get("relative_report") != y[k].get("relative_report")
        } == failed
        assert {
            k for k in names if x[k]["report_sha256"] != y[k]["report_sha256"]
        } == actions
        assert sum("image" in v for v in x.values()) == 11
        assert {
            k
            for k in names
            if x[k].get("image", {}).get("pixels")
            != y[k].get("image", {}).get("pixels")
        } == failed
        for k in failed:
            report = x[k]["relative_report"]
            assert not report["outputs"] and len(report["errors"]) == (
                2 if k == "doble" else 1
            )
            assert all(
                "Input/output error" in item["error"] for item in report["errors"]
            )
    assert len(proofs) == (24 if win else 29)
    print(
        folder.name,
        "· Seis carpetas recuperadas y 15 TIFF de Rust comprobados.",
        len(proofs),
        "Proof correctos y otros tantos controles negativos.",
    )
    return len(proofs)


def keyboard(folder):
    from PIL import Image, ImageChops

    for stage in ("deb1", "deb2"):
        where = folder / stage / "teclado"
        for tab in ("sesion", "ajustar", "cola"):
            with (
                Image.open(where / ("python-" + tab + ".png")) as a,
                Image.open(where / ("rust-" + tab + ".png")) as b,
            ):
                assert a.size == b.size == (1440, 900)
                diff = ImageChops.difference(a.convert("RGB"), b.convert("RGB"))
                assert (diff.getbbox() is not None) == (tab == "ajustar")
                assert not diff.crop((535, 355, 885, 465)).getbbox()


def paired(folder, before, after):
    pairs = read(folder / "parejas.json")
    visual = read(folder / "visual.json")
    assert pairs.keys() == {"1800x1020", "1440x900", "1366x768", "1280x700"}
    changed = 0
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
        for file, s in entry["frames"].items():
            assert bool(s["pixels"]) == bool(s["bounds"]) == (s["before"] != s["after"])
            if not s["pixels"]:
                continue
            changed += 1
            left, top, right, bottom = s["bounds"]
            ext = size if file.startswith("compact/") else entry["actual"]
            width, height = map(int, ext.split("x"))
            if top < height - 20:
                assert (
                    file.endswith("native3.png")
                    and s["pixels"] == 5408
                    and (left, right) == (300, 440)
                    and bottom - top <= 134
                )
            else:
                assert s["pixels"] <= 750 and (right <= 200 or left >= width - 56)
    assert changed == (9 if folder.name == "windows" else 10)
    print(
        folder.name,
        "· Se conservan las 25 posiciones de Rust por tamaño.",
        48 - changed,
        "de 48 capturas idénticas a la versión anterior.",
    )


def design(folder):
    from mandos.comprobar import PANELS

    scenes = read(folder / "visual.json")
    old = read(earlier.OLD / "results" / folder.name / "visual.json")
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
        assert set(scene["differences"]) == PANELS | (
            {"dir_tree"} if folder.name == "windows" else set()
        )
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
        assert difference == (
            [0, 16, 0, -16] if folder.name == "windows" else [0, 0, 0, 0]
        )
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
    assert current["cli"] == previous["cli"]
    lines = read(folder / "autonomia.json")
    assert lines == read(old / "autonomia.json")
    assert "Native matches: 40/40 (20 successful, 20 expected errors)" in lines
    assert sum("all 4 files matched byte for byte" in line for line in lines) == 8
    assert sum("exact saved session" in line for line in lines) == 6
    assert (
        f"Standalone checks passed with {5 if win else 8} pinned libraries and 23 command switches"
        in lines
    )

    assert current["desktop"] != previous["desktop"]
    original = earlier.OLD / "results" / system
    baseline = next(iter(read(original / "packages.json").values()))["run"]["cli"]
    tests = read(folder / "escritorio.json")
    new = set(tests["normal"])
    assert tests["clippy"] and len(new) == len(tests["normal"]) == (134 if win else 136)
    additions = {
        "browser::tests::moved_folders_preserve_the_whole_relative_path",
        "browser::tests::relocation_never_shadows_an_entry_or_leaves_the_project",
    }
    if not win:
        additions.add(
            "browser::tests::relocation_does_not_follow_a_link_out_of_the_session"
        )
        keyboard(folder)
    assert new == set(read(original / "escritorio.json")["normal"]) | additions
    design(folder)
    paired(folder, previous["desktop"], current["desktop"])
    return (
        history.earlier.direct(old),
        prior.balances(old, baseline, current["cli"]),
        earlier.patches(old, baseline, current["cli"]),
        trials(folder, current["cli"]),
    )


def systems():
    summary = read(HERE / "results/sistemas.json")
    assert set(summary) == {"lista-1", "rapida-1", "leyendo-1", "doble-1", "doble-2"}
    stages = {}
    for system, other, label in (
        ("windows", "linux", "windows_ubuntu"),
        ("linux", "windows", "linux_windows"),
    ):
        folder = HERE / "results" / system
        measures = read(folder / "rutas.json")
        simple = measures["series"]["pruebaN"]
        crossed = read(folder / "cruce.json")
        stage = read(folder / "etapas.json")
        assert measures["cli"] == crossed["cli"] == stage["cli"]
        stages[system] = stage["scenes"]
        x = crossed["trial"]
        assert simple["input"] == x["input"]
        assert simple["states"].keys() == x["states"].keys()
        for k, v in simple["states"].items():
            assert v.keys() == x["states"][k].keys()
            assert {t for t in v if v[t] != x["states"][k][t]} == (
                {"report_sha256"} if "relative_report" in v else set()
            )
        assert x["files"].keys() == stage["scenes"].keys() == summary.keys()
        icc = "tools/argyll/ref/ProPhoto.icm"
        local = manifest(folder / "payload.sha256")[icc]
        assert (
            crossed["icc"]
            == manifest(HERE / "results" / other / "payload.sha256")[icc]
            != local
        )
        for key, result in summary.items():
            orig, changed = simple["files"][key], x["files"][key]
            rec = stage["scenes"][key]
            for side, export, profile in (
                (system, orig, local),
                (label, changed, crossed["icc"]),
            ):
                expected = {
                    "tiff": export["file"],
                    "icc": profile,
                    "recipe": rec["recipe"],
                    "pixels": export["pixels"],
                }
                assert result["data"][side] == expected
            for test, status, code in (("actual", "ok", 0), ("different", "failed", 2)):
                r = changed[test]
                assert r["signature_valid"] and (r["code"], r["status"]) == (
                    code,
                    status,
                )
                assert r["source"] == orig[test]["source"]
            assert rec["source"] == orig["actual"]["source"]
            assert changed["proof"] != orig["proof"] and changed["file"] != orig["file"]
            assert (
                rec["curva"]["image"]["pixels"] == changed["pixels"] == orig["pixels"]
            )
            assert rec["curva"]["camera"] == rec["lineal"]["camera"]
            assert all(
                rec[step]["code"] == 0 and rec[step]["stderr"] == EMPTY
                for step in ("curva", "lineal")
            )
    none = {"pixels": 0, "max": [0, 0, 0], "sum": 0}
    count = 0
    for key, result in summary.items():
        a, b = stages["windows"][key], stages["linux"][key]
        assert (a["source"], a["recipe"]) == (b["source"], b["recipe"])
        for step in ("curva", "lineal"):
            assert (
                a[step]["recipe"] == b[step]["recipe"]
                and a[step]["camera"] == b[step]["camera"]
            )
            assert a[step]["image"]["pixels"] != b[step]["image"]["pixels"]
        diff = result["comparisons"]
        assert diff["sensor"] == diff["windows_local"] == diff["linux_local"] == none
        assert diff["default"] == diff["both_windows"] == diff["both_linux"]
        assert diff["linear"]["max"] == [1, 1, 1] and diff["default"]["max"] == [
            4,
            3,
            4,
        ]
        assert diff["linear"]["pixels"] == diff["default"]["pixels"]
        count += diff["default"]["pixels"]
    assert count == 142905
    print(
        "Cinco auditorías de cámara idénticas. En ProPhoto difieren 142.905 píxeles entre Windows y Ubuntu con ambos perfiles."
    )
    return count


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
    assert differences == [(5, 15, 48, 24), (4, 15, 48, 29)]
    drift = systems()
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
        or any(n for pair in differences for n in pair[:3])
        or any(row[-1] for row in rows)
    ):
        print(
            "Pendientes de revisión las rutas, los lotes, las muestras, los perfiles ICC, las diferencias de ProPhoto entre sistemas, las sesiones, las recetas, los informes, los mensajes, las salidas y el diseño en Windows y Ubuntu."
        )
        return 1
    return 0


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O.")
    raise SystemExit(main())
