"""Cotejar las pruebas de la cola y la distribución de ProbRAW en Windows."""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
OLD = RUST / "cache_visible"
SUPPLEMENT = RUST / "contraprueba_windows"
RELEASE = RUST / "target/cola-windows-yw9rchsa"
FOLDER = HERE / "results/windows"
sys.path[:0] = [str(RUST), str(RUST.parent)]
from cache_visible import comprobar as history
from cola_interrumpida.comprobar import check_values
from cola_windows import panel

pkg, read, digest = history.pkg, history.read, history.digest
manifest, check, MANUALS = history.manifest, history.check, history.MANUALS
EMPTY = sha256(b"").hexdigest()
BASE = FOLDER


def sources():
    assert digest(OLD / "SHA256SUMS") == "06f5b7f03a3d9120f3a9a3222d62f9666a5609abd1ebef9f3454cccee1c8c62b"
    assert digest(SUPPLEMENT / "SHA256SUMS") == "7276bb384e8d1e367b8c6ec8950f5abfff46259bef40b464bf3c9714f570ae00"
    for d in (HERE, OLD, SUPPLEMENT):
        pkg.prior.receipts(d, manifest(d / "SHA256SUMS"))
    past, now = (read(d / "sources.json") for d in (OLD, HERE))
    assert len(now) == 961 and now.keys() == past.keys() | {
        "rust/cache_visible/SHA256SUMS", "rust/contraprueba_windows/SHA256SUMS",
        "rust/desktop/src/session/checkpoint.rs",
    }
    assert {k for k in past if past[k] != now[k]} == {
        "rust/README.md", "rust/HANDOFF.md",
        *("rust/desktop/src/" + path for path in (
            "delivery.rs", "editor/batch.rs", "editor/batch/direct.rs", "main.rs",
            "queue_run.inc", "session.rs", "session/profiles.rs", "session/queue.rs",
            "widgets.cpp"
        )),
    }
    pkg.prior.receipts(RUST.parent, now)


def last(case):
    return case.get("segunda", case["primera"])


