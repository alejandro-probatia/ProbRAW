"""Integridad de las entregas y verificación estricta de los resultados del editor."""
import argparse
import base64
import hashlib
import io
import json
from pathlib import Path
import sys

from comparador import LENGTHS, VIEWER, records, template

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
ROOT = RUST.parent
sys.path.insert(0, str(RUST / "mediciones"))
from mediciones.comprobar import measurements, prior, read

PACKAGES = {
    "windows": "probraw-0.4.4-rust-windows-x64-gi8gs8zf.zip",
    "linux": "probraw-0.4.4-rust-wsl2-linux-x64-j_5xcv4p.tar.gz",
}


def release(system, packages):
    folder = HERE / "results" / system
    report = read(folder / "release.json")
    files = report["files"]
    old = RUST / "mediciones" / "results" / system
    previous = read(old / "release.json")
    desktop = "probraw-desktop" + (".exe" if system == "windows" else "")
    assert set(files) == set(previous["files"])
    assert [key for key, value in files.items() if value != previous["files"][key]] == [desktop]
    if packages:
        prior.archive(RUST / "target" / PACKAGES[system], files)
    assert report["tests"] == previous["tests"]
    assert len(report["tests"]) == 18 and "40/40" in report["tests"][0]
    for key in ("desktop","nef","csv"):
        row = report["cargo"][key]
        earlier = previous["cargo"][key]
        assert row["passed"] == len(set(row["names"])) == earlier["passed"]
        assert row["ignored"] == earlier["ignored"]
        assert set(row["names"]) == set(earlier["names"])
    measurements(folder, report, "win32" if system == "windows" else "linux")
    for name in ("plots", "measures", "auto"):
        path = name + ".json"
        assert read(folder / path)["cases"] == read(old / path)["cases"]
    print(system, "40/40 consola, 32/32 archivos, 25/25 casos MTF, 244/244 candidatos y 736/736 gráficas.")
    return files[desktop]


def general(desktop):
    data = read(HERE / "results/linux/x11.json")
    earlier = read(RUST / "mediciones/results/linux/x11.json")
    assert data["desktop"] == desktop
    assert data["scale"] == 1 and data["dpi"] == 96
    assert data["profile"] == earlier["profile"]
    assert set(data["sizes"]) == set(earlier["sizes"])
    assert sum(map(len, data["sizes"].values())) == 43
    for size, views in data["sizes"].items():
        assert set(views) == set(earlier["sizes"][size])
        for pair in views.values():
            assert pair["pixels"] == 0 and not pair["bounds"] and pair["max_channel"] == 0
            assert not pair.get("image_pixels",0)
    print("Ventanas completas en X11 privado 43/43.")


def exercise(desktop):
    folder = HERE / "results/linux"
    early = read(folder / "inicial.json")
    assert early["desktop"] == read(RUST / "mediciones/results/linux/release.json")["files"]["probraw-desktop"]
    assert early["sizes"]["1440x900"]["medida"]["pixels"] == 28380
    middle = read(folder / "serie1.json")["desktop"]
    assert middle != desktop
    pending = 0
    for name in ("serie1", "serie2", "interaccion"):
        test = read(folder / (name + ".json"))
        assert test["desktop"] == (desktop if name == "interaccion" else middle)
        assert test["dpi"] == 96 and test["scale"] == 1
        views = test["sizes"]["1440x900"]
        assert len(views) == 18
        for item in views.values():
            assert item["image_pixels"] == item["panel_pixels"] == 0
            assert item["progress_pixels"] + item["status_pixels"] == item["pixels"]
        agree = sum(row["pixels"] == 0 for row in views.values())
        print(name, f"{agree}/18 ventanas completas, 18/18 imágenes y paneles. Con diferencias",
              {k:v["pixels"] for k,v in views.items() if v["pixels"]})
        data = test["measurements"]
        assert set(data) == {"primera","final"}
        for row in data.values():
            assert row["roi"] == row["display_roi"] == [[309,188,101,101]]*2
            assert len(row["summary"]) == 36 and len(row["curves"]) == 6
            assert [k for k, v in row["summary"].items() if v[0] != v[1]] == ["measured_at"]
            assert all(a == b for a,b in row["curves"].values())
            assert row["outputs"] == [[], []] and row["session"] == ["probraw_session"]*2
            assert row["source_mtime_ns"] == [1797336000000000000]*2
            assert row["files"][0] != row["files"][1] and row["sidecar"][0] != row["sidecar"][1]
            assert row["sidecar_fields"] == ["created_at","mtf_analysis.summary.measured_at","updated_at"]
            assert row["timestamp_diagnostic"] is True
        assert data["primera"]["mtf50"][0] < data["final"]["mtf50"][0]
        if name == "interaccion":
            pending = len(views)-agree + sum(r["sidecar"][0]!=r["sidecar"][1] for r in data.values())
    return pending


def gallery():
    from PIL import Image

    html = (RUST / "target" / VIEWER).read_text(encoding="utf-8")
    def extract(key):
        start = "const " + key + "="
        line = next(line for line in html.splitlines() if line.startswith(start))
        return json.loads(line[len(start):-1])

    images, pairs = extract("images"), extract("records")
    assert html == template().replace("__PAIRS__", json.dumps(pairs)).replace("__IMAGES__", json.dumps(images))
    assert list(map(len, pairs)) == LENGTHS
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
    print("Comparador verificado con 1.578 parejas y", len(images), "PNG únicos.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packages", action="store_true")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    for folder in (HERE, RUST / "mediciones", RUST / "plataformas"):
        prior.receipts(folder, prior.lines((folder / "SHA256SUMS").read_text(encoding="utf-8")))
    prior.receipts(ROOT, read(HERE / "sources.json"))
    artifacts = prior.lines((HERE / "paquetes.sha256").read_text(encoding="utf-8"))
    assert set(artifacts) == set(PACKAGES.values()) | {VIEWER}
    if args.packages:
        prior.receipts(RUST / "target", artifacts)
        gallery()
    targets = {system: release(system, args.packages) for system in PACKAGES}
    general(targets["linux"])
    pending = exercise(targets["linux"])
    missing = {"macos","linux","windows"} - set(targets)
    issues = read(RUST / "mediciones/pendientes.json")
    assert not issues["accepted"] and sorted(missing) == issues["missing"]
    print("Integridad verificada. La equivalencia estricta sigue abierta.")
    return int(args.strict and bool(missing or pending or issues["issues"]))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O")
    raise SystemExit(main())
