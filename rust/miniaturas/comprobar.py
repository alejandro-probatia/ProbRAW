"""Recheck TIFFs, profiles, cache, direct comparisons and distribution."""

import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
sys.path[:0] = [str(RUST), str(RUST.parent)]

from manual_nativo import comprobar as prior
from manual_nativo.documentos import MANUALS, check

RELEASE = RUST / "target/miniaturas-c27rvrnw"
OLD = RUST / "tira"
read, digest, manifest = prior.read, prior.digest, prior.manifest
pkg, lab = prior.pkg, prior.lab


def sources():
    for directory in (HERE, OLD, prior.OLD):
        pkg.prior.receipts(directory, manifest(directory / "SHA256SUMS"))
    assert (
        digest(OLD / "sources.json")
        == "5a90845e243dccef9fb7ab4a6efc5327e2ea9bd9004499f468fa4b89463e75a9"
    )
    before, after = read(OLD / "sources.json"), read(HERE / "sources.json")
    assert set(after) == set(before) | {
        "rust/tira/SHA256SUMS",
        "rust/desktop/src/thumbnail/tiff_reader.rs",
    }
    assert {k for k in before if before[k] != after[k]} == {
        "rust/README.md",
        "rust/HANDOFF.md",
        "rust/desktop/src/thumbnail.rs",
        "rust/desktop/src/preferences.inc",
        "rust/desktop/src/screen.rs",
        "rust/shared/lanczos.rs",
        "rust/desktop/src/widgets.cpp",
    }
    pkg.prior.receipts(RUST.parent, after)


def compare_thumbnails(folder, previous, current):
    win = folder.name == "windows"
    camera = read(folder / "camara.json")
    assert camera["cli"] == current["cli"]
    assert camera["source"] == camera["hashes"]["accent"] == camera["hashes"]["bare"]
    for view, shape in (("strip", [220, 147]), ("provisional", [2600, 1733])):
        photos = camera[view]
        assert photos["native"][:2] == shape
        assert photos["accent"] == photos["bare"] == photos["beta"]
        assert (photos["beta"] != photos["native"]) == win
        assert all(photos[k] is None for k in ("dng", "truncated", "missing"))
    totals = [0, 0, 0]
    same_strips = 0
    for group in ("132", "72", "T"):
        beta, old, new = [
            read(folder / (k + group + ".json")) for k in ("beta", "prev", "nuevo")
        ]
        photos = beta["originals"]
        assert new["originals"] == old["originals"] == photos
        assert new["profiles"] == old["profiles"] == beta["profiles"]
        assert bool(beta["profiles"]["auto"]) == win
        assert len(photos) == (8 if group == "T" else 5)
        for trial, payload in ((old, previous), (new, current)):
            assert (
                trial["cli"] == payload["cli"]
                and trial["desktop"] == payload["desktop"]
            )
        assert new["probe"] != old["probe"]
        names = {k: v["source"][2] for k, v in beta["disk"]["first"]["frames"].items()}
        assert set(names.values()) == set(beta["masters"])
        initial = new["cold"]["first"]["frames"]
        before = old["cold"]["first"]["frames"]
        if group == "T":
            absent = {k for k, v in before.items() if not v["source"]}
            assert absent == (
                set(photos) - {"H_lector.tiff"}
                if win
                else {"E_grande.tiff", "F_bandas.tiff"}
            )
            # The charts encode the same gray as n/255 and 257*n/65535.
            # They must agree after display conversion.
            pale = names["D_gray16.tif"]
            black = names["A_gray.tiff"]
            assert beta["masters"][pale]["master"][-1] == "#fdfdfd"
            assert beta["masters"][black]["master"][-1] == "#0b0b0b"
            names["D_gray16.tif"] = black
        else:
            assert camera["source"] == photos["E_Camara.NEF"]
            assert (
                beta["masters"][names["E_Camara.NEF"]]["master"][:3]
                == camera["strip"]["beta"]
            )
            assert before["A_Carta.tiff"]["source"][0] == int(group)
            assert old["cold"]["220"]["frames"]["A_Carta.tiff"]["source"][0] == int(
                group
            )
            assert old["disk"]["first"]["frames"]["A_Carta.tiff"]["source"][0] == 220
        assert {
            k
            for k in photos
            if initial[k]["source"] != beta["cold"]["first"]["frames"][k]["source"]
        } == ({"D_gray16.tif"} if group == "T" else set())
        assert new["masters"] == {h: beta["masters"][h] for h in names.values()}
        assert new["cold"] == new["disk"]
        sizes = {
            "first": 72 if group == "72" else 132,
            "72": 72,
            "220": 220,
            "161": 161,
            "132": 132,
            "return": 132,
            "prophoto": 132,
            "prophoto220": 220,
            "srgb": 132,
            "auto": 132,
        }
        for phase in ("cold", "disk"):
            assert set(new[phase]) == set(sizes)
            for key, size in sizes.items():
                value = new[phase][key]
                assert value["size"] == size and set(value["frames"]) == set(photos)
                same_strips += value["strip"] == beta[phase][key]["strip"]
                active = (
                    "prophoto"
                    if key.startswith("prophoto")
                    else "srgb"
                    if key == "srgb"
                    else "auto"
                )
                for name, sha in names.items():
                    independent = beta["masters"][sha]["converted"][active][str(size)]
                    assert value["frames"][name]["source"] == independent
                    assert max(independent[:2]) == size
                    for i, test in enumerate((beta, old, new)):
                        totals[i] += (
                            test[phase][key]["frames"][name]["source"] == independent
                        )
    assert totals == ([55, 35, 360] if win else [60, 43, 360])
    assert same_strips == 5
    print(
        folder.name, "· Coincidencias RGB sobre 360 en beta, anterior y actual", totals
    )


