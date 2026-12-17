"""Verify explorer behaviour, images, packaged files and the full direct comparison."""

import argparse
import sys
from pathlib import Path

from PIL import Image, ImageChops

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
sys.path[:0] = [str(RUST), str(RUST.parent)]
from manifiestos import comprobar as baseline
from manual_nativo.comprobar import installed_files, modes
from manual_nativo.documentos import MANUALS, check

OLD = baseline.HERE
RELEASE = RUST / "target/unidades-pwpsuxcg"
read, digest, manifest = baseline.read, baseline.digest, baseline.manifest
pkg, lab, prior, history = baseline.pkg, baseline.lab, baseline.prior, baseline.history
FULL = "Explorador de unidades y carpetas"


def sources():
    for path in (HERE, OLD, baseline.OLD):
        pkg.prior.receipts(path, manifest(path / "SHA256SUMS"))
    assert (
        digest(OLD / "sources.json")
        == "f07678bc71e2e3817df487a9cb53abbaca70394a094504a728285ef7a898b7e7"
    )
    before, now = read(OLD / "sources.json"), read(HERE / "sources.json")
    assert len(now) == 929 and now.keys() == before.keys() | {
        "rust/manifiestos/SHA256SUMS"
    }
    assert {k for k in before if before[k] != now[k]} == {
        "rust/README.md",
        "rust/HANDOFF.md",
        "rust/desktop/src/widgets.cpp",
    }
    pkg.prior.receipts(RUST.parent, now)


def explorer(folder, previous_run, current):
    ids = [
        1800,
        1440,
        1366,
        1280,
        1100,
        1024,
        215,
        235,
        260,
        280,
        300,
        320,
        340,
        450,
        620,
        280,
    ]
    initial = ["Antes", "Retirar"]
    after_mouse = ["Después", "Nueva ñ"]
    chart = digest(RUST.parent / "testdata/charts/synthetic_colorchecker.tiff")
    records = {}
    for side in ["beta", "anterior", "actual"]:
        fixed = side == "actual"
        report = records[side] = read(folder / side / "prueba.json")
        assert report["chart"] == chart and report["clicks"] == 10
        assert report["side"] == ("python" if side == "beta" else "rust")
        if side != "beta":
            assert report["cli"] == current["cli"] == previous_run["cli"]
            assert report["desktop"] == (current if fixed else previous_run)["desktop"]
            assert report["probe"] != report["desktop"] and len(report["probe"]) == 64
            assert (
                report["selectionAtStart"] == report["selectionModels"]
                and report["models"] == 1
            )
            assert report["restored"] and report["missing"] == {
                "folder": True,
                "root": True,
                "removed": fixed,
                "notice": fixed,
            }
            assert all(report[k] is fixed for k in ["removed", "independent", "wrap"])
        states = report["tree"]
        assert states.keys() == {"initial", "pending", "mouse", "keyboard", "repeat"}
        for state, observed in states.items():
            children = initial
            if fixed and state in ("keyboard", "repeat"):
                children = ["Antes"]
            if fixed and state == "mouse":
                children = after_mouse
            assert observed == {
                "root": sorted(children + ["Originales", "Otra"]),
                "child": children,
                "other": ["Anterior"],
                "expanded": True,
                "otherExpanded": True,
                "selection": True,
                "photo": True,
                "folder": True,
                "drives": 1,
            }, (side, state, observed)
        rows = report["sizes"]
        assert [row["index"] for row in rows] == ids
        assert all(row["hits"] == 18 and row["needed"] > 0 for row in rows)
        clipped = sum(row["refresh"][2] < row["needed"] for row in rows)
        assert clipped == (0 if fixed else 13 if folder.name == "windows" else 14)
        if fixed:
            assert {r["heading"] for r in rows} == {FULL, "Explorador"}
            for row in rows:
                assert (
                    row["headingWidth"] + 24 <= row["page"][2]
                    and row["fullName"]
                    and row["rootTip"]
                )
                px, py, pw, ph = row["page"]
                for control in ("drives", "refresh", "folder", "tree"):
                    x, y, w, h = row[control]
                    assert (
                        px <= x
                        and py <= y
                        and x + w <= px + pw
                        and y + h <= py + ph
                        and w > 0
                        and h > 0
                    ), (row, control)
                dx, dy, dw, dh = row["drives"]
                x, y, w, h = row["refresh"]
                assert dx + dw <= x or dy + dh <= y
                assert row["tree"][3] >= 260
        else:
            assert all(r["heading"] == FULL for r in rows)
            assert any(r["headingWidth"] + 8 > r["page"][2] for r in rows)
        for width in (215, 280, 450):
            path = folder / side / f"panel-{width}.png"
            with Image.open(path) as img:
                assert img.format == "PNG" and img.width == next(
                    r["page"][2] for r in rows if r["index"] == width
                )
                img.verify()
    assert records["beta"]["tree"] == records["anterior"]["tree"]
    assert records["actual"]["probe"] != records["anterior"]["probe"]
    print(
        folder.name,
        "· Actualización con ratón y teclado. Se conservan la foto y la selección. Botón completo en 16 de 16 disposiciones.",
    )


