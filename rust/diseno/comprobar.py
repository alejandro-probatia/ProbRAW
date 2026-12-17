"""Check the desktop, cold profile generation and the complete, unfiltered visual comparison."""

import argparse
import hashlib
import itertools
import re
import struct
import sys
from datetime import datetime
from pathlib import Path

from PIL import Image, ImageChops

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
sys.path[:0] = [str(HERE), str(RUST / "informes"), str(RUST), str(RUST.parent)]
from diseno import galeria as panels
from informes import comprobar as last
from manual_nativo.comprobar import installed_files, modes
from manual_nativo.documentos import MANUALS, check

OLD = last.HERE
RELEASE = RUST / "target/diseno-l40j72fo"
read, digest, manifest = last.read, last.digest, last.manifest
pkg, lab, prior, history = last.pkg, last.lab, last.prior, last.history
batch = last.base
FULL = "Explorador de unidades y carpetas"
EMPTY = hashlib.sha256(b"").hexdigest()


def sources():
    for path in (HERE, OLD, batch.HERE, batch.OLD):
        pkg.prior.receipts(path, manifest(path / "SHA256SUMS"))
    assert (
        digest(OLD / "sources.json")
        == "3545a422c24e7fe30399239955c7e2d681646510167023970eb5b38fe390ff3c"
    )
    before, now = read(OLD / "sources.json"), read(HERE / "sources.json")
    assert len(now) == 932 and now.keys() == before.keys() | {
        "rust/informes/SHA256SUMS",
    }
    assert {k for k in before if before[k] != now[k]} == {
        "rust/README.md",
        "rust/HANDOFF.md",
        "rust/desktop/src/widgets.cpp",
        "rust/desktop/src/panels.h",
        "rust/desktop/src/theme.qss",
    }
    pkg.prior.receipts(RUST.parent, now)


def cold(folder, cli):
    system = folder.name
    win = system == "windows"
    newline = "\r\n" if win else "\n"
    error = hashlib.sha256(("ERROR: " + last.CONFLICT + newline).encode()).hexdigest()
    codes = {}
    records = {}
    files = {}
    for engine in ("python", "rust"):
        data = read(folder / f"frio-{engine}.json")
        assert data["cli"] == cli and data["first"] == engine
        if not win:
            timeout = read(OLD / "results/linux/espera.json")
            assert data["samples"] == timeout["samples"]
            assert timeout["seconds"] == 1200 and timeout["args"] == [
                "build-profile",
                "data/samples.json",
                "--recipe",
                "data/receta.json",
                "--report",
                "data/samples.json",
                "--out",
                "destino.icc",
            ]
        before = {
            "data/samples.json": data["samples"],
            "data/receta.json": hashlib.sha256(b"{}").hexdigest(),
        }
        profile = folder / f"perfil-{engine}.icc"
        files[engine] = profile.read_bytes()
        result = {
            "destino.icc": digest(profile),
            "destino.profile.json": digest(folder / "perfil.json"),
        }
        out = digest(folder / "informe.json")
        runs = data["runs"]
        assert len(runs) == 5
        assert runs["valid-python"]["after"] == runs["valid-rust"]["after"]
        cache = runs["valid-python"]["cached"]
        assert list(cache.values()) == [result["destino.icc"]]
        records[engine] = list(cache)
        assert set(runs) == {
            "conflict-" + engine,
            "valid-python",
            "valid-rust",
            "shared-python",
            "shared-rust",
        }
        for name, row in runs.items():
            kind, side = name.split("-")
            report = {
                "conflict": "data/samples.json",
                "valid": "informe.json",
                "shared": "destino.profile.json",
            }[kind]
            assert row["args"] == [
                "build-profile",
                "data/samples.json",
                "--recipe",
                "data/receta.json",
                "--report",
                report,
                "--out",
                "destino.icc",
            ]
            assert row["before"] == before and row["seconds"] >= 0
            assert row["cache_before_empty"] == (
                kind == "conflict" or (engine == "rust" and name == "valid-rust")
            )
            assert row["cached"] == ({} if name == "conflict-rust" else cache)
            if side == "rust" and kind != "valid":
                assert (
                    row["after"] == before
                    and row["code"] == 2
                    and row["stdout"] == EMPTY
                    and row["stderr"] == error
                )
            else:
                assert (
                    row["code"] == 0
                    and row["stderr"] == EMPTY
                    and row["stdout"] == digest(folder / "informe.stdout")
                )
                assert row["after"] == {**before, **result, report: out}
                if kind != "valid":
                    assert row["after"][report] != {**before, **result}[report]
        codes[engine] = runs["conflict-python" if engine == "python" else "valid-rust"][
            "seconds"
        ]
    assert records["python"] == records["rust"]
    assert read(folder / "informe.stdout") == read(folder / "informe.json")
    a, b = files.values()
    different = [i for i, (x, y) in enumerate(zip(a, b, strict=True)) if x != y]
    tags = {}
    for key, blob in files.items():
        assert int.from_bytes(blob[:4], "big") == len(blob) and blob[36:40] == b"acsp"
        header = list(struct.unpack(">6H", blob[24:36]))
        datetime(*header)
        (created,) = re.finditer(rb'CREATED "([^"]+)"', blob)
        stamp = created.group(1).decode("ascii")
        datetime.fromisoformat(stamp)
        # Preserve and compare the originals, then attribute the exact changed offsets.
        assert set(different) <= set(range(24, 36)) | set(range(*created.span(1)))
        tags[key] = {"header": header, "CREATED": stamp}
    assert read(folder / "frio-diferencias.json") == {
        "bytes": len(a),
        "different": different,
        "tags": tags,
    }
    assert len(different) == 6 and len(a) == (86044 if win else 86004)
    print(
        system,
        "· Perfiles independientes en segundos",
        codes,
        "· Bytes distintos",
        different,
    )
    return len(different)


