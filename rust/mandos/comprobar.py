"""Comprobar controles, revelado, archivos, escritorio y distribución."""

import argparse
import hashlib
import sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
sys.path[:0] = [str(RUST), str(RUST.parent)]

from aplicar.comprobar import PROOF, RAW, SIDECAR, STATES, TIFFS, check_states
from mandos import galeria
from manual_nativo import comprobar as prior
from manual_nativo.documentos import MANUALS, check
from miniaturas import comprobar as earlier

RELEASE = RUST / "target/mandos-a_pxntim"
OLD = RUST / "miniaturas"
read, digest, manifest = prior.read, prior.digest, prior.manifest
pkg, lab = prior.pkg, prior.lab


def sources():
    for directory in (HERE, OLD, prior.OLD):
        pkg.prior.receipts(directory, manifest(directory / "SHA256SUMS"))
    assert (
        digest(OLD / "sources.json")
        == "ed10680a18f0b5412a7fb06e1757c1b72a8492e963b83c62a6e1e267a2bfa720"
    )
    before, after = read(OLD / "sources.json"), read(HERE / "sources.json")
    assert set(after) == set(before) | {"rust/miniaturas/SHA256SUMS"}
    assert {k for k in before if before[k] != after[k]} == {
        "rust/README.md",
        "rust/HANDOFF.md",
        "rust/desktop/src/layout.h",
        "rust/desktop/src/panels.h",
        "rust/desktop/src/widgets.cpp",
        "rust/desktop/src/photo.rs",
    }
    pkg.prior.receipts(RUST.parent, after)


DETAIL = {"spin_mtf_pixel_pitch_um", "slider_sharpen"}
PANELS = DETAIL | {"combo_demosaic", "path_recipe", "spin_demosaic_edge_quality"}
WIDTHS = {280, 320, 360, 370, 371, 380, 420, 520, 680, 930}
HEIGHTS = {700, 768, 810, 835, 850, 858, 874, 890, 900, 930, 960, 1020}
WHEEL = {
    "edge": (0, 1),
    "light": (1, 2),
    "pitch": (0, 0.1),
    "radius": (10, 7),
    "sharp": (0, 3),
    "tint": (0, -1),
    "vibrance": (0, -3),
}


def reached(row):
    # focus, hit at the centre, visible width/height, actual width/height
    return row[0] and row[1] and row[2:4] == row[4:6]


def panels(folder, previous, current):
    beta, old, new = [
        read(folder / (key + ".json")) for key in ("beta", "anterior", "actual")
    ]
    assert beta["side"] == "python"
    assert (
        beta["chart"]
        == old["chart"]
        == new["chart"]
        == digest(RUST.parent / "testdata/charts/synthetic_colorchecker.tiff")
    )
    assert new["probe"] != old["probe"]
    for r, payload in ((old, previous), (new, current)):
        assert (
            r["side"] == "rust"
            and r["desktop"] == payload["desktop"]
            and r["cli"] == payload["cli"]
        )
        assert set(map(int, r["sizes"])) == HEIGHTS
        assert all(len(d["walk"]) == 28 and d["last"] for d in r["sizes"].values())
        assert all(len(d["walk"]) == 32 and d["last"] for d in r["raw"].values())
    for r in (beta, old, new):
        assert set(map(int, r["raw"])) == WIDTHS
        assert set(r["wheel"]) == {
            k + "-" + suffix for k in WHEEL for suffix in ("focus", "hover")
        }
    for k, (initial, step) in WHEEL.items():
        edited = k not in ("pitch", "edge")
        for focus in (False, True):
            tag = k + ("-focus" if focus else "-hover")
            a, b, c = [r["wheel"][tag] for r in (beta, old, new)]
            for key in ("enabled", "hit", "focus", "delta"):
                assert a[key] == b[key] == c[key]
            assert c["enabled"] and c["focus"] == focus and c["accepted"]
            assert c["hit"] in {"QComboBox", "QSpinBox", "QDoubleSpinBox", "QSlider"}
            assert a["values"] == b["values"] and a["values"][0] != a["values"][1]
            assert a["values"][0] == (step if focus else initial)
            assert b["edited"] == edited and c["edited"] == (focus and edited)
            for r in (a, b):
                assert r["scroll"][0] == r["scroll"][1]
            assert c["values"] == [initial, step if focus else initial]
            before, after, limit = c["scroll"]
            assert 0 <= after <= limit and after - before == (
                0 if focus else -c["delta"] // 2
            )
    win = folder.name == "windows"
    overflow = 0
    for k, d in new["raw"].items():
        first = beta["raw"][k]["dim"]
        assert first[0] == int(k) and first[4] == old["raw"][k]["dim"][4]
        overflow += first[4] > 0
        assert d["dim"][0] == int(k) and d["dim"][4] == 0 and d["dim"][1] == d["dim"][2]
        assert all(reached(x) and x[-1] == 0 for x in d["walk"])
        assert len(d["boxes"]) == 45
        for cls, _, x, y, w, h, hint, wrapped, minimum in d["boxes"]:
            if cls == "QLabel":
                assert wrapped <= h and minimum <= w
            elif cls != "QLineEdit":
                assert hint <= w
    assert overflow == (7 if win else 8)
    assert beta["raw"]["370"]["dim"][4] == (98 if win else 303)
    assert new["raw"]["370"]["dim"][5] == (836 if win else 866)
    for d in new["sizes"].values():
        assert d["plot"] == 320 and d["extra"] == 0
        assert len(d["access"]) == 10 and all(
            map(reached, d["access"] + [x[:6] for x in d["walk"]])
        )
    missing = [
        sum(not reached(x) for d in old[key].values() for x in d["walk"])
        for key in ("raw", "sizes")
    ]
    assert missing == [83 if win else 134, 12]
    print(
        folder.name,
        "· Rueda correcta en 14 de 14 gestos. Tab completo en 320 pasos RAW y 336 de Detalle. Antes fallaban",
        sum(missing),
    )