def keyboard(folder, keys):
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
            assert list(diff.getbbox()) == info["bounds"] == [50, 176, 1436, 874]
            # Keep the whole image in the strict comparison. Separately
            # locate the two groups of changes and test the centre.
            assert diff.crop((0, 0, 285, 900)).getbbox() == (50, 176, 276, 284)
            assert diff.crop((285, 0, 1066, 900)).getbbox() is None
            panel = diff.crop((1066, 0, 1440, 900))
            assert panel.getbbox() == (0, 192, 370, 874)
            r, g, b = panel.split()
            assert (
                sum(ImageChops.lighter(r, ImageChops.lighter(g, b)).histogram()[1:])
                == {"deb1": 149628, "deb2": 149627}[folder.name]
            )
            assert info["pixels"] > 0
        else:
            assert (
                info["pixels"] == 0
                and info["bounds"] is None
                and diff.getbbox() is None
            )
    print(
        "Ubuntu · Ctrl+R abre el mismo diálogo en las tres pestañas. La captura de Ajustar difiere en el explorador y en el panel derecho."
    )


def install(root, package, archive, files):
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
            == read(OLD / "results/linux/deb1/result.json")["user_before"]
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
        keyboard(folder, data["keyboard"])
        reports.append(data)
    assert reports[0]["installed"] == reports[1]["installed"]
    if archive:
        assert installed_files(archive) == tree
        modes(archive, files)
    print(
        "Ubuntu · Dos ciclos completos de dpkg con 236 archivos y enlaces en cada instalación. Se conserva la discrepancia de Ctrl+R."
    )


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
        assert set(scene["differences"]) == PANELS | {"dir_tree"}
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
        offset = 32 if folder.name == "windows" else 30
        assert [
            a - b
            for a, b in zip(
                scene["native"]["dir_tree"], scene["python"]["dir_tree"], strict=True
            )
        ] == [0, offset, 0, -offset]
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
    payload, base = [manifest(d / "payload.sha256") for d in (folder, old)]
    assert base.keys() == payload.keys() and {
        k for k in base if base[k] != payload[k]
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
    if win and packages:
        setup = (RELEASE / pkg.SETUP).read_bytes()
        assert setup[:2] == b"MZ" and b"Inno Setup Setup Data (6.7.0)" in setup
    if not win:
        files = {**payload, "SHA256SUMS": current["manifest"]}
        if packages:
            pkg.debian(RELEASE / pkg.DEB, files, folder / "control")
        install(folder, records["deb"], RELEASE / pkg.DEB if packages else None, files)
        prior.account(folder)
    checks = read(folder / "pruebas.json")
    tests = checks["tests"]
    assert checks["clippy"] and len(tests) == len(set(tests)) == 54
    assert sum(t.startswith("develop::outputs::tests::") for t in tests) == 3
    assert sum(t.startswith("batch::reservation_tests::") for t in tests) == (
        1 if win else 2
    )
    lines = checks["release"]
    assert "Native matches: 40/40 (20 successful, 20 expected errors)" in lines
    assert sum("all 4 files matched byte for byte" in line for line in lines) == 8
    assert sum("exact saved session" in line for line in lines) == 6
    assert (
        f"Standalone checks passed with {5 if win else 8} pinned libraries and 23 command switches"
        in lines
    )
    assert current["cli"] == previous["cli"]
    assert checks == read(old / "pruebas.json")
    desktop = read(folder / "escritorio.json")
    assert desktop["clippy"] and len(set(desktop["normal"])) == len(
        desktop["normal"]
    ) == (127 if win else 128)
    assert set(desktop["nef"]) == {
        "editor::profiles::tests::selected_raw_clipboard_preserves_target_measurements_and_source",
        "editor::transfer::tests::saved_raw_settings_keep_target_history_and_reject_a_changed_input",
    }
    assert not set(desktop["normal"]) & set(desktop["nef"])
    explorer(folder, previous, current)
    design(folder)
    return history.earlier.direct(folder)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packages", action="store_true")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    sources()
    # Recheck the retained console receipts with their original evidence.
    # Their identity with the packaged CLI is checked in validate().
    assert [
        baseline.validate(sysname, manifest(OLD / "paquetes.sha256"), False)
        for sysname in ("windows", "linux")
    ] == [(5, 22), (4, 18)]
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
    assert differences == [5, 4]
    rows = list(frames())
    assert len(rows) == 96 and sum(not r[-1] for r in rows) == 16
    if args.packages:
        lab.viewer.check(RELEASE / lab.HTML, rows)
        lab.check_gallery(RELEASE / lab.HTML, HERE / "results")
        lab.galeria.render(RELEASE / lab.galeria.GALLERY)
        lab.pantallas.HERE = prior.OLD
        lab.pantallas.render(RELEASE / lab.pantallas.HTML)
    if args.strict and (any(differences) or any(row[-1] for row in rows)):
        print(
            "Pendientes de revisión las diferencias de salida, los mensajes, el explorador y las ventanas en Windows y Ubuntu."
        )
        return 1
    return 0


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O.")
    raise SystemExit(main())