def interruptions(previous, current):
    new, old, beta, legacy = [read(FOLDER / f"{n}.json")
                             for n in ("actual", "anterior", "beta", "legado")]
    assert new["probe"] != old["probe"] == beta["probe"] == legacy["old_probe"]
    assert legacy["probe"] == new["probe"]
    for item in (new, old, beta, legacy):
        assert item["desktop"] == (current if item is new or item is legacy else previous)["desktop"]
        assert item["cli"] == current["cli"] == previous["cli"]
        assert item["resume"] == ("python" if item is beta else "rust")
    new, old, beta, legacy = [item["cases"] for item in (new, old, beta, legacy)]
    removed = dict(antes=1, despues=1, segunda=1, todas=3, bloqueo=1, sesion=1,
                   paralelo=2, completa=3, raw=1)
    review = {"perfil", "firma", "cambiada", "falta"}
    assert new.keys() == old.keys() == removed.keys() | review | {"normal", "espacio", "directorio"}
    protected = new["normal"]["originals"]
    assert len(protected) == 8
    first = "01-azul_v002.tiff"
    third = "01-azul_v003.tiff"
    names = {first, "04-ámbar.tiff", "05-verde.tiff"}
    totals = Counter()
    for name, case in new.items():
        before, after = case["primera"], last(case)
        prior = old[name]
        for field in ("workers", "originals", "initial"):
            assert case[field] == prior[field]
        assert case["workers"] == (2 if name == "paralelo" else 1)
        assert protected.items() <= case["originals"].items()
        assert len(case["originals"]) == 8 + int(name == "raw")
        assert all(r["status"] in ("pending", "error") for r in case["initial"])
        assert ("segunda" in case) == (name != "normal")
        normal = name in {"sesion", "espacio", "bloqueo", "directorio", "normal"}
        assert before["exit"] == prior["primera"]["exit"] == (0 if normal else 77)
        active = name in removed or name in review
        assert before["has_run"] == active and before["journals"] == int(active)
        assert not prior["primera"]["has_run"]
        assert after["exit"] == 0 and not after["journals"] and not after["has_run"]
        assert after["ui"]["libre"] and len(after["session"]) == (0 if name == "completa" else 2)
        assert all(r["status"] == "error" for r in after["session"])
        assert {Path(r["source"].replace("\\", "/")).name for r in after["session"]} == (
            set() if name == "completa" else {"02-rota.jpg", "03-ausente.tiff"}
        )
        assert len(after["ui"]["final"]["queue"]) == len(after["session"])
        assert not any(".probraw-lote-" in f for f in after["extras"])
        start = after["ui"]["inicio"]
        n = removed.get(name, 0)
        assert len(start["queue"]) == int(start["count"]) == len(case["initial"]) - n
        if active:
            assert f"TIFF verificados: {n} · Filas restantes: {start['count']}" in start["status"]
            assert len(before["outputs"]) == (n or 1)
        if name in review:
            assert "Sin verificar: 1" in start["status"]
            assert start["queue"][0][2] == "error" and "Revise el TIFF" in start["queue"][0][-1]
        files, other = after["outputs"], last(prior)["outputs"]
        intentional = name in review - {"falta"}
        assert files.keys() == names | ({third} if intentional else set())
        assert len(other) - len(files) == n
        totals["old"] += len(other)
        totals["new"] += len(files)
        for key, result in files.items():
            assert result["tiff"] == other[key]["tiff"] and result["proof"] != other[key]["proof"]
            assert result["exposure"] == (0.75 if key == "04-ámbar.tiff" or
                                          (key == third and name == "perfil") else -0.5)
            if key == first and name in ("firma", "cambiada"):
                assert result["exit"] == 2
                assert result["image"] == (name == "firma")
                assert result["signature"] == (name == "cambiada")
                assert result["proof" if name == "firma" else "tiff"] == case["altered"]
                totals["rejected"] += 1
            else:
                assert result["exit"] == 0 and result["image"] and result["signature"]
                totals["verified"] += 1
        if name not in ("falta", "firma", "cambiada"):
            assert all(files[k] == rec for k, rec in before["outputs"].items())
        if name in ("bloqueo", "sesion"):
            assert before["ui"]["libre"] and len(before["ui"]["final"]["queue"]) == 4
            code = 5 if name == "bloqueo" else 112
            assert f"os error {code}" in before["ui"]["final"]["global"][0]
        if name in ("espacio", "directorio"):
            assert not before["outputs"] and len(before["session"]) == 5
            assert all(row["status"] == "error" for row in before["session"])
            code = 112 if name == "espacio" else 183
            assert f"os error {code}" in before["session"][0]["message"]
        if name == "raw":
            assert before["raw_history"] == after["raw_history"] == [first]
            assert last(prior)["raw_history"] == [first, third]
        if name == "perfil":
            assert start["queue"][0][1] == "Ajuste B"
        if name in ("antes", "despues", "paralelo"):
            assert before["session"][0]["status"] == ("done" if name == "despues" else "pending")
    assert totals == dict(old=65, new=51, rejected=2, verified=49)
    assert beta.keys() == {"antes", "despues", "todas"}
    assert legacy.keys() == beta.keys() | {"raw"}
    for kind, group in (("beta", beta), ("legado", legacy)):
        for name, case in group.items():
            assert case["originals"] == new[name]["originals"]
            assert case["primera"]["exit"] == 77 and not case["primera"]["has_run"]
            final = case["segunda"]
            assert final["exit"] == 0 and len(final["session"]) == 2
            if kind == "beta":
                assert final["ui"]["final"]["global"][0] == "Completado: OK"
                assert len(final["outputs"]) == len(last(old[name])["outputs"])
            else:
                assert len(final["outputs"]) == 3 + int(name == "antes")
    print("16 ensayos de cola · 65 a 51 TIFF. Se evitaron 14 repeticiones en 9 casos.")
    print("Tres reaperturas en la beta y cuatro con sesiones anteriores.")


