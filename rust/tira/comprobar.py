"""Recheck the file list, pixels, navigation, direct comparisons and distribution."""

import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
sys.path[:0] = [str(RUST), str(RUST.parent)]

from manual_nativo import comprobar as prior
from manual_nativo.documentos import MANUALS, check

RELEASE = RUST / "target/tira-9x727q12"
OLD = RUST / "manual_nativo"
read, digest, manifest = prior.read, prior.digest, prior.manifest
pkg, lab = prior.pkg, prior.lab


def sources():
    for directory in (HERE, OLD, prior.OLD):
        pkg.prior.receipts(directory, manifest(directory / "SHA256SUMS"))
    assert (
        digest(OLD / "sources.json")
        == "a58f1ceface019a08d3cbfdcdc3246285a2330c6849119f6b3362ce524b1877b"
    )
    before, after = read(OLD / "sources.json"), read(HERE / "sources.json")
    assert set(after) == set(before) | {"rust/manual_nativo/SHA256SUMS"}
    assert {k for k in before if before[k] != after[k]} == {
        "rust/README.md",
        "rust/HANDOFF.md",
        "rust/build_local.py",
        "rust/desktop/src/browser.rs",
        "rust/desktop/src/markers.inc",
        "rust/desktop/src/widgets.cpp",
    }
    pkg.prior.receipts(RUST.parent, after)


def name(i):
    return f"Toma ñ {i:04}." + ("TIFF" if i % 2 else "tiff")


def visible(state, series, large=False):
    assert state["total"] == (5002 if large else 533)
    shown = state["visible"]
    assert 0 < len(shown) <= state["residents"] <= 3 * len(shown) + 2
    assert all(series[k] == color for k, color in shown.items())
    assert 0 <= state["scroll"] <= state["maximum"] and state["maximum"] > 0


