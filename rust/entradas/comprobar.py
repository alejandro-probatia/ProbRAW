"""Verify the strict input comparisons, packages and visible desktop state."""

import argparse
import hashlib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
sys.path[:0] = [str(RUST), str(RUST.parent)]
from aumento import comprobar as earlier
from distribucion import comprobar as history
from entradas.comparar import HTML, RELEASE, read, records, viewer
from entradas.diferencial import additional, cases


def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def origin():
    previous = RUST / "aumento/sources.json"
    assert (
        digest(previous)
        == "33afbb8e573df8af25ad28fef5e29870ff57e5ca8633755c7869502afbeadec1"
    )
    before = read(previous)
    after = read(HERE / "sources.json")
    assert set(after) - set(before) == {"rust/aumento/SHA256SUMS"}
    assert not set(before) - set(after)
    assert {k for k in before if before[k] != after[k]} == {
        "rust/HANDOFF.md",
        "rust/README.md",
        "rust/app/src/batch.rs",
        "rust/app/src/cli.rs",
        "rust/app/src/develop.rs",
        "rust/app/src/libraw.rs",
        "rust/app/src/metadata.rs",
        "rust/app/src/raw.rs",
        "rust/app/src/units/raw.rs",
        "rust/chart-rs/src/raster.rs",
        "rust/desktop/README.md",
    }
    history.prior.receipts(RUST.parent, after)


def inspect_inputs(folder, run, win):
    system = folder.name
    old_run = next(
        iter(read(RUST / "aumento/results" / system / "packages.json").values())
    )["run"]
    assert old_run["cli"] != run["cli"]
    checks = read(folder / "checks.json")
    assert checks["camera"] == [
        "nef-wb (5520, 8288, 3) all 4 files matched byte for byte"
    ]
    for k, n in [("app", 46), ("chart", 5), ("tests2", 88 if win else 89)]:
        result = checks[k]
        assert not result["failed"] and not result["blas"]
        assert len(set(result["ok"])) == len(result["ok"]) == n
    assert (
        "raster::tests::short_tiff_headers_match_diagnostics" in checks["chart"]["ok"]
    )
    assert (
        checks["tests2"]["ok"]
        == read(RUST / "aumento/results" / system / "checks.json")["tests2"]["ok"]
    )
    current = read(folder / "final.json")
    exif = current["exif"]
    assert len(bytes.fromhex(exif)) == 32
    totals = {}
    files = 0
    for name in ("base", "base_sin", "final", "final_sin", "paquete", "adicional"):
        d = read(folder / (name + ".json"))
        before = name.startswith("base")
        extra = name == "adicional"
        tags = not name.endswith("_sin")
        assert d["originals"] and d["cli"] == (old_run if before else run)["cli"]
        assert d["exif"] == (exif if tags else None)
        assert all(d["inputs"][k] == h for k, h in current["inputs"].items())
        commands = list(additional() if extra else cases(tags))
        assert [x["args"] for x in d["cases"]] == commands
        assert len(commands) == (9 if extra else 48 if tags else 26)
        diffs = []
        outputs = []
        for i, row in enumerate(d["cases"]):
            p, r = row["python"], row["rust"]
            assert p.keys() == r.keys() == {"exit", "stdout", "stderr", "files"}
            for t in (p, r):
                for h in (t["stdout"], t["stderr"], *t["files"].values()):
                    assert len(bytes.fromhex(h)) == 32
            assert p["exit"] in (0, 2)
            fields = [k for k in p if p[k] != r[k]]
            assert fields == row["differences"]
            if fields:
                diffs.append((i, fields))
            if not before:
                assert p["exit"] == r["exit"]
                if not extra or i < 7:
                    assert p["files"] == r["files"]
                    outputs.extend(p["files"])
        if before:
            assert len(diffs) == (26 if tags else 12)
            assert sum(v["rust"]["exit"] == 125 for v in d["cases"]) == (
                24 if tags else 12
            )
        elif extra:
            assert diffs == [(7, ["stdout", "stderr"]), (8, ["stdout", "files"])]
            assert outputs == ["lineal.tiff", "out.tiff"]
            assert [v["rust"]["exit"] for v in d["cases"]] == [2] * 6 + [0] * 3
        else:
            assert diffs == ([(27 if tags else 25, ["stderr"])] if win else [])
            for i, _ in diffs:
                assert commands[i][:2] == ["develop", "cámara ñ.raw"]
            assert outputs == ["informe.json"] * 10 + (
                ["lineal.tiff", "out.tiff"] * 3 if tags else []
            )
            if name.startswith("final"):
                files += len(outputs)
        totals[name] = len(diffs)
    count = totals["final"] + totals["final_sin"]
    assert files == 26 and totals["paquete"] == totals["final"]
    print(
        f"{system} · {74 - count}/74 coincidencias completas, antes 36/74. Idénticos 20 informes y 6 TIFF. Paquete {48 - totals['paquete']}/48. Serie adicional 7/9, difieren dos lecturas del nombre con guion inicial."
    )
    names = read(folder / "nombres.json")
    assert names["cli"] == run["cli"] and names["exif"] == exif and names["originals"]
    assert names["input"] == current["inputs"]["camera.NEF"]
    hashes = set()
    assert len(names["cases"]) == 3
    for i, row in enumerate(names["cases"]):
        assert row["args"] == [
            "develop",
            "cámara ñ.NEF" if i == 1 else "camera.NEF",
            "--recipe",
            "r.yml",
            "--out",
            "out.tiff",
        ]
        assert row["with_exif"] == (i != 2)
        p, r = row["python"], row["rust"]
        assert (p == r) == row["equal"] == (not win or i != 1)
        assert (
            r["exit"] == 0
            and r["has_dimensions"] == row["with_exif"]
            and set(r["files"]) == {"out.tiff"}
        )
        hashes.add(r["files"]["out.tiff"])
        if not row["equal"]:
            assert (
                not p["files"] and p["exit"] == 2 and "Input/output error" in p["error"]
            )
            count += 1
    assert len(hashes) == 1
    print(
        f"{system} · Tres revelados del mismo NEF en Rust coinciden. En Python se completan {2 if win else 3} de tres."
    )
    return (
        count + totals["adicional"] + inspect_batches(folder, run, old_run, exif, win)
    )