def navigation(root, report, stage, scale, win):
    tests = report["navigation"]
    assert [(t["key"], t["requested"]) for t in tests] == [
        ("ajustes", w) for w in (280, 370, 450, 620)
    ] + [("diagnostico", w) for w in (215, 280, 330, 450)]
    arrows = 0
    for t in tests:
        assert t["active"] == list(panels.SELECT)
        assert t["titles"] == (
            ["Color / calibración", "Color y contraste", "Nitidez", "RAW / exportación"]
            if t["key"] == "ajustes"
            else ["Imagen", "Carta", "Gama 3D", "Muestras"]
        )
        assert 0 < t["width"] <= t["requested"]
        if not t["arrows"]:
            continue
        pos = 0
        for direction, info in zip(("right", "left"), t["arrows"], strict=True):
            assert info["button"] == f"{t['key']}-{t['requested']}-{direction}"
            assert info["enabled"] and info["stopped"] and info["w"] == 16
            steps = info["steps"]
            assert steps[0] == pos and len(steps) > 1
            assert all(
                (a > b if direction == "right" else a < b)
                for a, b in itertools.pairwise(steps)
            )
            pos = steps[-1]
            path = root / (info["button"] + ".png")
            pixels = panels.light(path, info, scale)
            assert pixels >= 12 if stage == "actual" else pixels == 0
            arrows += 1
        assert pos == 0
    assert arrows == (8 if win else 10)
    return arrows


def explorer(folder, previous_run, current):
    win = folder.name == "windows"
    for stage in panels.STAGES:
        prior_run = read(folder / stage / "prueba.json")
        root = folder / "100" / stage
        measured = read(root / "prueba.json")
        assert {k: v for k, v in measured.items() if k not in ("scale", "probe")} == {
            k: v for k, v in prior_run.items() if k != "probe"
        }
        for shot in (folder / stage).glob("*.png"):
            assert digest(shot) == digest(root / shot.name)
    for scale in panels.SCALES:
        check_scale(folder / str(scale), previous_run, current, win, scale)
    print(
        folder.name,
        "· 64 disposiciones y 192 selecciones de pestaña en Rust. Flechas visibles en",
        32 if win else 40,
        "capturas.",
    )