def directory(folder, previous, current):
    trials = {
        k: read(folder / (k + ".json"))
        for k in ("referencia", "referencia2", "oldanchor", "simple", "larga", "larga2")
    }
    series = {
        name(i): f"#{19 + i % 229:02x}{17 + 21 * (i // 229):02x}{237 - i % 213:02x}"
        for i in range(533)
    }
    more = {
        f"Serie {i:04}.tiff": f"#{19 + i % 229:02x}{17 + 9 * (i // 229):02x}{237 - i % 213:02x}"
        for i in range(5001)
    }
    more["Z.NEF"] = "#2c3030" if folder.name == "windows" else "#292a2c"
    reference = trials["referencia"]["states"]
    assert [g["width"] for g in reference["geometry"]] == [
        1800,
        1440,
        1366,
        1280,
        1100,
        1024,
    ]
    for key, row in trials.items():
        beta = key.startswith("referencia")
        large = key.startswith("larga")
        legacy = beta or key == "oldanchor"
        state = row["states"]
        assert row["side"] == ("python" if beta else "rust")
        assert (
            row["index"]
            == "75dff265ece5b6ce934a51399b36bca16056b621881e81a0416044b11952798f"
        )
        if large:
            assert (
                row["originals"] == 7043
                and row["inputs"]
                == "2dcdbe8da70769129a1ed742fe0d92248569d1810d6db51879781c2f34af3e91"
            )
            assert (
                row["camera"]
                == "6fcf5d4079368f7a2ac1c4c9b7638b524bcfe83c8209a2a91d3afed5d12e8cc7"
            )
        else:
            assert (
                row["originals"] == 2037
                and row["inputs"]
                == "ead6ff6172ceae6f2e358a6fab4355e31dba5486d030142f11ee3af724ad0fa3"
            )
        for n in (0, 499, 500, 501, 533):
            entries = state[str(n)]["items"]
            expected = list(series)[:n]
            if legacy and n >= 500:
                assert entries[-1] == "... mas archivos no mostrados"
                assert len(entries) == 501 and entries[:-1] == sorted(set(entries[:-1]))
                assert len(set(expected) - set(entries)) == n - 500
                assert entries == reference[str(n)]["items"]
            else:
                assert entries == expected
        assert state["geometry"] == reference["geometry"]
        pos = state["position"]
        assert pos["before"] == 249 and pos["offset"] > 0
        if legacy:
            assert pos["after"] == 154 and pos["new"] == pos["offset"]
        else:
            assert pos["after"] == 249 and pos["new"] == 0
        if beta:
            continue
        assert row["cli"] == current["cli"] == previous["cli"]
        assert row["desktop"] == (previous if legacy else current)["desktop"]
        assert row["probe"] != row["desktop"]
        assert state["remaining"] == ["B.tiff", "C.tiff"]
        assert (
            state["other"] == {"B.tiff": "#f4e413"}
            and state["after"] == ["B.tiff"]
            and not state["viewer_file"]
        )
        if legacy:
            assert row["probe"] != trials["simple"]["probe"]
            assert state["colors"] == {"B.tiff": "#f40506", "C.tiff": "#08ee0d"}
            assert not state.get("loaded")
            continue
        assert row["probe"] == trials["simple"]["probe"]
        assert state["colors"] == {"B.tiff": "#08ee0d", "C.tiff": "#0a0be1"}
        for event, size in [
            ("first", 132),
            ("end", 132),
            ("wide", 220),
            ("narrow", 72),
            ("selected_end", 72),
            ("selected_wide", 220),
        ]:
            frame = state[event]
            visible(frame, series)
            assert frame["slider"] == size
            assert name(0 if event == "first" else 532) in frame["visible"]
        assert (
            state["loaded"] == name(532)
            and state["selected"] == 532
            and state["preview"] == "#783f9d"
        )
        assert sorted(state["multi"]) == [name(0), name(500), name(532)]
        if large:
            assert state["fallback"] == {"B.tiff": "#08f41f", "C.tiff": "#0823f0"}
            for event in (
                "start_large",
                "middle",
                "resized",
                "camera",
                "back",
                "revisit",
            ):
                visible(state[event], more, True)
            assert state["start_large"]["scroll"] == state["back"]["scroll"] == 0
            assert (
                "Serie 2500.tiff" in state["middle"]["visible"]
                and "Serie 2500.tiff" in state["resized"]["visible"]
            )
            assert (
                state["evicted"]
                and state["camera_flags"] == state["revisit_flags"] == 15
            )
            assert (
                "Z.NEF" in state["camera"]["visible"]
                and state["camera"] == state["revisit"]
            )
    for a, b in (("referencia", "referencia2"), ("larga", "larga2")):
        one, two = [trials[k]["states"] for k in (a, b)]
        assert one.keys() == two.keys()
        assert all(one[k] == two[k] for k in one if not k.isdecimal())
    print(
        folder.name,
        "· 533 de 533 accesibles. En 5002 entradas, desplazamiento, selección, indicadores y píxeles de control correctos.",
    )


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
            for name, pair in record["frames"].items():
                if pair["pixels"]:
                    assert pair["bounds"] and pair["before"] != pair["after"]
                    assert name.endswith("native4.png") or (
                        size == "1800x1020"
                        and name in {f"native{i}.png" for i in (3, 5, 6, 7)}
                    )
    order = read(folder / "orden.json")
    a, b, c, d = order["sha256"]
    assert a == d and b == c and a != b
    for i, line in enumerate(order["differences"]):
        assert line == [
            0 if order["sha256"][i] == sha else 1838 for sha in order["sha256"]
        ]
    assert len(order["differences"]) == 4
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
        assert report["visual"] == old[size]["lab"]["visual"]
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
    assert checks["clippy"] and len(tests) == len(set(tests)) == (125 if win else 126)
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
    directory(folder, previous, current)
    design(folder, previous, current)
    # Only the CLI from this earlier evidence is carried over, by hash.
    base_cli = prior.OLD / "results" / system
    cli_run = next(iter(read(base_cli / "packages.json").values()))["run"]
    assert cli_run["cli"] == current["cli"]
    return lab.inspect_direct(base_cli, win, cli_run)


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
