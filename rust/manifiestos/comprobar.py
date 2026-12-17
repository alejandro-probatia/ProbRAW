"""Check the two packaged applications and the interrupted, concurrent and sequential exports."""

import argparse
import hashlib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
sys.path[:0] = [str(RUST), str(RUST.parent)]
from manifiestos import lotes
from manual_nativo.documentos import MANUALS, check
from reservas import comprobar as history
from reservas.probar import PROOF

RELEASE = RUST / "target/manifiestos-w0qja91g"
OLD = RUST / "reservas"
read, digest, manifest = history.read, history.digest, history.manifest
pkg, lab, prior = history.pkg, history.lab, history.prior


def sources():
    for directory in (HERE, OLD, history.OLD):
        pkg.prior.receipts(directory, manifest(directory / "SHA256SUMS"))
    assert (
        digest(OLD / "sources.json")
        == "198bae4841754b4227adb35035c87b9d7c7c0a8e5e1a783866db364cdd5b3ce2"
    )
    before, after = read(OLD / "sources.json"), read(HERE / "sources.json")
    assert set(after) == set(before) | {
        "rust/reservas/SHA256SUMS",
        "rust/app/src/batch/locks.rs",
        "rust/app/src/batch/pending.rs",
    }
    assert {k for k in before if before[k] != after[k]} == {
        "rust/README.md",
        "rust/HANDOFF.md",
        "rust/app/Cargo.toml",
        "rust/app/src/batch.rs",
        "rust/app/src/batch/history.rs",
        "rust/app/src/workflow/measure.rs",
        "rust/c2pa-io/src/lib.rs",
        "rust/c2pa-io/src/sdk.rs",
        "rust/c2pa-io/src/sdk/writer.rs",
        "rust/proof-rs/src/port.rs",
        "rust/proof-rs/src/port/export.rs",
        "rust/units.json",
    }
    pkg.prior.receipts(RUST.parent, after)
    proof = next(
        x for x in read(RUST / "units.json")["units"] if x["crate"] == "proof-rs"
    )
    assert proof["recorded"] == proof["exact"] == 775 and proof["checks"] == 20
    assert proof["held_out"]["fresh"] == 46 and not proof["held_out"]["failed"]
    gate = read(HERE / "results/windows/proof.json")
    assert gate["held_out"] == proof["held_out"]
    assert len(gate["checks"]) == 20 and all(gate["checks"].values())
    assert "775/775" in gate["diff"] and "1113/1113" in gate["fuzz"][-1]
    assert gate["cli"].startswith("61 matching") and gate["signed"].startswith(
        "12 synthetic"
    )
    assert "invalid type: map, expected path string" in gate["benchmark"]


def proofs(item):
    assert len(item["checks"]) == 2
    assert all(
        v["exit"] == 0 and len(bytes.fromhex(v["stdout"])) == 32 for v in item["checks"]
    )
    assert len({item[k] for k in ["proof", "input", "tiff", "audit"]}) >= 3


def interruptions(folder, cli, intermediate):
    before = read(folder / "abandonados.json")
    current = read(folder / "corte.json")
    assert before["cli"] == intermediate and current["cli"] == cli
    for stage, expected in [(before, 3), (current, 0)]:
        invalid = stage["unrelated"]
        assert invalid["exit"] == 2 and invalid["error"].startswith(
            "ERROR: No se puede actualizar el manifiesto"
        )
        assert (
            invalid["files"]["out/batch_manifest.json"]
            == hashlib.sha256(b"documento ajeno").hexdigest()
        )
        first = stage["interrupted"]
        assert first["exit"] != 0 and not first["next_exit"] and first["requests"] == 1
        assert len(first["extra"]) == expected and all(
            p.startswith("out/.tmp") for p in first["extra"]
        )
        proofs(first["verification"])
        signed = stage["signed"]
        assert set(signed["targets"]) == {lotes.qa.V3, lotes.qa.V4}
        assert signed["requests"] == 2
        hashes = {first["archive"], first["current"]}
        for entry in signed["targets"].values():
            proofs(entry["verification"])
            assert len(bytes.fromhex(entry["c2pa"])) == 32
            hashes.add(entry["manifest"])
        assert len(hashes) == 4 and sorted(hashes) == signed["manifests"]
    multi = current["multiple"]
    assert multi["exit"] and multi["requests"] == 2 and not multi["next_exit"]
    assert len(multi["verification"]) == 2 and len(multi["files"]) == 11
    for item in multi["verification"]:
        proofs(item)
        path = "out/" + Path(item["source"]).name
        assert item["tiff"] == multi["files"][path]
        assert item["proof"] == multi["files"][path + PROOF]