def crops(current):
    previous = OLD / "results/windows/casos"
    cases = sorted(p.name for p in previous.glob("nuevo*"))
    assert len(cases) == 8 and sorted(p.name for p in (FOLDER / "casos").iterdir()) == cases
    count, hashes = 0, set()
    for name in cases:
        original = read(previous / name / "resultado.json")
        candidate = read(FOLDER / "casos" / name / "resultado.json")
        assert original["originals"] == candidate["originals"]
        assert candidate["desktop"] == current["desktop"] and candidate["cli"] == current["cli"]
        assert candidate["outputs"].keys() == original["outputs"].keys()
        assert candidate["states"].keys() == original["states"].keys()
        for key, state in candidate["states"].items():
            earlier = original["states"][key]
            if key not in candidate["outputs"]:
                assert state == earlier
            else:
                assert {**state, "report_sha256": earlier["report_sha256"]} == earlier
        for key, item in candidate["outputs"].items():
            old = original["outputs"][key]
            assert old == {**item, "proof": old["proof"]}
            assert item["proof"] != old["proof"] and item["exit"] == 0
            assert digest(RUST / "recorte/results/tiff" / (item["tiff"] + ".tiff")) == item["tiff"]
            a, b = candidate["states"][key], original["states"][key]
            assert a["report"] == b["report"] and a["report_sha256"] != b["report_sha256"]
            hashes.add(item["proof"])
            count += 1
        for key in ("segundo", "derecha", "real"):
            if key in candidate["states"] and "view" in candidate["states"][key]:
                assert candidate["states"][key]["view"] == original["states"][key]["view"]
    assert count == len(hashes) == 50
    print("50 TIFF idénticos al Rust anterior. Firmas válidas. Difieren los bytes de Proof y de los informes.")


def signatures(current):
    data = read(FOLDER / "firmas200.json")
    assert data["cli"] == current["cli"]
    assert data["script"] == digest(SUPPLEMENT / "verificar_firmas.py")
    reference = {}
    for case in (BASE / "casos").iterdir():
        records = read(case / "resultado.json")
        raw = records["originals"]["01_ORG/01_Muestra.dng"]
        for key, desc in records["outputs"].items():
            reference[case.name, key] = [desc["proof"], desc["tiff"], raw]
    assert len(reference) == 50
    seen = defaultdict(set)
    totals = Counter()
    for row in data["runs"]:
        tag = row["case"], row["image"]
        kind = row["check"]
        assert kind not in seen[tag] and kind in ("valida", "tiff", "raw", "firma")
        seen[tag].add(kind)
        inputs = row["inputs"]
        assert len(inputs) == 3 and all(len(bytes.fromhex(h)) == 32 for h in inputs)
        assert [x != y for x, y in zip(inputs, reference[tag], strict=True)] == [
            kind == "firma", kind == "tiff", kind == "raw"
        ]
        assert (row["signature"], row["tiff"], row["raw"]) == (
            kind != "firma", kind != "tiff", kind != "raw"
        )
        rust, beta = row["rust"], row["beta"]
        assert row["same"] is True and rust == beta
        assert rust["exit"] == (0 if kind == "valida" else 2)
        assert len(bytes.fromhex(rust["stdout"])) == 32
        assert rust["stdout"] != EMPTY and rust["stderr"] == EMPTY
        totals[kind] += 1
    assert len(seen) == 50 and all(len(v) == 4 for v in seen.values())
    assert len(data["runs"]) == 200 and set(totals.values()) == {50}
    print("Windows · 50 válidos y 150 rechazos. Coinciden los 200 códigos y ambas salidas.")


