"""Comprueba los parches, los artefactos y las diferencias con la beta."""

import argparse
import hashlib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
OLD = RUST / "restauracion"
sys.path[:0] = [str(HERE), str(RUST), str(RUST.parent)]
from manual_nativo.documentos import MANUALS, check
from parches.repetir import COMMANDS, ICC, sha
from parches.repetir import cases as examples
from restauracion import comprobar as prior

last, lab, pkg, history = prior.last, prior.lab, prior.pkg, prior.history
read, digest, manifest, EMPTY = prior.read, prior.digest, prior.manifest, prior.EMPTY
RELEASE = RUST / "target/parches-amhw7hk9"


def sources():
    for folder in (HERE, OLD, prior.OLD, prior.prior.OLD, last.OLD, last.batch.HERE):
        pkg.prior.receipts(folder, manifest(folder / "SHA256SUMS"))
    assert (
        digest(OLD / "sources.json")
        == "ed8df1296552d7ceb4d942d03e0de361189bbe59744e2ea9030ffe10a31584d8"
    )
    old, now = read(OLD / "sources.json"), read(HERE / "sources.json")
    assert len(now) == 937 and now.keys() == old.keys() | {
        "rust/restauracion/SHA256SUMS",
        "rust/app/src/samples.rs",
    }
    assert {k for k in old if old[k] != now[k]} == {
        "rust/README.md",
        "rust/HANDOFF.md",
        "rust/app/src/builder.rs",
        "rust/app/src/calibration.rs",
        "rust/app/src/cgats.rs",
        "rust/app/src/main.rs",
        "rust/app/src/profile.rs",
    }
    pkg.prior.receipts(RUST.parent, now)


def patches(folder, previous, current):
    record = read(folder / "parches.json")
    assert record["cli"] == {"before": previous, "current": current}
    assert record["args"] == COMMANDS
    cases = record["cases"]
    inputs = HERE / "data" / folder.name
    assert set(record["input"]) == {"samples.json", "carta.icc", "base.yml"}
    for name, digest_value in record["input"].items():
        assert digest(inputs / name) == digest_value
    examples_data = examples(read(inputs / "samples.json"))
    names = set(examples_data)
    for name, raw in examples_data.items():
        assert cases["cgats/" + name]["samples"] == (None if raw is None else sha(raw))
    assert (
        sum(
            v["results"]["python"] == v["results"]["current"]
            and v["results"]["current"]["code"] == 0
            for v in cases.values()
        )
        == 34
    )
    assert sum(
        v["results"]["python"]["code"] == v["results"]["current"]["code"]
        for v in cases.values()
    ) == (193 if folder.name == "windows" else 191)
    assert len(names) == 50 and len(cases) == 212
    assert set(cases) == {
        f"{cmd}/{case}" for cmd in COMMANDS for case in (ICC if cmd == "icc" else names)
    }
    bad = {"id-vacio", "id-duplicado", "id-linea", "ratio-exceso", "rgb-infinito"}
    quoted = {"id-espacio", "id-hash", "id-comillas"}
    common = {"valido", "version-num", "id-num", "rgb-cadenas", "lab-cadenas"}
    temporal = common | {
        "menos-strategy",
        "sin-sample_center",
        "sin-sampling_parameters",
        "lab-ninguno",
        "ratio-texto",
        "titulo-utf",
    }
    unequal = {
        "build": bad,
        "calibration": bad,
        "validate": bad,
        "cgats": bad | quoted | temporal | {"id-utf", "titulo-linea"},
        "icc": ICC,
    }
    previous_unsupported = {
        "build": 33,
        "validate": 31,
        "calibration": 27,
        "cgats": 34,
        "icc": 6,
    }
    success = {"build": 0, "validate": 16, "calibration": 18, "cgats": 14, "icc": 8}
    for cmd in COMMANDS:
        subset = {
            k.split("/")[1]: v["results"]
            for k, v in cases.items()
            if k.startswith(cmd + "/")
        }
        assert (
            sum(r["before"]["code"] == 125 for r in subset.values())
            == previous_unsupported[cmd]
        )
        assert sum(r["current"]["code"] == 0 for r in subset.values()) == success[cmd]
        assert {n for n, r in subset.items() if r["python"] != r["current"]} == unequal[
            cmd
        ]
    for key, trial in cases.items():
        cmd, name = key.split("/")
        assert trial["samples"] == cases["cgats/" + name]["samples"]
        py, cur = [trial["results"][k] for k in ("python", "current")]
        a, b = [trial["checks"][k] for k in ("python", "current")]
        if cur["code"] == 0:
            assert cur["stdout"] != EMPTY and cur["files"] and cur["stderr"] == EMPTY
        else:
            assert cur["code"] == 2 and cur["stdout"] == EMPTY and not cur["files"]
            assert (
                b["message"].startswith("ERROR: ")
                and hashlib.sha256(b["message"].encode()).hexdigest() == cur["stderr"]
            )
        if name in bad:
            assert cur["code"] == 2
        if cmd == "cgats" and name in temporal | quoted:
            assert set(cur["files"]) == set(py["files"]) == {"tabla.ti3"}
            assert (cur["stdout"], cur["stderr"]) == (py["stdout"], py["stderr"])
            t = b["table"]
            assert (
                t["declared"] == t["rows"] == (23 if name == "lab-ninguno" else 24)
                and t["columns"]
            )
            assert (t["remaining"] == a["table"]["remaining"]) == (name in temporal)
            if name in common | quoted:
                assert len(b["colprof"]) == 64
        if key == "cgats/id-linea":
            assert a["table"]["declared"] == 24 and a["table"]["rows"] == 25
        if key == "cgats/id-utf":
            assert py["files"] == {"tabla.ti3": EMPTY}
        if key == "cgats/rgb-infinito":
            assert py["code"] == 0 and not a["table"]["columns"]
        if cmd == "icc":
            if name in common:
                assert {k: v for k, v in cur.items() if k != "files"} == {
                    k: v for k, v in py.items() if k != "files"
                }
                assert (
                    set(cur["files"])
                    == set(py["files"])
                    == {"camara.icc", "camara.profile.json", "control.json"}
                )
                assert {
                    f for f in cur["files"] if cur["files"][f] != py["files"][f]
                } == {"camara.icc"}
                assert a["remaining"] == b["remaining"] and a["created"] != b["created"]
                assert a["validation"] == b["validation"]
            if name in quoted:
                assert py["code"] == 2 and cur["code"] == 0
            if name in common | quoted:
                assert len(b["validation"]) == 64
    assert record["preservation"].keys() == {"calibration", "cgats"}
    for cmd, by_side in record["preservation"].items():
        for side, result in by_side.items():
            assert result["code"] == (125 if side == "before" else 2)
            assert result["original"] == hashlib.sha256(b"anterior").hexdigest()
            assert (result["original"] == result["output"]) == (side != "python")
            if cmd == "cgats" and side == "python":
                assert result["output"] == EMPTY
    differences = sum(len(s) for s in unequal.values())
    print(
        folder.name,
        "· 212 pruebas de muestras, 164 idénticas a la beta, 131 respuestas 125 eliminadas. Dos destinos protegidos.",
    )
    return differences


