"""Verifica las evidencias del escritorio, los paquetes y el estado de equivalencia."""

import argparse
import base64
import hashlib
import io
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
sys.path.insert(0, str(RUST))
from imagenes import comparador as viewer
from opciones import comprobar as history

read = history.read
prior = history.prior
PACKAGES = {
    "windows": "probraw-0.4.4-rust-windows-x64-1zazape9.zip",
    "linux": "probraw-0.4.4-rust-wsl2-linux-x64-_om9ihr1.tar.gz",
}
FIXED = "8dd8d5be9678516a8260d2778b8513b10629cfa173486b3e647b42774c0a6c27"


def execution(folder, system, cli, gui):
    for name, total in (("arguments", 1492), ("processes", 32)):
        data = read(folder / (name + ".json"))
        assert data["cli_sha256"] == cli
        rows = data["tests"]
        assert len(rows) == total
        for row in rows if isinstance(rows, list) else rows.values():
            assert row["python"] == row["rust"] and row["rust"]["exit"] != 125
    battery = read(folder / "battery.json")
    assert battery["cli_sha256"] == cli and battery["desktop_sha256"] == gui
    assert set(battery["tests"]) == {"proof", "builder", "icc", "batch", "args"}
    assert all(row["exit"] == 0 for row in battery["tests"].values())
    old = read(folder / "before.json")
    for label in ("individual", "invalido", "lote", "carta"):
        assert old["rust"][label][0] == 125
        assert old["python"][label][0] == (2 if label == "invalido" else 0)
    assert old["rust"]["desktop"] == [1]
    raw = read(folder / "nef.json")
    assert raw["cli"] == cli and set(raw["tests"]) == {
        "sensor",
        "lineal",
        "correccion",
        "srgb",
        "gamma",
    }
    assert len({v["rust"]["npz"] for v in raw["tests"].values()}) == 5
    for v in raw["tests"].values():
        assert v["python"] == v["rust"] and v["rust"]["code"] == 0 and v["rust"]["npz"]
        assert v["comparison"] == {
            "shape": [230, 308, 3],
            "meta": True,
            "different": 0,
            "max": 0,
        }
    data = read(folder / "images.json")
    assert data["desktop"] == gui and data["cli"] == cli
    assert len(data["editor"]) == 12
    for name, row in data["editor"].items():
        assert row["errors"] == 0
        assert set(row["files"]) == {
            "original.rgb",
            "ajustada.rgb",
            "ajustes.json",
            "resultado.tiff",
        }
    commands = data["commands"]
    assert len(commands) == 39
    assert sum(c["python"]["code"] == 2 for c in commands.values()) == 13
    mismatch = set()
    files = tiffs = 0
    controls = data["control"]
    assert set(controls) == {"error-lote-mixto", "lote", "lote-sin-exiftool"}
    for label, pair in commands.items():
        a, b = pair["python"], pair["rust"]
        assert a["code"] == b["code"] == (2 if label.startswith("error-") else 0)
        assert a["stderr"] == b["stderr"] and a["files"].keys() == b["files"].keys()
        assert a.get("directories") == b.get("directories")
        changed = sorted(k for k in a["files"] if a["files"][k] != b["files"][k])
        files += len(b["files"])
        for name, value in b["files"].items():
            if name.endswith((".tif", ".tiff")):
                assert a["files"][name] == value and len(value) == 64
                tiffs += 1
        if a["stdout"] != b["stdout"]:
            changed.insert(0, "stdout")
        assert pair["differences"] == changed
        if changed:
            mismatch.add(label)
            assert label in controls
            assert all(
                k == "stdout"
                or k.endswith((".probraw.proof.json", "batch_manifest.json"))
                for k in changed
            )
        if label in controls:
            check = controls[label]
            assert not check["differences"]
            for field in ("code", "stderr", "stdout", "files"):
                assert check["python"][field] == check["rust"][field] == b[field]
    assert (files, tiffs) == (75, 38)
    assert commands["error-lote-malo"]["rust"]["directories"] == ["_linear_audit"]
    assert not commands["error-lote-malo"]["rust"]["files"]
    mixed = commands["error-lote-mixto"]["rust"]["files"]
    assert len(mixed) == 4 and "error-lote-mixto/01.tiff" in mixed
    assert all("03." not in name and "batch_manifest" not in name for name in mixed)
    print(
        system,
        f"{39 - len(mismatch)}/39 comparaciones directas, 38 TIFF, 5 regiones NEF, 48 archivos de escritorio, 3/3 lotes con hora documental común.",
    )
    return len(mismatch)


