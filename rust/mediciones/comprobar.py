"""Verifica los datos medidos y las entregas. --strict exige el cierre de la migración."""
import argparse
import base64
import hashlib
import io
import json
from pathlib import Path
import re
import sys

from visor import VIEWER, records, template

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
ROOT = RUST.parent
sys.path.insert(0, str(RUST))
from consola.comprobar import prior, read

PACKAGES = {
    "windows": "probraw-0.4.4-rust-windows-x64-sfdb0pw9.zip",
    "linux": "probraw-0.4.4-rust-wsl2-linux-x64-m1hmwl1i.tar.gz",
}
SUCCESS = set("vertical sharp blur horizontal reversed rgb channel-flat axis diagonal halo textured".split())
SUCCESS.update(f"size-{i:02}" for i in range(12))
ERRORS = {"small", "flat"}


def same(record):
    assert record["equal"] is True and record["reference"] == record["native"]
    assert re.fullmatch("[a-f0-9]{64}", record["native"])


def measurements(folder, report, platform):
    data = read(folder / "measures.json")
    assert data["binary"] == report["measures"] and data["platform"] == platform
    assert {r["id"] for r in data["cases"]} == SUCCESS | ERRORS and len(data["cases"]) == 25
    for case in data["cases"]:
        if case["id"] in ERRORS:
            same(case["error"])
            continue
        for key in ("json", "csv", "tables", "reopened", "full_spectrum"):
            same(case[key])
        assert case["reopened"] == case["json"] and not case["fields"]
        assert set(case["curves"]) == {
            "esf", "lsf", "mtf", "mtf_extended", "chromatic_aberration", "chromatic_aberration_pixels"
        }
        for match, left, right in case["curves"].values():
            assert match == left == right

    auto = read(folder / "auto.json")
    assert auto["binary"] == report["auto"] and auto["platform"] == platform
    assert [r["total"] for r in auto["cases"]] == [111, 133]
    for case in auto["cases"]:
        assert case["differences"] == [] and case["best"] == case["native"]
        assert [case["best"][f + "_slider"] for f in ("amount", "radius")] == [120, 10]
        assert case["sha256"][0] == case["sha256"][1]

    plots = read(folder / "plots.json")
    assert plots["probe"] == report["plots"] and plots["platform"] == platform
    assert plots["qt"] == "6.11.0" and plots["matches"] == plots["total"] == 736
    assert len(plots["cases"]) == 23 and {c["case"] for c in plots["cases"]} == SUCCESS
    layout = {f"{code}{w}-{state}": [w, h] for code in ("ES", "LS", "MT", "CA")
              for w, h in ((497, 260), (944, 560)) for state in ("empty", "data", "hover", "clear")}
    for case in plots["cases"]:
        assert case["matches"] == len(case["pairs"]) == 32
        assert {p["pair"]: p["dimensions"] for p in case["pairs"]} == layout
        for p in case["pairs"]:
            assert not p["differences"] and p["rgba"][0] == p["rgba"][1]


def release(system, packages):
    folder = HERE / "results" / system
    report = read(folder / "release.json")
    files = report["files"]
    win = system == "windows"
    old = read(RUST / "plataformas" / "results" / system / "exercise.json")
    assert files["probraw-local" + (".exe" if win else "")] == old["cli_sha256"]
    assert "native/notices/pocketfft-LICENSE.md" in files
    assert len(files) == (49 if win else 90)
    assert not any(n.lower().endswith((".py", ".pyd", ".pem", ".key", ".nef")) for n in files)
    if packages:
        prior.archive(RUST / "target" / PACKAGES[system], files)
    tests = report["tests"]
    assert tests[:2] == ["Native matches: 40/40 (20 successful, 20 expected errors)", "Unsupported (0):"]
    assert [t.split()[0] for t in tests if t.endswith("all 4 files matched byte for byte")] == [
        "ramp", "synthetic", "odd-width", "png", "zip", "lzw", "zstd", "ramp-wb"
    ]
    assert tests[10].startswith("Inspector: 5 reports matched")
    assert [t.split()[0] for t in tests if "exact saved session" in t] == [
        "new", "current", "legacy", "paths", "sidecar", "controls"
    ]
    assert tests[-1] == f"Standalone checks passed with {3 if win else 8} pinned libraries and 23 command switches"
    for key, passed in (("desktop", 41 if win else 40), ("nef", 1), ("csv", 1)):
        rec = report["cargo"][key]
        assert rec["passed"] == len(set(rec["names"])) == passed and rec["ignored"] == int(key == "desktop")
    assert "editor::mtf::tests::tiff_editor_measures_optimises_and_reopens_a_saved_edge" in report["cargo"]["desktop"]["names"]
    measurements(folder, report, "win32" if win else "linux")
    print(system, "25/25 casos, 244/244 candidatos, 736/736 gráficas, 40/40 CLI, 32/32 archivos.")
    return files