def validate(system, hashes, packages):
    folder = HERE / "results" / system
    old = OLD / "results" / system
    win = system == "windows"
    filename = "probraw-ui" + (".exe" if win else "")
    payload, ancestor = [manifest(d / "payload.sha256") for d in (folder, old)]
    assert ancestor.keys() == payload.keys() and {
        k for k in ancestor if ancestor[k] != payload[k]
    } == {"probraw" + (".exe" if win else "")}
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

    assert current["desktop"] == previous["desktop"]
    prior.design(old)
    tests = read(folder / "consola.json")
    assert tests["clippy"] and len(tests["tests"]) == (68 if win else 69)
    before, now = set(read(old / "consola.json")["tests"]), set(tests["tests"])
    assert before - now == {"cgats::tests::failure_and_delegation_precede_writes"}
    assert now - before == {
        "cgats::tests::sample_errors_preserve_new_and_existing_outputs",
        "samples::tests::one_id_one_token",
        "samples::tests::conversion_preserves_report_identifiers_and_declared_metadata",
        "samples::tests::reject_ambiguous_ids_and_non_finite_samples",
        "calibration::tests::invalid_recipe_destination_preserves_previous_profile",
    }
    original = read(old / "actual.json")
    new = read(folder / "actual.json")
    assert original.keys() == new.keys()
    for k, row in original.items():
        a, b = row["python"], row["rust"]
        assert a["status"] == b["status"] == new[k]["rust"]["status"]
        assert a["stderr"] == b["stderr"] and a["changed"] == b["changed"] == []
        assert (a == b) == (new[k]["python"] == new[k]["rust"])
        assert new[k]["python"]["status"] == new[k]["rust"]["status"]
        assert new[k]["python"]["stderr"] == new[k]["rust"]["stderr"]
        assert new[k]["python"]["changed"] == new[k]["rust"]["changed"] == []
    return (
        history.earlier.direct(folder),
        prior.balances(folder, previous["cli"], current["cli"]),
        patches(folder, previous["cli"], current["cli"]),
    )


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
    }
    if args.packages:
        pkg.prior.receipts(RELEASE, hashes)
    differences = [validate(s, hashes, args.packages) for s in ("windows", "linux")]
    assert differences == [(5, 15, 48), (4, 15, 48)]
    rows = list(prior.frames())
    assert len(rows) == 96 and sum(not r[-1] for r in rows) == 16
    if args.packages:
        lab.viewer.check(RELEASE / lab.HTML, rows)
        lab.check_gallery(RELEASE / lab.HTML, OLD / "results")
        lab.galeria.render(RELEASE / lab.galeria.GALLERY)
        lab.pantallas.HERE = prior.prior.prior.OLD
        lab.pantallas.render(RELEASE / lab.pantallas.HTML)
    if args.strict and (
        any(n for pair in differences for n in pair) or any(row[-1] for row in rows)
    ):
        print(
            "Pendientes de revisión las muestras, los perfiles ICC, las sesiones, las recetas, los informes, los mensajes, las salidas y el diseño en Windows y Ubuntu."
        )
        return 1
    return 0


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O.")
    raise SystemExit(main())