def check_scale(folder, previous_run, current, win, scale):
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
        fixed = side != "beta"
        report = records[side] = read(folder / side / "prueba.json")
        assert report["chart"] == chart and report["clicks"] == 10
        assert report["side"] == ("python" if side == "beta" else "rust")
        if side != "beta":
            assert report["cli"] == current["cli"] == previous_run["cli"]
            assert (
                report["desktop"]
                == (current if side == "actual" else previous_run)["desktop"]
            )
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
        assert clipped == (0 if fixed else 13 if win else 14)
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

        navigation(folder / side, report, side, scale, win)
        assert report["scale"] == scale / 100
        if side == "actual":
            for row in rows:
                assert (
                    row["caption"] == "Actualizar" and row["label"] == "Unidad / raiz"
                )
                assert (
                    row["edit"] >= row["prefix"] > 0
                    and row["icon"]
                    and row["focus"]
                    and row["fullPath"]
                )
            assert all(r["refresh"][1] <= r["drives"][1] for r in rows[:5])
            assert all(r["refresh"][1] > r["drives"][1] for r in rows[5:7])
    assert records["actual"]["tree"] == records["anterior"]["tree"]
    assert records["actual"]["probe"] != records["anterior"]["probe"]
    for actual, old in zip(
        records["actual"]["sizes"][:5], records["anterior"]["sizes"][:5], strict=True
    ):
        assert old["tree"][1] - actual["tree"][1] == (32 if win else 30)
    for i, t in enumerate(records["actual"]["navigation"]):
        for stage in ("beta", "anterior"):
            old = records[stage]["navigation"][i]
            assert old["width"] == t["width"]
            assert [a["steps"] for a in old["arrows"]] == [
                a["steps"] for a in t["arrows"]
            ]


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
            assert list(diff.getbbox()) == info["bounds"] == [122, 154, 1436, 874]
            # Keep the whole image in the strict comparison. Separately
            # locate the two groups of changes and test the centre.
            assert diff.crop((0, 0, 285, 900)).getbbox() == (122, 176, 276, 210)
            assert diff.crop((285, 0, 1066, 900)).getbbox() is None
            panel = diff.crop((1066, 0, 1440, 900))
            assert panel.getbbox() == (0, 154, 370, 874)
            l1, l2, l3 = diff.crop((0, 0, 285, 900)).split()
            left = sum(
                ImageChops.lighter(l1, ImageChops.lighter(l2, l3)).histogram()[1:]
            )
            r, g, b = panel.split()
            assert (
                sum(ImageChops.lighter(r, ImageChops.lighter(g, b)).histogram()[1:])
                == info["pixels"] - left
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
        offset = -32 if folder.name == "windows" else -30
        assert [
            a - b
            for a, b in zip(
                scene["native"]["dir_tree"],
                old[size]["native"]["dir_tree"],
                strict=True,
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
        install(folder, records["deb"], RELEASE / pkg.DEB if packages else None, files)
        prior.account(folder)
    assert current["cli"] == previous["cli"]
    lines = read(folder / "autonomia.json")
    assert lines == read(old / "pruebas.json")["release"]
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
    ) == (127 if win else 128)
    assert set(desktop["nef"]) == {
        "editor::profiles::tests::selected_raw_clipboard_preserves_target_measurements_and_source",
        "editor::transfer::tests::saved_raw_settings_keep_target_history_and_reject_a_changed_input",
    }
    assert not set(desktop["normal"]) & set(desktop["nef"])
    assert desktop == read(old / "escritorio.json")
    explorer(folder, previous, current)
    design(folder)
    return history.earlier.direct(old), cold(folder, current["cli"])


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
    assert differences == [(5, 6), (4, 6)]
    assert (HERE / "comparar.html").read_bytes() == panels.render().encode("utf8")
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
            "Pendientes de revisión los ICC, los informes, las rutas de destino, los mensajes y el diseño en Windows y Ubuntu."
        )
        return 1
    return 0


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O.")
    raise SystemExit(main())