def strip(folder):
    tracks = read(folder / "tiras.json")
    timing = read(folder / "tiempos.json")
    assert (
        set(tracks)
        == set(timing["sizes"])
        == {"1800x1020", "1440x900", "1366x768", "1280x700"}
    )
    initial = 0
    for size, shots in tracks.items():
        final = set()
        assert set(shots) == {
            order + "-" + key
            for order in ("comun", "inversa")
            for key in ("before", "after")
        }
        for key, shot in shots.items():
            hashes = shot["sha256"]
            assert len(hashes) == len(shot["different_from_last"]) == 5
            for n, sha in zip(shot["different_from_last"], hashes, strict=True):
                assert n == (0 if sha == hashes[-1] else 5408)
            if key.endswith("-after"):
                final.update(hashes[1:])
                initial += hashes[0] == hashes[-1]
        assert len(final) == 1
        probes = timing["sizes"][size]
        assert set(probes) == {"first", "repeat"}
        for trial in probes.values():
            events = trial["events"]
            labels = [e[0] for e in events]
            assert len(labels) == 6 and set(labels) == {
                "preview",
                "guard",
                "reader",
                "first",
                "queue",
                "complete",
            }
            assert [e[1] for e in events] == sorted(e[1] for e in events)
            assert (
                labels[:3] == ["preview", "guard", "queue"] and labels[-1] == "complete"
            )
            assert events[0][2:] == [220, 146] and events[labels.index("reader")][
                2:
            ] == [132, 88]
            arrived = labels.index("reader") < labels.index("first")
            assert trial["different"] == [0 if arrived else 5408, 0, 0, 0, 0, 0]
            assert len(trial["sha256"]) == 6 and set(trial["sha256"][1:]) == final
            assert (trial["sha256"][0] in final) == arrived
            assert trial["sha256"][0] in {
                h for v in shots.values() for h in v["sha256"]
            }
    assert initial == 2
    order = read(folder / "orden.json")
    assert [
        tracks["1800x1020"][name]["sha256"][0]
        for name in ("comun-before", "comun-after", "inversa-before", "inversa-after")
    ] == order["sha256"]
    assert order["differences"] == [
        [0 if a == b else 5408 for a in order["sha256"]] for b in order["sha256"]
    ]
    print(
        folder.name,
        "· Tira estable en 32 de 32 capturas posteriores y 2 de 8 iniciales. La sonda confirma el resultado final en las 8 aperturas.",
    )


def batch(folder, cli):
    proof = read(folder / "auxiliar.json")
    regression = read(folder / "regresion.json")
    case = "test photo::tests::export_preserves_optional_processing_and_per_output_history ... "
    assert regression["before"][:2] == [
        case + "FAILED",
        'assertion failed: first.get("raw_processing").is_none()',
    ]
    assert regression["before"][2].startswith(
        "test result: FAILED. 0 passed; 1 failed;"
    )
    assert regression["after"][0] == case + "ok" and regression["after"][1].startswith(
        "test result: ok. 1 passed; 0 failed;"
    )
    probes = set()
    for manual, pre, post in ((False, "seleccion", "lote"), (True, "manual", "perfil")):
        for key, corrected in ((pre, False), (post, True)):
            data = read(folder / (key + ".json"))
            probes.add(data["probe"])
            check_run(data, cli, manual, corrected)
            for side in ("python", "rust"):
                assert proof[key][side] == {
                    "sha256": data[side]["files"]["01_ORG/" + RAW + ".probraw.json"],
                    "raw_processing": "absent"
                    if corrected or side == "python"
                    else "null",
                }
    assert len(probes) == 2
    print(
        folder.name,
        "· Dos perfiles, 12 estados y seis TIFF por recorrido. Coinciden 7 de 14 archivos directos y 14 de 14 al igualar los tiempos.",
    )