def release(system, packages):
    folder = HERE / "results" / system
    record = read(folder / "release.json")
    old = read(RUST / "muestras/results" / system / "release.json")
    files = record["files"]
    gui = "probraw-desktop" + (".exe" if system == "windows" else "")
    cli = "probraw-local" + (".exe" if system == "windows" else "")
    assert files.keys() == old["files"].keys()
    assert {k for k in files if files[k] != old["files"][k]} == {gui, cli}
    assert record["tests"] == old["tests"] and len(record["tests"]) == 18
    assert (
        len(record["cli"]) == 43
        and len(record["codec"]) == 2
        and len(record["chart"]) == 4
    )
    pending = execution(folder, system, files[cli], files[gui])
    cargo = record["cargo"]
    assert cargo["passed"] == len(set(cargo["names"])) == 43 and not cargo["ignored"]
    assert any("sample_profiles_are_portable" in s for s in cargo["names"])
    assert any("saved_raw_settings" in s for s in cargo["names"])
    extraction = read(folder / "extracted.json")
    assert (
        extraction["archive_sha256"]
        == prior.lines((HERE / "paquetes.sha256").read_text(encoding="utf-8"))[
            PACKAGES[system]
        ]
    )
    checks = extraction["checks"]
    assert sum(line.startswith("0 rust/") for line in checks) == 4
    assert sum("all 4 files matched byte for byte" in line for line in checks) == 10
    assert any(line.startswith("nef-wb (5520, 8288, 3)") for line in checks)
    if packages:
        prior.archive(RUST / "target" / PACKAGES[system], files)
    final = read(folder / "visual.json")
    first = read(folder / "first.json") if system == "windows" else final
    assert first.keys() == final.keys() == {"1800x1020", "1440x900", "1366x768"}
    count = 0
    for size, report in final.items():
        assert report["python"] == report["native"] and len(report["python"]) == 25
        assert report["requested"] == size and not report["differences"]
        for plane in ("screen", "srgb"):
            data = report["rgb"][plane]
            assert (
                data["samples"] == 1036800
                and data["different"] == 0
                and data["python_sha256"] == data["native_sha256"]
            )
        lab = report["lab"]
        assert (
            lab["actions"]
            and lab["decode"]
            and lab["after_reference_refresh"]
            and not lab["differences"]
        )
        for key in ["picker_status", "load_progress"]:
            assert lab[key]["python"] == lab[key]["native"]
        assert len(lab["measurements"]["five"]["table"]) == 5
        assert lab["measurements"]["edited"]["table"][1][2:4] == [
            "Esquina",
            "Texto áé ñ",
        ]
        assert set(lab["visual"]) == {"ab", "curve", "empty", "table", "cards"}
        assert {
            k for k, r in first[size]["windows"].items() if r["different_pixels"]
        } == ({"empty"} if system == "windows" and size == "1800x1020" else set())
        assert len(report["windows"]) == 12
        for row in report["windows"].values():
            assert (
                row["different_pixels"] == 0
                and row["pixels"] == row["size"][0] * row["size"][1]
            )
            count += 1
    obligations = record["obligations"]
    assert not obligations["attested"] and not obligations["waived"]
    missing = sum(obligations["uncovered"].values())
    print(
        system,
        f"{count}/36 vistas de Qt, 92 pruebas de Rust. Rust Anything mantiene {missing} entradas sin acreditar.",
    )
    return files[gui], missing + pending


def trial(name, desktop):
    data = read(HERE / "results/linux" / (name + ".json"))
    assert data["desktop"] == desktop and data["scale"] == 1 and data["dpi"] == 96
    assert data.get("clock", "system") == (
        FIXED if name in ("control", "mtf_control") else "system"
    )
    n = viewer.FOLDERS.index(name)
    views = [row for rects in data["sizes"].values() for row in rects.values()]
    assert len(views) == viewer.COUNTS[n]
    failed = sum(bool(r["pixels"]) for r in views)
    for row in views:
        if row["pixels"]:
            assert row["bounds"] and row["max_channel"] > 0
            assert row["pixels"] == row["progress_pixels"] + row["status_pixels"]
        else:
            assert row["bounds"] is None and not row["max_channel"]
    if name in ("general", "jpeg", "png"):
        if name != "general":
            assert data["format"] == ("JPG" if name == "jpeg" else "png")
        assert (
            set(data["sizes"]) == {"1366x858", "1440x900", "1800x1020"} and not failed
        )
        print(f"X11 {name}, 43/43 vistas.")
        return 0
    fixed = data.get("clock", "system") == FIXED
    state = data["measurements"]
    if name in ("real", "control"):
        assert not failed and len(state) == 13
        assert set(data["sizes"]["1440x900"]) == set(viewer.previous.SAMPLES)
        assert state["tercera"]["matrices"] == ["5x5", "5x5", "17x17"]
        assert state["individual"]["matrices"] == ["1x1"]
        assert state["vacio"]["count"] == state["limpiar"]["count"] == 0
        for a, b in (
            ("tercera", "deshacer"),
            ("eliminar", "rehacer"),
            ("limpiar", "vacio"),
        ):
            assert state[a]["samples_sha256"] == state[b]["samples_sha256"]
        for item in state.values():
            assert (
                item["samples_equal"]
                and item["samples_sha256"][0] == item["samples_sha256"][1]
            )
            assert item["diagnostic_same_utc"]
            assert item["fields"] == ([] if fixed else ["created_at", "updated_at"])
            assert (
                (item["file_sha256"][0] == item["file_sha256"][1])
                == item["file_equal"]
                == fixed
            )
        files = sum(not r["file_equal"] for r in state.values())
    else:
        assert set(state) == {"primera", "final"}
        for row in state.values():
            assert row["roi"] == row["display_roi"] == [[309, 188, 101, 101]] * 2
            assert (
                row["mtf50"][0] == row["mtf50"][1]
                and row["mtf50p"][0] == row["mtf50p"][1]
            )
            assert len(row["summary"]) == 36 and len(row["curves"]) == 6
            assert [k for k, v in row["summary"].items() if v[0] != v[1]] == (
                [] if fixed else ["measured_at"]
            )
            assert all(a == b for a, b in row["curves"].values())
            assert (
                row["timestamp_diagnostic"]
                and (row["files"][0] == row["files"][1]) == fixed
            )
            assert (row["sidecar"][0] == row["sidecar"][1]) == fixed
            assert row["sidecar_fields"] == (
                []
                if fixed
                else ["created_at", "mtf_analysis.summary.measured_at", "updated_at"]
            )
        assert state["primera"]["mtf50"][0] < state["final"]["mtf50"][0]
        files = sum(r["sidecar"][0] != r["sidecar"][1] for r in state.values())
    print(
        name,
        f"{len(views) - failed}/{len(views)} ventanas y {len(state) - files}/{len(state)} archivos auxiliares idénticos.",
    )
    return failed + files