def batches(folder, base, cli):
    win = folder.name == "windows"
    intermediate = manifest(folder / "intermedio.sha256")[
        "probraw.exe" if win else "probraw"
    ]
    assert len({base, cli, intermediate}) == 3
    counts = []
    for name, exe in (
        ("python", base),
        ("anterior", base),
        ("intermedio", intermediate),
        ("lotes", cli),
    ):
        data = read(folder / (name + ".json"))
        assert data["cli"] == exe and list(data["cases"]) == lotes.SCENARIOS
        total = reports = 0
        for case, record in data["cases"].items():
            rows = record["processes"]
            assert len(rows) == 3
            total += sum(r["exit"] == 0 for r in rows)
            reports += len(record["reports"])
            if exe == base:
                continue
            lotes.validate(case, record, data["controls"])
            for r in rows:
                item = r["verification"]
                proofs(item)
                assert record["files"][item["source"]] == item["input"]
                assert record["files"][r["output"]] == item["tiff"]
                assert record["files"][r["output"] + PROOF] == item["proof"]
                assert (
                    record["files"][
                        "{}/_linear_audit/{}.scene_linear.tiff".format(
                            Path(r["output"]).parent, Path(r["output"]).stem
                        )
                    ]
                    == item["audit"]
                )
            if case == "identidad":
                assert len(bytes.fromhex(record["new_public_key"])) == 32
        counts.append((total, reports))
    assert (
        counts == ([(20, 11), (13, 9)] if win else [(21, 11), (11, 7)]) + [(21, 21)] * 2
    )
    interruptions(folder, cli, intermediate)
    print(
        folder.name,
        "· Lotes terminados e informes conservados",
        counts,
        "· Dos interrupciones superadas",
    )


def regression(folder, base, cli):
    win = folder.name == "windows"
    record = read(folder / "rutas.json")
    assert (record["before"], record["current"]) == (base, cli)
    cases = record["cases"]
    assert len(cases) == 25 and record["symlinks"]
    control = read(OLD / "results" / folder.name / "rutas.json")["cases"]
    assert cases.keys() == control.keys()
    pairs = verified = exact = 0
    for name, case in cases.items():
        a, b = case["python"], case["rust"]
        exact += a == b
        expected = control[name]["rust"]
        assert not b["changed"] and b["status"] == expected["status"] == a["status"]
        assert (
            b.get("paths") == expected.get("paths")
            and b["stderr"] == expected["stderr"]
        )
        tiffs = {k: h for k, h in b["files"].items() if k.endswith(".tiff")}
        assert tiffs == {
            k: h for k, h in expected["files"].items() if k.endswith(".tiff")
        }
        pairs += len(tiffs)
        for proof in case.get("verified", []):
            assert proof["verified"] == ["rust", "python"] and len(proof["checks"]) == 2
            assert all(r["status"] == 0 for r in proof["checks"])
            for k in ("tiff", "audit", "proof"):
                assert proof["assets"][proof[k]] == b["files"][proof[k]]
            verified += 1
    assert (pairs, verified, exact) == (52, 15, 3 if win else 7)
    run = read(folder / "concurrencia.json")
    assert run["cli"] == cli and len(run["rounds"]) == 12
    assert (
        run["expected"]
        == read(OLD / "results" / folder.name / "concurrencia.json")["expected"]
    )
    for row in run["rounds"]:
        built = row["before"].copy()
        assert len(row["results"]) == 4
        for name, r in row["results"].items():
            assert (
                not r["status"] and list(r["files"].values()) == run["expected"][name]
            )
            assert not built.keys() & r["files"].keys()
            built.update(r["files"])
        assert row["after"] == built
    print(
        folder.name,
        "· Regresión de 25 escenarios. Coincidencias completas con la beta",
        exact,
    )
    return len(cases) - exact