def stable(folder):
    tracks = read(folder / "tiras.json")
    assert set(tracks) == {"1800x1020", "1440x900", "1366x768", "1280x700"}
    loaded = 0
    for shots in tracks.values():
        final = set()
        for key, shot in shots.items():
            hashes = shot["sha256"]
            assert len(hashes) == len(shot["different_from_last"]) == 5
            for n, sha in zip(shot["different_from_last"], hashes, strict=True):
                assert (n == 0) == (sha == hashes[-1])
            if key.endswith("-after"):
                final.update(hashes[1:])
                loaded += hashes[0] == hashes[-1]
        assert len(final) == 1
    assert loaded == (3 if folder.name == "windows" else 1)
    order = read(folder / "orden.json")
    assert [
        tracks["1800x1020"][name]["sha256"][0]
        for name in ("comun-before", "comun-after", "inversa-before", "inversa-after")
    ] == order["sha256"]
    assert order["differences"][0][2] == 1838
    print(
        folder.name,
        "· Tira estable en las 32 capturas posteriores. Primera captura estable en",
        loaded,
        "de 8.",
    )


def direct(folder):
    old = read(prior.OLD / "results" / folder.name / "actual.json")
    current = read(folder / "actual.json")
    assert old.keys() == current.keys() and len(current) == 91

    def differences(rows):
        result = {}
        for name, entry in rows.items():
            a, b = entry["python"], entry["rust"]
            assert a.keys() == b.keys()
            assert a["status"] == b["status"] == old[name]["rust"]["status"]
            assert a["stderr"] == b["stderr"] and a["changed"] == b["changed"] == []
            assert a["outputs"].keys() == b["outputs"].keys()
            if a != b:
                result[name] = (
                    {k for k in a if a[k] != b[k]},
                    {k for k in a["outputs"] if a["outputs"][k] != b["outputs"][k]},
                )
        return result

    diff = differences(current)
    assert diff == differences(old)
    assert set(diff) == {
        "ext-check-c2pa",
        "ext-tune",
        "ext-tune-write",
        "ext-cgats",
    } | ({"ext-meta-signed"} if folder.name == "windows" else set())
    print(
        folder.name, "· Casos de consola idénticos a la beta", 91 - len(diff), "de 91."
    )
    return len(diff)


