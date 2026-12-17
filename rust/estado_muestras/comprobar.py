"""Verifica la vigencia de las mediciones, sus archivos, el visor y los paquetes."""

import argparse
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
OLD = RUST / "historial_receta"
RELEASE = RUST / "target/estado-muestras-xioc_oi6"
sys.path[:0] = [str(RUST), str(RUST.parent)]
from archivo_visor import comprobar as visor
from estado_muestras import cobertura as dashboard
from estado_muestras import comparar
from marcadores_lab import comprobar as markers

previous_run = visor.previous_run
RAW_CONTROLS = previous_run.RAW_CONTROLS

read, digest, manifest = previous_run.read, previous_run.digest, previous_run.manifest
pkg, lab, last = previous_run.pkg, previous_run.lab, previous_run.last
check, MANUALS = previous_run.check, previous_run.MANUALS


def sources():
    assert (
        digest(OLD / "SHA256SUMS")
        == "665b6e54f2820e1ac64ac7e3d27dc020fb7d8a06ac6a6dd05795963799a6ad29"
    )
    for directory in (HERE, OLD):
        pkg.prior.receipts(directory, manifest(directory / "SHA256SUMS"))
    old, now = (read(d / "sources.json") for d in (OLD, HERE))
    assert len(now) == 953 and now.keys() == old.keys() | {
        "rust/historial_receta/SHA256SUMS"
    }
    assert {p for p in old if old[p] != now[p]} == {
        "rust/desktop/src/editor.rs",
        "rust/desktop/src/tests.rs",
        "rust/desktop/src/samples.inc",
        "rust/desktop/src/samples.h",
        "rust/desktop/src/editor/white.rs",
        "rust/desktop/src/editor/samples.rs",
        "rust/desktop/src/widgets.cpp",
        "rust/README.md",
        "rust/HANDOFF.md",
    }
    pkg.prior.receipts(RUST.parent, now)


def check_x11(folder, current, original):
    folder = folder / "teclado-muestras"
    data = read(folder / "x11.json")
    assert data["original"] == original and data["desktop"] == current["desktop"]
    assert (
        data["icc"]
        == "45150dedf2140a39e86f134515849e7bffcac33f1b65729ff00aa2aba9519ddc"
    )
    steps = data["steps"]
    assert steps.keys() == {"original", "undo", "redo", "dark", "reopen"}
    light, dark = steps["original"], steps["dark"]
    assert light == steps["undo"] and dark == steps["redo"] == steps["reopen"]
    assert light["ev"] == 0 and dark["ev"] == -2
    assert light["lab"] != dark["lab"] and dark["rgb"] == [x / 4 for x in light["rgb"]]
    assert data["frames"].keys() == {f"{k}.png" for k in steps}
    for name, state in steps.items():
        assert state["status"] == "ok" and (state["x"], state["y"]) == (65, 53)
        path = folder / (name + ".png")
        assert digest(path) == data["frames"][path.name]
        with Image.open(path) as image:
            assert image.size == (1366, 858) and image.format == "PNG"
            image.verify()


def check_panel(folder, kind):
    stages = {"original", "painted", "ready", "superseded", "last"}
    for part in ("table", "plot"):
        size = None
        for stage in stages:
            paths = [
                folder / "panel" / kind / build / f"{stage}-{part}.png"
                for build in ("anterior", "actual")
            ]
            for path in paths:
                with Image.open(path) as image:
                    if size is None:
                        size = image.size
                    assert image.format == "PNG" and image.size == size
                    image.verify()
            with Image.open(paths[0]) as before, Image.open(paths[1]) as after:
                different = ImageChops.difference(
                    before.convert("RGB"), after.convert("RGB")
                ).getbbox()
                if stage in ("painted", "superseded"):
                    assert different
                elif folder.name == "linux" and part == "table" and stage != "original":
                    # A row boundary shifts on X11. Preserve the discrepancy, including the count.
                    assert different == (
                        (6, 40, 218, 90) if kind == "tiff" else (6, 68, 218, 89)
                    )
                    r, g, b = ImageChops.difference(
                        before.convert("RGB"), after.convert("RGB")
                    ).split()
                    count = sum(
                        ImageChops.lighter(r, ImageChops.lighter(g, b)).histogram()[1:]
                    )
                    assert (
                        count
                        == {
                            "tiff": {"ready": 2623, "last": 2526},
                            "dng": {"ready": 1156, "last": 1220},
                        }[kind][stage]
                    )
                else:
                    assert different is None