def full_windows(files):
    folder = HERE / "results/linux"
    first, last = (read(folder / f"x11{suffix}.json") for suffix in ("-before", ""))
    assert first["desktop"] != last["desktop"] == files["probraw-desktop"]
    expected = read(RUST / "plataformas/results/linux/x11.json")
    for report in (first, last):
        assert report["scale"] == 1 and report["dpi"] == 96
        assert report["profile"] == expected["profile"]
        assert set(report["sizes"]) == set(expected["sizes"])
        for size, views in report["sizes"].items():
            assert set(views) == set(expected["sizes"][size])
            for key, row in views.items():
                if report is first and (size, key) == ("1440x900", "nitidez"):
                    assert row["pixels"] == 1248 and row["bounds"] == [1074, 291, 1318, 484]
                else:
                    assert row["pixels"] == row["max_channel"] == 0 and not row["bounds"]
                    assert row.get("image_pixels", 0) == 0
    print("X11 privado en WSL2. Primera prueba 42/43. Tras corregir Nitidez 43/43.")


def gallery():
    from PIL import Image

    html = (RUST / "target" / VIEWER).read_text(encoding="utf-8")
    def extract(key):
        start = "const " + key + "="
        line = next(line for line in html.splitlines() if line.startswith(start))
        return json.loads(line[len(start):-1])

    images, pairs = extract("images"), extract("records")
    assert html == template().replace("__PAIRS__", json.dumps(pairs)).replace("__IMAGES__", json.dumps(images))
    assert list(map(len, pairs)) == [736, 736, 43, 1]
    decoded = {}
    for key, src in images.items():
        prefix, content = src.split(",", 1)
        assert prefix == "data:image/png;base64"
        raw = base64.b64decode(content, validate=True)
        assert hashlib.sha256(raw).hexdigest() == key
        with Image.open(io.BytesIO(raw)) as im:
            assert im.format == "PNG"
            decoded[key] = (list(im.size), hashlib.sha256(im.convert("RGBA").tobytes()).hexdigest())
    used = set()
    for i, key, _, size, count, kind, expected in records():
        info = pairs[i][key]
        assert info["size"] == size and info["different_pixels"] == count
        for side, fingerprint in zip(("python", "rust"), expected, strict=True):
            raw = info[side]
            used.add(raw)
            dimensions, rgba = decoded[raw]
            assert dimensions == size and (rgba if kind == "rgba" else raw) == fingerprint
    assert used == set(images)
    print("Comparador verificado con 1.516 parejas y", len(images), "PNG únicos.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packages", action="store_true")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    prior.receipts(HERE, prior.lines((HERE / "SHA256SUMS").read_text(encoding="utf-8")))
    prior.receipts(ROOT, read(HERE / "sources.json"))
    prior.receipts(RUST / "plataformas", prior.lines((RUST / "plataformas/SHA256SUMS").read_text(encoding="utf-8")))
    artifacts = prior.lines((HERE / "paquetes.sha256").read_text(encoding="utf-8"))
    assert set(artifacts) == set(PACKAGES.values()) | {VIEWER}
    if args.packages:
        prior.receipts(RUST / "target", artifacts)
        gallery()
    files = {system: release(system, args.packages) for system in PACKAGES}
    full_windows(files["linux"])
    remaining = set(("macos", "linux", "windows")) - set(files)
    pending = read(HERE / "pendientes.json")
    assert sorted(remaining) == pending["missing"] and not pending["accepted"]
    print("Integridad verificada. Siguen abiertos", len(pending["issues"]), "grupos de pruebas y diferencias.")
    return int(args.strict and bool(remaining or pending["issues"]))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O")
    raise SystemExit(main())