def design(folder, previous, current):
    for trial in ("comun", "inversa"):
        paired = read(folder / (trial + ".json"))
        assert set(paired) == {"1800x1020", "1440x900", "1366x768", "1280x700"}
        for size, record in paired.items():
            assert record["requested"] == size and record.get("reverse", False) == (
                trial == "inversa"
            )
            assert (record["before"], record["after"]) == (
                previous["desktop"],
                current["desktop"],
            )
            assert len(record["native"]) == len(record["beta"]) == 25
            assert {
                k for k, v in record["native"].items() if record["beta"][k] != v
            } == {"spin_mtf_pixel_pitch_um", "slider_sharpen"}
            assert len(record["frames"]) == (8 if record["actual"] == size else 16)
            for pair in record["frames"].values():
                if pair["pixels"]:
                    assert pair["bounds"] and pair["before"] != pair["after"]
                else:
                    assert pair["before"] == pair["after"]
    stable(folder)
    scenes = read(folder / "visual.json")
    old = read(prior.OLD / "results" / folder.name / "visual.json")
    zones = read(folder / "zonas.json")
    assert old.keys() == scenes.keys() == zones.keys() and len(scenes) == 4
    for size, scene in scenes.items():
        assert (
            scene["requested"] == size
            and len(scene["native"]) == len(scene["python"]) == 25
        )
        assert scene["differences"] == old[size]["differences"]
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
    if win and packages:
        setup = (RELEASE / pkg.SETUP).read_bytes()
        assert setup[:2] == b"MZ" and b"Inno Setup Setup Data (6.7.0)" in setup
    if not win:
        files = {**payload, "SHA256SUMS": current["manifest"]}
        if packages:
            pkg.debian(RELEASE / pkg.DEB, files, folder / "control")
        prior.install(
            folder, records["deb"], RELEASE / pkg.DEB if packages else None, files
        )
        prior.account(folder)
    checks = read(folder / "pruebas.json")
    tests = checks["tests"]
    assert checks["clippy"] and len(tests) == len(set(tests)) == (128 if win else 129)
    assert (
        "browser::tests::every_photo_is_reachable_in_sorted_order_across_the_old_limit"
        in tests
    )
    lines = checks["release"]
    assert "Native matches: 40/40 (20 successful, 20 expected errors)" in lines
    assert sum("all 4 files matched byte for byte" in line for line in lines) == 8
    assert sum("exact saved session" in line for line in lines) == 6
    assert (
        f"Standalone checks passed with {5 if win else 8} pinned libraries and 23 command switches"
        in lines
    )
    cli_tests = read(folder / "consola.json")
    assert len(cli_tests) == len(set(cli_tests)) == (48 if win else 47)
    assert sum("thumbnail::tiff_reader::tests::" in name for name in tests) == 3
    compare_thumbnails(folder, previous, current)
    design(folder, previous, current)
    return direct(folder)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packages", action="store_true")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    sources()
    hashes = manifest(HERE / "paquetes.sha256")
    previous = manifest(OLD / "paquetes.sha256")
    assert hashes.keys() == previous.keys()
    assert {k for k in hashes if previous[k] != hashes[k]} == {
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
    camera = [read(HERE / "results" / k / "camara.json") for k in ("windows", "linux")]
    for view in ("strip", "provisional"):
        assert camera[0][view]["native"] == camera[1][view]["native"]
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
            "Pendientes la revisión de mejoras de la beta y las diferencias de escritorio y consola en Windows y Ubuntu."
        )
        return 1
    return 0


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O.")
    raise SystemExit(main())