def check_run(data, cli, manual, corrected):
    assert data["cli"] == cli and data["manual"] == manual
    a, b, c = (data[t] for t in ("python", "rust", "control"))
    assert a["states"] == b["states"] == c["states"]
    check_states(a["states"], manual)
    assert list(data["screens"]) == STATES
    for name, shot in data["screens"].items():
        assert shot["dimensions"] == [[1440, 900]] * 2
        same = name in ("monitor", "volver")
        assert (shot["pixels"] == 0) == (shot["bounds"] is None) == same
    assert (
        a["originals"] == b["originals"] == c["originals"] and len(a["originals"]) == 6
    )
    assert a["results"] == b["results"] == c["results"] and set(a["results"]) == set(
        TIFFS
    )
    for name, row in a["results"].items():
        assert row["source"] == TIFFS[name] and row["verified"]
        assert row["tiff"] == a["files"]["02_DRV/" + name]
        assert all(len(bytes.fromhex(row[k])) == 32 for k in ("tiff", "samples", "icc"))
    for run in (a, b, c):
        assert run["profile"]["id"] == ("" if manual else "A") and run["mtf"] == {
            "value": 17
        }
        assert (
            run["files"]["02_DRV/01_Muestra.tiff"]
            == hashlib.sha256(b"preserve").hexdigest()
        )
        assert len(run["files"]) == 14 and len(run["rendered"]) == 2
        assert set(run["issued"]) == set(TIFFS)
    for run in (a, b):
        for stamp in [*run["issued"].values(), *run["rendered"]]:
            assert (
                datetime.fromisoformat(run["start"])
                <= datetime.fromisoformat(stamp)
                <= datetime.fromisoformat(run["stop"])
            )
    assert b["issued"] == c["issued"] and b["rendered"] == c["rendered"]
    assert set(a["files"]) == set(b["files"]) == set(c["files"])
    assert {k for k, h in b["files"].items() if c["files"][k] != h} == (
        set() if corrected else {"01_ORG/" + RAW + ".probraw.json"}
    )
    changes = {k.split("/")[-1] for k, h in a["files"].items() if b["files"][k] != h}
    assert (
        changes
        == set(data["direct"])
        == set(data["same_times"])
        == {RAW + ".probraw.json", *(n + ".probraw.proof.json" for n in TIFFS)}
    )
    for name in changes:
        extra = [] if corrected or name.endswith(".proof.json") else [".raw_processing"]
        assert data["direct"][name] == (
            PROOF if name.endswith(".proof.json") else sorted(SIDECAR + extra)
        )
        assert data["same_times"][name] == extra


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
            } == PANELS
            assert {
                k for k, v in record["previous"].items() if record["beta"][k] != v
            } == DETAIL
            assert (
                set(record["old_differences"]) == DETAIL
                and set(record["differences"]) == PANELS
            )
            assert len(record["frames"]) == (8 if record["actual"] == size else 16)
            for pair in record["frames"].values():
                if pair["pixels"]:
                    assert pair["bounds"] and pair["before"] != pair["after"]
                else:
                    assert pair["before"] == pair["after"]
    strip(folder)
    scenes = read(folder / "visual.json")
    old = read(OLD / "results" / folder.name / "visual.json")
    zones = read(folder / "zonas.json")
    assert old.keys() == scenes.keys() == zones.keys() and len(scenes) == 4
    for size, scene in scenes.items():
        assert (
            scene["requested"] == size
            and len(scene["native"]) == len(scene["python"]) == 25
        )
        assert set(scene["differences"]) == PANELS
        for key in PANELS:
            assert scene["differences"][key] == [
                scene["python"][key],
                scene["native"][key],
            ]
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
        prior.install(
            folder, records["deb"], RELEASE / pkg.DEB if packages else None, files
        )
        prior.account(folder)
    checks = read(folder / "pruebas.json")
    tests = checks["tests"]
    assert checks["clippy"] and len(tests) == len(set(tests)) == (129 if win else 130)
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
    assert (
        current["cli"] == previous["cli"]
        and "photo::tests::export_preserves_optional_processing_and_per_output_history"
        in tests
    )
    cli_tests = read(old / "consola.json")
    assert len(cli_tests) == len(set(cli_tests)) == (48 if win else 47)
    assert sum("thumbnail::tiff_reader::tests::" in name for name in tests) == 3
    panels(folder, previous, current)
    batch(folder, current["cli"])
    design(folder, previous, current)
    return earlier.direct(old)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packages", action="store_true")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    sources()
    hashes = manifest(HERE / "paquetes.sha256")
    previous = manifest(OLD / "paquetes.sha256")
    assert set(hashes) == set(previous) | {galeria.HTML}
    assert hashlib.sha256(galeria.render()).hexdigest() == hashes[galeria.HTML]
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
            "Pendientes la revisión de mejoras de la beta y las diferencias de escritorio y consola en Windows y Ubuntu."
        )
        return 1
    return 0


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O.")
    raise SystemExit(main())
