"""Verificar la conservación de originales, las dos salidas de revelado y los paquetes."""

import argparse
import hashlib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
sys.path[:0] = [str(RUST), str(RUST.parent)]

from mandos import galeria
from manual_nativo import comprobar as prior
from manual_nativo.documentos import MANUALS, check
from miniaturas import comprobar as earlier
from reservas import archivos
from reservas.probar import BATCH, IMAGE, LINKS, MAP, OUT, PAIRS, PROOF, V2

RELEASE = RUST / "target/reservas-c06jdovv"
OLD = RUST / "mandos"
read, digest, manifest = prior.read, prior.digest, prior.manifest
pkg, lab = prior.pkg, prior.lab


def sources():
    for directory in (HERE, OLD, prior.OLD):
        pkg.prior.receipts(directory, manifest(directory / "SHA256SUMS"))
    assert (
        digest(OLD / "sources.json")
        == "7ce1d467aa846e2028d4120fdc026e30fb2bb498d9dc73c56a1052907a292d3f"
    )
    before, after = read(OLD / "sources.json"), read(HERE / "sources.json")
    assert set(after) == set(before) | {
        "rust/mandos/SHA256SUMS",
        "rust/app/src/develop/outputs.rs",
    }
    assert {k for k in before if before[k] != after[k]} == {
        "rust/README.md",
        "rust/HANDOFF.md",
        "rust/app/src/batch.rs",
        "rust/app/src/develop.rs",
        "rust/app/src/publication.rs",
    }
    pkg.prior.receipts(RUST.parent, after)


def output_cases(folder, previous, current):
    win = folder.name == "windows"
    record = read(folder / "rutas.json")
    assert record["before"] == previous["cli"] and record["current"] == current["cli"]
    assert record["symlinks"] and len(bytes.fromhex(record["public_key"])) == 32
    rows = record["cases"]
    pairs = dict(PAIRS)
    pairs["mayusculas"] = (
        OUT,
        "out/LUZ.tiff",
        OUT,
        "out/LUZ_v002.tiff" if win else "out/LUZ.tiff",
    )
    batches = dict(BATCH)
    batches["simultaneos-caso"] = ["out/Luz.tiff", V2 if win else OUT]
    assert set(rows) == set(pairs) | set(batches) and len(rows) == 25
    empty = hashlib.sha256(b"").hexdigest()
    # Independent reference images. The named derivatives of either input
    # must always be identical to this source's first unambiguous render.
    controls = rows["libre"]["python"]["files"]
    assert controls[OUT] != controls[MAP]
    batch = rows["simultaneos"]["python"]["files"]
    assert (
        batch[OUT] != batch[V2]
        and batch["out/_linear_audit/luz_v002.scene_linear.tiff"] == controls[MAP]
    )
    assert rows["lote"]["python"]["files"][OUT] == batch[V2]
    expected = {
        "orig/luz.tiff": (batch[V2], controls[MAP]),
        "orig/luz.png": (batch[OUT], batch["out/_linear_audit/luz.scene_linear.tiff"]),
    }
    beta_damage = {"firma", "firma-vinculada", "siguientes", "simultaneos-firma"}
    if not win:
        beta_damage.add("tiff-colgante")
    assert {k for k, v in rows.items() if v["python"]["changed"]} == beta_damage
    assert rows["firma-vinculada"]["python"]["changed"] == [IMAGE, OUT + PROOF]
    assert (
        rows["firma-vinculada"]["inputs"][IMAGE]
        == rows["firma-vinculada"]["inputs"][OUT + PROOF]
    )
    assert (
        rows["firma-vinculada"]["python"]["files"][IMAGE]
        == rows["firma-vinculada"]["python"]["files"][OUT + PROOF]
    )
    assert rows["mismo"]["python"]["files"] == {OUT: controls[OUT]}
    assert rows["fallo-final"]["python"]["files"] == {MAP: controls[MAP]}
    assert sum(v["anterior"]["status"] == 125 for v in rows.values()) == (
        10 if win else 12
    )
    assert {
        k for k, v in rows.items() if v["python"]["stderr"] != v["rust"]["stderr"]
    } == ({"simultaneos", "simultaneos-firma", "simultaneos-caso"} if win else set())
    exact = verified = outputs = 0
    for key, trial in rows.items():
        a, b = trial["python"], trial["rust"]
        exact += a == b
        assert trial["inputs"][IMAGE] == digest(RUST / "fixtures/images/ramp.tiff")
        assert not b["changed"] and not (trial["inputs"].keys() & b["files"].keys())
        if key in LINKS:
            assert trial["inputs"][LINKS[key]] == "link:inexistente"
            assert not any(n.endswith("inexistente") for n in b["files"])
        if key.startswith("fallo-"):
            assert a["status"] == b["status"] == 2 and not b["files"]
            assert a["message"] == b["message"] and a["stderr"] == b["stderr"]
            assert a["stdout"] == b["stdout"] == empty
            continue
        assert (
            a["status"] == b["status"] == 0
            and b["stdout"] != empty
            and b["stderr"] == empty
        )
        if key in pairs:
            paths = list(pairs[key][2:])
            assert b["paths"] == paths
            assert b["files"] == {
                paths[0]: controls[OUT],
                paths[1].replace("sub/../", ""): controls[MAP],
            }
            outputs += 1
            continue
        paths = batches[key]
        assert b["paths"] == paths and len(paths) == len(trial["verified"])
        sources = (
            [("orig/Luz.png" if key == "simultaneos-caso" else "orig/luz.png")]
            if len(paths) == 2
            else []
        ) + [IMAGE]
        assert (
            len(b["files"]) == 1 + 3 * len(paths)
            and "out/batch_manifest.json" in b["files"]
        )
        for item, tiff, src in zip(trial["verified"], paths, sources, strict=True):
            assert (item["tiff"], item["source"], item["proof"]) == (
                tiff,
                src,
                tiff + PROOF,
            )
            audit = "out/_linear_audit/" + Path(tiff).stem + ".scene_linear.tiff"
            assert item["audit"] == audit and item["verified"] == ["rust", "python"]
            assert len(item["checks"]) == 2 and all(
                result["status"] == 0 and result["stdout"] != empty
                for result in item["checks"]
            )
            assert item["assets"] == {
                src: trial["inputs"][src],
                **{n: b["files"][n] for n in (tiff, tiff + PROOF, audit)},
            }
            assert (b["files"][tiff], b["files"][audit]) == expected[src.lower()]
            verified += 1
    assert (outputs, verified) == (11, 15)
    assert exact == (4 if win else 7)
    print(
        folder.name,
        "· 25 escenarios, 26 pares TIFF, 15 Proof verificados en ambos programas. Coincidencias directas",
        exact,
    )
    return len(rows) - exact