def gallery():
    from PIL import Image, ImageChops

    html = (RUST / "target" / viewer.VIEWER).read_text(encoding="utf-8")

    def extract(key):
        start = "const " + key + "="
        line = next(line for line in html.splitlines() if line.startswith(start))
        return json.loads(line[len(start) : -1])

    images, pairs = extract("images"), extract("records")
    assert html == viewer.template().replace("__PAIRS__", json.dumps(pairs)).replace(
        "__IMAGES__", json.dumps(images)
    )
    assert list(map(len, pairs)) == viewer.COUNTS
    pngs = {}
    for key, src in images.items():
        prefix, payload = src.split(",", 1)
        raw = base64.b64decode(payload, validate=True)
        assert (
            prefix == "data:image/png;base64" and hashlib.sha256(raw).hexdigest() == key
        )
        pngs[key] = raw
    used = set()
    for i, key, _, row in viewer.records():
        assert row == pairs[i][key]
        sides = []
        for kind in ("python", "rust"):
            used.add(row[kind])
            with Image.open(io.BytesIO(pngs[row[kind]])) as image:
                assert image.format == "PNG" and list(image.size) == row["size"]
                sides.append(image.convert("RGB"))
        diff = ImageChops.difference(*sides).split()
        peak = ImageChops.lighter(diff[0], ImageChops.lighter(diff[1], diff[2]))
        assert sum(peak.histogram()[1:]) == row["different_pixels"]
    assert used == set(images)
    print("307 parejas verificadas a partir de los píxeles de los PNG integrados.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packages", action="store_true")
    parser.add_argument("--strict", action="store_true")
    opts = parser.parse_args()
    for folder in (
        HERE,
        RUST / "muestras",
        RUST / "opciones",
        RUST / "perfiles",
        RUST / "interaccion",
        RUST / "mediciones",
        RUST / "plataformas",
    ):
        prior.receipts(
            folder, prior.lines((folder / "SHA256SUMS").read_text(encoding="utf8"))
        )
    prior.receipts(RUST.parent, read(HERE / "sources.json"))
    hashes = prior.lines((HERE / "paquetes.sha256").read_text(encoding="utf8"))
    assert set(hashes) == set(PACKAGES.values()) | {viewer.VIEWER}
    if opts.packages:
        prior.receipts(RUST / "target", hashes)
    order = read(HERE / "results/test-order.json")
    path = RUST.parent / order["source"]
    assert hashlib.sha256(path.read_bytes()).hexdigest() == order["final"]
    # Recover the exact source at compilation before the test-only move.
    source = path.read_text(encoding="utf-8")
    a = source.index("pub(super) fn automatic(")
    b = source.index("#[cfg(test)]\nmod tests", a)
    original = source[:a] + source[b:].rstrip() + "\n\n" + source[a:b].rstrip() + "\n"
    assert hashlib.sha256(original.encode()).hexdigest() == order["build"]
    pending = 0
    for system in PACKAGES:
        gui, uncovered = release(system, opts.packages)
        pending += uncovered
        if system == "linux":
            pending += sum(trial(name, gui) for name in viewer.FOLDERS[2:])
    browser = read(HERE / "results/visor.json")
    assert browser["images"] == 2 * sum(viewer.COUNTS)
    assert browser["totals"] == [
        [36, 0],
        [36, 0],
        [43, 0],
        [35, 0],
        [35, 0],
        [18, 5],
        [18, 5],
        [43, 0],
        [43, 0],
    ]
    if opts.packages:
        gallery()
    missing = {"macos", "windows", "linux"} - set(PACKAGES)
    print(
        "Evidencia íntegra. La equivalencia estricta y la validación en macOS siguen pendientes."
    )
    return int(opts.strict and bool(pending or missing))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O")
    sys.exit(main())