def clock(folder, cli):
    win = folder.name == "windows"
    data = read(folder / "reloj.json")
    assert data["cli"] == cli
    assert set(data["cases"]) == {"lote", "tiff", "auditoria", "simultaneos"} | (
        set() if win else {"simultaneos-caso"}
    )
    differences = 0
    total = 0
    for key, run in data["cases"].items():
        a, b, r = [run[k] for k in ("python", "rust", "replay")]
        assert a["status"] == b["status"] == r["status"] == 0
        assert a["files"].keys() == b["files"].keys() and b["files"] == r["files"]
        assert b["stdout"] == r["stdout"] and b["times"] == r["times"]
        assert len(b["files"]) == (7 if key.startswith("simultaneos") else 4)
        total += len(b["files"])
        noise = {"stderr": ["Matplotlib"]} if win and key == "simultaneos" else {}
        assert run["replay_diff"] == noise
        assert (b["stderr"] != r["stderr"]) == bool(noise)
        changed = {k for k, h in a["files"].items() if b["files"][k] != h}
        if changed:
            assert a["times"] != b["times"] and a["stdout"] != b["stdout"]
            assert set(run["python_diff"]) == set(noise) | changed | {"stdout"}
            for filename in ("out/batch_manifest.json", "stdout"):
                count = sum(name.endswith(PROOF) for name in changed)
                assert count > 0
                assert (
                    run["python_diff"][filename] == [".entries[].proof_sha256"] * count
                )
            for filename in changed - {"out/batch_manifest.json"}:
                assert filename.endswith(PROOF) and run["python_diff"][filename] == [
                    ".generated_at_utc",
                    ".signature.signed_payload_sha256",
                    ".signature.value",
                ]
            differences += 1
        else:
            assert run["python_diff"] == noise and a["stdout"] == b["stdout"]
    assert differences == (3 if win else 2)
    print(
        folder.name, "· Lotes repetidos con reloj de control. Archivos idénticos", total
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
        # In the new Windows session two widgets moved by exactly the same
        # amount in Python and Rust. Preserve both original coordinate sets.
        moved = {
            k: [a - b for a, b in zip(value, old[size]["native"][k], strict=True)]
            for k, value in scene["native"].items()
            if value != old[size]["native"][k]
        }
        assert moved == (
            {"dir_tree": [0, -16, 0, 16], "session_dir_exports": [0, -4, 0, 0]}
            if folder.name == "windows"
            else {}
        )
        for name in moved:
            for frame in (scene, old[size]):
                assert frame["native"][name] == frame["python"][name]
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
    } == {filename, "probraw.exe" if win else "probraw"}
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
    assert current["cli"] != previous["cli"]
    assert any("aliases_lock_once" in name for name in tests)
    assert any("archive_preserves_bytes" in name for name in tests)
    batches(folder, previous["cli"], current["cli"])
    conflicts = regression(folder, previous["cli"], current["cli"])
    clock(folder, current["cli"])
    design(folder)
    return history.earlier.direct(folder), conflicts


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
    assert differences == [(5, 22), (4, 18)]
    rows = list(frames())
    assert len(rows) == 96 and sum(not r[-1] for r in rows) == 16
    if args.packages:
        lab.viewer.check(RELEASE / lab.HTML, rows)
        lab.check_gallery(RELEASE / lab.HTML, HERE / "results")
        lab.galeria.render(RELEASE / lab.galeria.GALLERY)
        lab.pantallas.HERE = prior.OLD
        lab.pantallas.render(RELEASE / lab.pantallas.HTML)
    if args.strict and (
        any(n for values in differences for n in values) or any(row[-1] for row in rows)
    ):
        print(
            "Pendientes de revisión las diferencias de salida, los mensajes y las ventanas en Windows y Ubuntu."
        )
        return 1
    return 0


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O.")
    raise SystemExit(main())