def contention(folder, cli):
    win = folder.name == "windows"
    baseline = read(folder / "inicial.json")
    after = read(folder / "concurrencia.json")
    assert (
        baseline["cli"]
        == manifest(folder / "intermedio.sha256")["probraw.exe" if win else "probraw"]
    )
    assert (
        baseline["cli"] != after["cli"] == cli
        and baseline["expected"] == after["expected"]
    )
    assert len({d for pair in after["expected"].values() for d in pair}) == 8
    counts = []
    for stage in (baseline, after):
        count = 0
        assert len(stage["rounds"]) == 12
        for row in stage["rounds"]:
            built = row["before"].copy()
            assert built["Papel.tiff"] == hashlib.sha256(b"prior TIFF").hexdigest()
            assert (
                built["Papel_v003.tiff"] == hashlib.sha256(b"prior version").hexdigest()
            )
            assert (
                len(built) == 7
                and row["results"].keys() == stage["expected"].keys()
                and len(row["results"]) == 4
            )
            for name, run in row["results"].items():
                if run["status"] == 2:
                    assert run["error"].startswith("ERROR: [Errno 17] File exists:")
                else:
                    assert (
                        run["status"] == 0
                        and list(run["files"].values()) == stage["expected"][name]
                    )
                    assert not (built.keys() & run["files"].keys())
                    built.update(run["files"])
                    count += 1
            assert row["after"] == built
        counts.append(count)
    assert counts == ([14, 48] if win else [34, 48])
    print(
        folder.name,
        "· Procesos con ambos archivos sobre 48 antes y después del reintento",
        counts,
    )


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
                assert run["python_diff"][filename] == [".entries[].proof_sha256"]
            for filename in changed - {"out/batch_manifest.json"}:
                assert filename.endswith(PROOF) and run["python_diff"][filename] == [
                    ".generated_at_utc",
                    ".signature.signed_payload_sha256",
                    ".signature.value",
                ]
            differences += 1
        else:
            assert run["python_diff"] == noise and a["stdout"] == b["stdout"]
    assert differences == 1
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
        assert scene["native"] == old[size]["native"]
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
    } == ({filename, "probraw.exe"} if win else {"probraw"})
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
    assert checks["clippy"] and len(tests) == len(set(tests)) == 52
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
    conflicts = output_cases(folder, previous, current)
    contention(folder, current["cli"])
    clock(folder, current["cli"])
    design(folder)
    return earlier.direct(folder), conflicts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packages", action="store_true")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    sources()
    assert archivos.render() == (HERE / "archivos.html").read_bytes()
    hashes = manifest(HERE / "paquetes.sha256")
    previous = manifest(OLD / "paquetes.sha256")
    assert set(hashes) == set(previous)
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
    assert differences == [(5, 21), (4, 18)]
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