def check_values(folder, previous, current):
    observed = {}
    pending = {"changed", "painted", "measuring", "second", "superseded", "leaving"}
    final = {"original", "ready", "undo", "redo", "last", "return", "end", "cold"}
    for kind in ("tiff", "dng"):
        raw = kind == "dng"
        name = "Carta.dng" if raw else "Borde.tiff"
        beta, old, new = [
            read(folder / f"{v}-{kind}.json") for v in ("beta", "anterior", "actual")
        ]
        assert (
            beta["input"]
            == old["input"]
            == new["input"]
            == (
                "4dc3af94d45547c0d287dec42ff7f3b8fad771b2edf0deededabd7a03a781832"
                if raw
                else "bc2d4bf3984f93c45f7531dcd63e56900a1ca878d2947817c978870b59263632"
            )
        )
        assert (
            beta["other"]
            == old["other"]
            == new["other"]
            == "8efd5b05440134c5f9201b258260513424484e791f43f4c9a8714dfb7dd8055a"
        )
        for data, build in [(old, previous), (new, current)]:
            assert data["cli"] == build["cli"] and data["desktop"] == build["desktop"]
            assert len(bytes.fromhex(data["probe"])) == 32
        assert old["probe"] != new["probe"]
        base, before, rows = [d["states"] for d in (beta, old, new)]
        assert rows.keys() == before.keys() == pending | final | {"away"}
        assert base.keys() == rows.keys() - {"painted", "measuring", "leaving"}
        assert {k for k, r in base.items() if r["table"] != rows[k]["table"]} == (
            {"undo", "redo", "last"} if raw else {"last", "return"}
        )
        assert {k for k, r in base.items() if r["slider"] != rows[k]["slider"]} == (
            set() if raw else {"return"}
        )
        assert {k for k, r in base.items() if r["caption"] != rows[k]["caption"]} == {
            "undo",
            "redo",
            "second",
            "superseded",
            "last",
        }
        for k in ("last", "undo", "redo") if raw else ("last",):
            assert all(r[6:8] == ["pendiente"] * 2 for r in base[k]["table"])
        assert "actualizadas" in before["superseded"]["caption"]
        assert "actualizadas" not in rows["superseded"]["caption"]
        assert before["cold"]["disk"][0]["rgb"] != before["cold"]["samples"][0]["rgb"]
        assert before["cold"]["disk"] != before["original"]["disk"]
        assert rows["changed"]["rendering"] and rows["painted"]["scheduled"]
        assert all(rows[k]["sampling"] for k in ("measuring", "second", "leaving"))
        assert rows["superseded"]["rendering"]
        ev = {
            "original": 0,
            "undo": 0,
            "ready": -75,
            "redo": -75,
            "last": -125,
            "return": -50,
            "end": -100,
            "cold": -100 if raw else 0,
        }
        # Check linear exposure from the initial read, independently of the app's serializer.
        initial = np.array(
            [s["rgb"] for s in rows["original"]["samples"]], dtype=np.float32
        )
        assert initial.shape == (2, 3)
        for k, r in rows.items():
            assert len(bytes.fromhex(r["rgb"])) == 32 and r["rgb"] == before[k]["rgb"]
            assert r["origin"] == new["input"]
            if not raw:
                assert r["disk"] == rows["original"]["disk"] and r["ev"] is None
            if k == "away":
                assert r["view"] == "Otra.tiff" and r["markers"] == 0
                assert not r["samples"] and not r["table"] and not r["cards"]
                continue
            assert r["view"] == name and r["markers"] == len(r["samples"]) == 2
            sample = r["samples"][0]
            assert (
                sample["marker_manual"] is True and sample["marker_color"] == "#ff00ff"
            )
            assert sample["name"] == "Luz" and sample["note"] == "Contraste de control"
            assert all(s["reading_status"] == "ok" for s in before[k]["samples"])
            assert len(r["table"]) == len(r["summary"]) == len(r["cards"]) == 2
            assert all(len(t) == 15 for t in r["table"])
            if k in pending:
                assert all(s["reading_status"] == "pending" for s in r["samples"])
                assert all(t[6:] == ["pendiente"] * 2 + ["--"] * 7 for t in r["table"])
                assert all(s[1] == "0" and s[2:7] == ["--"] * 5 for s in r["summary"])
                assert all(
                    c[2] == "RGB pendiente | Lab pendiente | C* --" for c in r["cards"]
                )
                assert "Lecturas pendientes de recálculo" in " ".join(r["plot"].split())
            else:
                assert not (r["rendering"] or r["scheduled"] or r["sampling"])
                assert r["slider"] == ev[k]
                assert all(s["reading_status"] == "ok" for s in r["samples"])
                assert all(
                    s[1] == "1" and s[2:4] == t[6:8]
                    for s, t in zip(r["summary"], r["table"], strict=True)
                )
                assert "pendientes" not in r["plot"]
                actual = np.array([s["rgb"] for s in r["samples"]], dtype=np.float32)
                expected = np.clip(initial * np.float32(2 ** (ev[k] / 100)), 0, 1)
                assert np.array_equal(actual, expected), (kind, k, actual, expected)
            if raw and (k in final or k in ("measuring", "leaving")):
                assert r["disk"] == r["samples"] and r["ev"] == (
                    r["slider"] / 100 or None
                )
        assert all(before[k]["table"] == rows[k]["table"] for k in final)
        cold = rows["cold"]
        for s, t in zip(cold["samples"], cold["disk"], strict=True):
            assert s["rgb"] == t["rgb"] and s["lab"] == t["lab"]
        if not raw:
            assert base["cold"]["samples"][0]["marker_color"] == "#383899"
            assert cold["samples"][1]["marker_color"] == "#edb493"
            assert cold["disk"][1]["marker_color"] == "#edb494"
        saved = new["saved"]["cold"]
        assert saved == new["saved"]["edit"]
        assert saved["source"] == new["input"] and saved["rows"] == rows["end"]["disk"]
        assert saved["schema"] == "org.probatia.probraw.color-samples.v1"
        assert saved["reference"] == "Conjunto 1" and saved["ev"] == (
            -1 if raw else None
        )
        check_panel(folder, kind)
        if raw and folder.name == "linux":
            check_x11(folder, current, new["input"])
        observed[kind] = {
            k: (r["table"], r["summary"], r["cards"], r["slider"], r["caption"])
            for k, r in rows.items()
        }
    print(
        folder.name,
        "· 12 estados en espera, 84 componentes RGB y dos reaperturas verificados. Cinco estados de la tabla difieren de la beta.",
    )
    return observed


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
            assert counts[2] == {"deb1": 149729, "deb2": 149730}[folder.name]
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
        "editor::tests::measurements_survive_invalid_or_unchanged_edits_but_not_real_changes",
        "editor::tests::measurements_wait_for_the_edited_pixels_and_follow_undo",
        "editor::tests::measurements_tiff_only_persists_annotation_history_not_temporary_exposure",
    }
    assert set(tests["normal"]) == set(past["normal"]) | added
    assert len(set(tests["normal"])) == len(tests["normal"]) == (158 if win else 160)
    assert set(tests["normal"]).isdisjoint(tests["nef"])
    earliest = next(
        iter(read(RUST / "informes_qa/results" / system / "packages.json").values())
    )["run"]
    inputs = visor.selection(folder, earliest, current)
    if not win:
        visor.mouse(folder, earliest, current, inputs)
    markers.design(folder)
    previous_run.paired(folder, previous["desktop"], current["desktop"])
    return inputs, check_values(folder, previous, current)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packages", action="store_true")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    sources()
    assert (HERE / "cobertura.html").read_text("utf8") == dashboard.render()
    assert (HERE / "comparar.html").read_text("utf8") == comparar.render()
    assert read(HERE / "results/visor.json") == {
        "results": [{"width": w, "count": 20, "pics": 80} for w in (1440, 390)],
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
            "Pendientes de revisión el restablecimiento de RAW, la ruta de la receta, los marcadores, las lecturas tras cambios rápidos, el retorno a TIFF, la selección de imágenes y las diferencias funcionales y visuales previas en Windows y Ubuntu."
        )
        return 1
    return 0


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O.")
    raise SystemExit(main())