def validate(system, hashes, packages):
    assert system == "windows"
    folder = FOLDER
    old = OLD / "results/windows"
    payload = manifest(folder / "payload.sha256")
    ancestor = manifest(old / "payload.sha256")
    assert ancestor.keys() == payload.keys()
    assert {k for k in ancestor if ancestor[k] != payload[k]} == {"probraw-ui.exe"}
    assert check(system, payload) == {**{k: [21, 13] for k in MANUALS}, "LEEME.md": [2, 0]}
    records = read(folder / "packages.json")
    assert records.keys() == pkg.PACKAGES[system].keys()
    previous = next(iter(read(old / "packages.json").values()))["run"]
    current = {
        **previous,
        "manifest": digest(folder / "payload.sha256"),
        "desktop": payload["probraw-ui.exe"],
        "cli": payload["probraw.exe"],
    }
    assert len(payload) == current["files"] == 695
    assert hashes.keys() == {pkg.WIN, pkg.SETUP}
    assert records["zip"] == {"sha256": hashes[pkg.WIN], "run": current}
    installers = read(folder / "instalador.json")
    built = installers["original"]
    assert built["installer"] == hashes[pkg.SETUP] and built["zip"] == hashes[pkg.WIN]
    assert built["files"] == len(payload) + 1 and built["manifest"] == current["manifest"]
    assert built["installer"] != installers["second"]["installer"]
    assert {**installers["second"], "installer": built["installer"]} == built
    if packages:
        from diseno.instalador import inspect
        pkg.prior.receipts(RELEASE, hashes)
        pkg.prior.archive(RELEASE / pkg.WIN, payload)
        assert inspect(RELEASE / pkg.WIN, RELEASE / pkg.SETUP, folder / "payload.sha256") == built
    lines = read(folder / "autonomia.json")
    assert len(lines) == 21 and lines == read(old / "autonomia.json")
    assert sum("all 4 files matched byte for byte" in s for s in lines) == 10
    assert "Native matches: 40/40 (20 successful, 20 expected errors)" in lines
    tests, past = [read(d / "escritorio.json") for d in (folder, old)]
    assert tests["clippy"] and tests["nef"] == past["nef"] and len(tests["nef"]) == 2
    added = {
        "cancelled_run_leaves_no_marker_or_directory",
        "foreign_and_invalid_records_never_retire_a_row",
        "journal_name_is_a_single_private_component",
        "missing_delivery_stays_visible_and_cleanup_waits_for_a_successful_save",
        "raw_requires_matching_tiff_and_proof_in_the_sidecar",
    }
    assert set(tests["normal"]) == set(past["normal"]) | {
        "session::checkpoint::tests::" + name for name in added
    }
    assert len(set(tests["normal"])) == len(tests["normal"]) == 178
    assert set(tests["normal"]).isdisjoint(tests["nef"])
    print("Windows · 40 casos de consola y 180 pruebas del escritorio. ZIP e instalador identificados.")
    interruptions(previous, current)
    check_values(folder, read(folder / "cola/anterior.json"), current)
    for flag in ("actual", "sin-firma"):
        cases = read(folder / "cola" / f"{flag}.json")["runs"]["directo"]
        rows = cases["states"]["reparada"]["queue"]
        assert len(rows) == (4 if flag == "sin-firma" else 0)
        assert all("pip install" in row[5] for row in rows)
    assert "c2pa/c2pa_c.dll" in payload
    pairs = read(folder / "parejas.json")
    assert len(pairs) == 4 and sum(len(entry["frames"]) for entry in pairs.values()) == 48
    for size, data in pairs.items():
        assert data["before"] == previous["desktop"] and data["after"] == current["desktop"]
        assert data["requested"] == size
        assert data["previous"] == data["native"] and len(data["native"]) == 25
        assert data["old_differences"] == data["differences"] and len(data["differences"]) == 3
    assert sum(frame["pixels"] == 0 for p in pairs.values() for frame in p["frames"].values()) == 37
    crops(current)
    signatures(current)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packages", action="store_true")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    sources()
    validate("windows", manifest(HERE / "paquetes.sha256"), args.packages)
    assert (HERE / "analisis.html").read_text("utf8") == panel.render()
    assert read(HERE / "results/navegador.json") == [
        {"width": w, "groups": 34, "images": 12, "overflow": 0, "actual": len(panel.RECENT)}
        for w in (1440, 390)
    ]
    print("Pendientes en Windows · firmas y fechas, compresión, mensajes y pruebas del escritorio físico.")
    return int(args.strict)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O.")
    sys.exit(main())