def inspect_batches(folder, run, old_run, exif, win):
    prior = read(folder / "lote0.json")
    trial = read(folder / "lote.json")
    assert prior["source"] == trial["source"] and prior["exif"] == trial["exif"] == exif
    assert prior["cli"] == old_run["cli"] and trial["cli"] == run["cli"]
    assert (
        list(prior["cases"])
        == list(trial["cases"])
        == ["nef", "png", "tiff", "primero", "ultimo", "paralelo", "mixto"]
    )
    # The controls introduced with the zoom tests also apply to this release.
    earlier.RELEASE = RELEASE
    count = 0
    different_documents = 0
    for label, row in trial["cases"].items():
        old = prior["cases"][label]
        p, r = row["python"], row["rust"]
        assert old["names"] == row["names"] and old["args"] == row["args"]
        assert not old["same_error"] and old["python"]["exit"] == 2
        assert old["rust"]["exit"] == (2 if label in ("png", "tiff") else 125)
        assert p["originals"] and r["originals"]
        assert p["exit"] == r["exit"] == 2 and p["stdout"] == r["stdout"]
        assert (
            row["same_error"]
            and p["last_line"] == r["last_line"] != hashlib.sha256(b"").hexdigest()
        )
        warnings = win and label in ("paralelo", "mixto")
        assert p["warnings"] == (2 if warnings else 0) and r["warnings"] == 0
        assert (p["stderr"] != r["stderr"]) == warnings
        assert row["different"] == (["stderr"] if warnings else [])
        count += int(warnings)
        expected = {"out/_linear_audit"}
        if label in ("ultimo", "paralelo", "mixto"):
            index = "02" if label == "paralelo" else "01"
            expected |= {
                f"out/{index}.tiff",
                f"out/_linear_audit/{index}.scene_linear.tiff",
                f"out/{index}.tiff.probraw.proof.json",
                f"src/{index}.dng.probraw.json",
            }
        assert p["files"].keys() == r["files"].keys() == expected
        assert p["files"]["out/_linear_audit"] == "dir"
        changed = {k for k in expected if p["files"][k] != r["files"][k]}
        assert changed == row["documents"].keys()
        for key in changed:
            assert key.endswith(".json")
            fields = set(row["documents"][key])
            if key.endswith(".proof.json"):
                assert fields == {
                    ".generated_at_utc",
                    ".signature.signed_payload_sha256",
                    ".signature.value",
                }
            else:
                assert fields and fields <= {
                    ".created_at",
                    ".updated_at",
                    ".outputs[0].rendered_at",
                }
        different_documents += len(changed)
    print(
        f"{folder.name} · Siete lotes con los mismos códigos, mensajes finales y seis TIFF parciales idénticos. En {count} lotes difiere la salida de avisos y en {different_documents} de seis documentos cambian bytes."
    )
    return count + different_documents


def inspect_viewer(folder, run):
    data = read(folder / "pantalla.json")
    prev = read(RUST / "aumento/results/linux/pantalla.json")
    prior = next(iter(read(RUST / "aumento/results/linux/packages.json").values()))[
        "run"
    ]
    for record, expected in [(prev, prior), (data, run)]:
        assert (
            record["desktop"] == expected["desktop"]
            and record["scale"] == 1
            and record["dpi"] == 96
        )
        assert record["size"] == [1440, 900] and record["input"] == digest(
            RUST.parent / "testdata/charts/synthetic_colorchecker.tiff"
        )
        assert record["profile"] == read(folder / "general.json")["profile"]
        assert list(record["screens"]) == [
            "carta",
            "tecla",
            "rueda",
            "arrastre",
            "espacio",
            "real",
            "menos",
            "rejilla",
            "rejilla_ab",
            "rueda_ab",
            "resultado",
        ]
        assert len({f["png"] for f in record["python"].values()}) == 11
        for key, row in record["screens"].items():
            for side in ("python", "rust"):
                assert row[side] == record[side][key]["png"]
    assert sum(row["pixels"] > 0 for row in prev["screens"].values()) == 10
    assert not data["screens"]["carta"]["pixels"]
    diff = 0
    for row in data["screens"].values():
        if row["pixels"]:
            # Bounds describe the FULL window diff. The reader rechecks each RGB
            # pair in the HTML, including the timer. No masking or normalization.
            x, y, r, b = row["bounds"]
            assert 1378 <= x < r <= 1393 and 885 <= y < b <= 895
            diff += 1
        else:
            assert row["bounds"] is None and row["python"] == row["rust"]
    print(
        f"Ubuntu X11 · 11 ventanas del visor del paquete, {diff} diferencias en las cifras del tiempo de ajuste."
    )
    return diff


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packages", action="store_true")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    for folder in (
        HERE,
        RUST / "aumento",
        RUST / "reinicio",
        RUST / "monitor",
        RUST / "explorador",
        RUST / "instalacion",
        RUST / "sesiones",
        RUST / "lectura",
        RUST / "configuracion",
        RUST / "distribucion",
        RUST / "imagenes",
        RUST / "muestras",
        RUST / "opciones",
        RUST / "perfiles",
        RUST / "interaccion",
        RUST / "mediciones",
        RUST / "plataformas",
    ):
        history.prior.receipts(folder, history.manifest(folder / "SHA256SUMS"))
    origin()
    hashes = history.manifest(HERE / "paquetes.sha256")
    assert set(hashes) == {history.WIN, history.SETUP, history.LINUX, history.DEB, HTML}
    if args.packages:
        history.prior.receipts(RELEASE, hashes)
    # The controls introduced with the zoom tests also apply to this release.
    earlier.RELEASE = RELEASE
    count = 0
    for system in ("windows", "linux"):
        folder = HERE / "results" / system
        win = system == "windows"
        run = earlier.distribution(folder, hashes, args.packages, win)
        views = read(folder / "visual.json")
        assert set(views) == set(viewer.SIZES)
        for data in views.values():
            assert len(data["windows"]) == 12 and not data["differences"]
            assert not any(s["different_pixels"] for s in data["windows"].values())
        count += inspect_inputs(folder, run, win)
        count += earlier.inspect_folders(folder, run)
        if not win:
            count += inspect_viewer(folder, run)
        count += earlier.inventory_count(folder, win)
    rows = list(records())
    general = [
        r for r in rows if " · Carpetas" not in r[0] and "Visor y duración" not in r[0]
    ]
    assert (
        len(rows) == 241
        and len(general) == 118
        and all(row[-1] == 0 for row in general)
    )
    if args.packages:
        viewer.check(RELEASE / HTML, rows)
    matched = sum(row[-1] == 0 for row in rows)
    print(
        f"{matched} de {len(rows)} parejas con el mismo RGB. 72 de escritorio, 57 de X11 y 112 de navegación con sus controles."
    )
    print(
        "Rust Anything mantiene entradas sin cobertura acreditada en ambas plataformas."
    )
    if args.strict:
        print(
            "Equivalencia estricta pendiente por nombres de archivo, avisos, fechas, firmas, tiempos y diagnóstico C2PA."
        )
    missing = {"windows", "linux", "macos"} - set(history.PACKAGES)
    if missing:
        print("Sin comprobación nativa en " + ", ".join(sorted(missing)))
    return int(args.strict and bool(count or missing))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar Python sin -O")
    sys.exit(main())
