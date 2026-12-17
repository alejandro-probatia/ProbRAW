"""Verify the assembled distributions, independent tests and visual evidence."""

import argparse
import hashlib
import io
import sys
import tarfile
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
sys.path.insert(0, str(RUST))
from distribucion import comparador as viewer
from imagenes import comprobar as history
from revelado import credential_checks as keys

read = history.read
prior = history.prior
WIN = "ProbRAW-0.4.4-rust-windows-x64.zip"
SETUP = "ProbRAW-0.4.4-rust-windows-x64-Setup.exe"
LINUX = "ProbRAW-0.4.4-rust-ubuntu-22.04-amd64.tar.gz"
DEB = "probraw_0.4.4~rust1_amd64.deb"
PACKAGES = {"windows": {"zip": WIN}, "linux": {"tar.gz": LINUX, "deb": DEB}}


def manifest(path):
    return prior.lines(path.read_text(encoding="utf-8"))


def debian(path, expected, control):
    # Inspect the ar container directly, including on Windows.
    members = {}
    with path.open("rb") as stream:
        assert stream.read(8) == b"!<arch>\n"
        while header := stream.read(60):
            assert len(header) == 60 and header[58:] == b"\x60\n"
            name = header[:16].decode("ascii").strip().rstrip("/")
            size = int(header[48:58])
            assert name not in members and 0 <= size <= path.stat().st_size
            members[name] = stream.read(size)
            assert len(members[name]) == size
            if size % 2:
                assert stream.read(1) == b"\n"
    assert set(members) == {"debian-binary", "control.tar.xz", "data.tar.xz"}
    assert members["debian-binary"] == b"2.0\n"
    with tarfile.open(fileobj=io.BytesIO(members["control.tar.xz"]), mode="r:xz") as t:
        assert t.extractfile("./control").read() == control.read_bytes()
    payload = {}
    links = {}
    with tarfile.open(fileobj=io.BytesIO(members["data.tar.xz"]), mode="r|xz") as t:
        for f in t:
            assert not f.uid and not f.gid
            if f.issym():
                assert f.name not in links
                links[f.name] = f.linkname
            elif f.isfile():
                src = t.extractfile(f)
                if f.name.startswith("./opt/probraw/"):
                    name = f.name.removeprefix("./opt/probraw/")
                    if name in ("probraw", "probraw-ui"):
                        assert f.mode & 0o111
                    assert name not in payload
                    payload[name] = hashlib.file_digest(src, "sha256").hexdigest()
                elif f.name == "./usr/share/applications/probraw.desktop":
                    assert b"\nExec=probraw-ui\n" in src.read()
            else:
                assert f.isdir()
    assert payload == expected
    assert links == {
        "./usr/bin/" + n: "../../opt/probraw/" + n for n in ("probraw", "probraw-ui")
    }


def credentials(folder, run):
    pending = 0
    for file, signed in [("variants", True), ("proof", False)]:
        report = read(folder / (file + ".json"))
        assert (
            report["cli_sha256"] == run["cli"]
            and report["desktop_sha256"] == run["desktop"]
        )
        cases = report["tests"]
        good, errors = (
            (keys.C2PA_OK, keys.C2PA_ERRORS)
            if signed
            else (keys.PROOF_OK, keys.PROOF_ERRORS)
        )
        assert set(cases) == good | errors
        for name, row in cases.items():
            keys.check(name, row, signed)
        differences = sum(bool(row["differences"]) for row in cases.values())
        pending += differences
        print(
            "C2PA" if signed else "Proof",
            f"{len(cases)} pruebas, {len(errors)} rechazos coincidentes, {differences} firmas o documentos distintos.",
        )
    return pending


def diagnostics(folder, run):
    old = read(folder / "base.json")
    assert old["editor"]["code"] == 1 and old["present"]["python"]
    current = read(folder / "isolated.json")
    assert current["cli"] == run["cli"] and current["desktop"] == run["desktop"]
    assert current["editor"]["code"] == 0 and set(current["editor"]["files"]) == set(
        run["editor"]
    )
    sdk = current["present"]
    assert (
        sdk["available"]
        and sdk["local"]
        and not sdk["python"]
        and sdk["report"]
        and sdk["code"] == 0
        and sdk["libraries"] == 1
    )
    for name in ("missing", "damaged"):
        assert old[name]["available"] and old[name]["code"] == 0
        r = current[name]
        assert (
            r["code"] == 2
            and not r["available"]
            and r["report"]
            and r["status"] == "not_available"
        )
    comparison = read(folder / "diagnostics.json")
    assert comparison["cli"] == run["cli"]
    for name in ("amaze", "c2pa"):
        r = comparison["check-" + name]
        assert r["python"]["exit"] == r["rust"]["exit"] == run[name]["exit"]
        assert r["equal"]["stderr"]
        if name == "amaze":
            assert not r["different"] and all(r["equal"].values())
            assert (
                r["python"] == r["rust"] and r["rust"]["status"] == run[name]["status"]
            )
        else:
            assert r["python"]["module"] == "__init__.py"
            assert r["rust"]["libraries"] == [r["rust"]["module"]]
            assert r["different"] == ["module_path", "native_libraries"]
            assert not r["equal"]["file"] and not r["equal"]["stdout"]
    return int(not comparison["check-c2pa"]["equal"]["file"])


def windows_and_qt(folder):
    screens = read(folder / "visual.json")
    assert set(screens) == {"1800x1020", "1440x900", "1366x768"}
    for size, row in screens.items():
        assert row["requested"] == size and not row["differences"]
        assert len(row["python"]) == 25 and row["python"] == row["native"]
        for plane in ("screen", "srgb"):
            c = row["rgb"][plane]
            assert c["different"] == 0 and c["python_sha256"] == c["native_sha256"]
        lab = row["lab"]
        assert (
            lab["actions"]
            and lab["decode"]
            and lab["after_reference_refresh"]
            and not lab["differences"]
        )
        assert len(row["windows"]) == 12
        for window in row["windows"].values():
            assert window["pixels"] == window["size"][0] * window["size"][1]
            assert not window["different_pixels"]


def release(system, hashes, packages):
    folder = HERE / "results" / system
    ext = ".exe" if system == "windows" else ""
    expected = manifest(folder / "payload.sha256")
    assert not any(
        n.lower().endswith((".py", ".pyc", ".pyd", ".pem", ".key", ".nef"))
        for n in expected
    )
    assert all(
        "tools/argyll/bin/" + p + ext in expected
        for p in ("iccdump", "xicclu", "icclu", "cctiff", "colprof")
    )
    assert {
        "docs/MANUAL_USUARIO.es.md",
        "docs/LICENSE",
        "LEEME.md",
        "native/inventory.json",
    } <= expected.keys()
    results = read(folder / "packages.json")
    assert results.keys() == PACKAGES[system].keys()
    run = next(iter(results.values()))["run"]
    assert (
        run["manifest"]
        == hashlib.sha256((folder / "payload.sha256").read_bytes()).hexdigest()
    )
    assert len(expected) == run["files"] == (678 if ext else 208)
    for key, name in PACKAGES[system].items():
        assert results[key] == {"sha256": hashes[name], "run": run}
        if packages:
            if name == DEB:
                debian(
                    RUST / "target" / DEB,
                    {**expected, "SHA256SUMS": run["manifest"]},
                    folder / "control",
                )
            else:
                prior.archive(RUST / "target" / name, expected)
    assert (
        expected["probraw" + ext] == run["cli"]
        and expected["probraw-ui" + ext] == run["desktop"]
    )
    assert all(run[n]["exit"] == 0 for n in ("version", "help", "tools", "c2pa"))
    assert run["version"]["output"] == "probraw 0.4.4"
    for profile in ("srgb", "adobe_rgb", "prophoto_rgb"):
        value = run["tools"][profile]
        assert value["sha256"] == value["reference"]
        if value["location"] == "bundle":
            assert value["sha256"] == expected["tools/argyll/ref/" + value["file"]]
    if ext:
        assert "tools/exiftool/exiftool.exe" in expected
        assert run["fallback"]["adobe_rgb"] == "ClayRGB1998.icm"
        metadata = read(folder / "resources.json")
        assert {r["OriginalFilename"] for r in metadata} == {
            "probraw-ui.exe",
            "probraw.exe",
        }
        assert all(
            r["ProductName"] == "ProbRAW" and r["FileVersion"] == "0.4.4"
            for r in metadata
        )
        if packages:
            installer = (RUST / "target" / SETUP).read_bytes()
            assert (
                installer.startswith(b"MZ")
                and b"Inno Setup Setup Data (6.7.0)" in installer
            )
    else:
        assert "libimage-exiftool-perl" in (folder / "control").read_text()
    gamut = run["gamut"]
    assert (
        gamut["points"] == [602, 602]
        and gamut["faces"] == 600
        and gamut["counts"] == gamut["expected"] == [602, 2]
    )
    for label in ("quads", "wire", "solid", "inside", "extreme"):
        value = gamut[label]
        assert value["equal"] and value["python"] == value["rust"]
    result = read(folder / "regression.json")
    assert all(result[k] == run[k] for k in ("cli", "desktop"))
    tests = result["tests"]
    assert len(tests) == 4 and all(r["exit"] == 0 for r in tests.values())
    assert (
        sum(
            "all 4 files matched byte for byte" in l
            for l in tests["rust/desktop/tests/verify.py"]["stdout"]
        )
        == 10
    )
    assert len(tests["rust/desktop/tests/sessions.py"]["stdout"]) == 6
    assembly = read(folder / "assembly.json")
    assert len(set(assembly["tests"])) == 9 and assembly["status"] == "ok"
    checks = read(folder / "checks.json")
    for key in ("apptest", "uitest"):
        assert len(set(checks["cargo"][key])) == 43
    assert (
        "Native matches: 40/40 (20 successful, 20 expected errors)" in checks["build"]
    )
    obligations = checks["obligations"]
    assert obligations["attested"] == obligations["waived"] == 0
    pending = sum(obligations["uncovered"].values())
    print(
        system,
        f"{len(expected)} archivos, 86 pruebas de Rust, 36 ventanas Qt. Rust Anything mantiene {pending} entradas pendientes.",
    )
    windows_and_qt(folder)
    pending += diagnostics(folder, run)
    pending += credentials(folder, run)
    assert (folder / "before.json").read_bytes() == (
        RUST / "imagenes/results" / system / "before.json"
    ).read_bytes()
    pending += history.execution(folder, system, run["cli"], run["desktop"])
    return run["desktop"], pending


def visual(gui, packages):
    checks = read(HERE / "results/visor.json")
    assert checks["images"] == 2 * sum(viewer.COUNTS)
    counts = [[0, 0] for _ in viewer.COUNTS]
    for index, _, _, row in viewer.records():
        counts[index][0] += 1
        counts[index][1] += int(row["different_pixels"] > 0)
    assert counts == checks["totals"]
    assert [n for n, _ in counts] == viewer.COUNTS
    with patch.object(history, "HERE", HERE):
        pending = sum(history.trial(n, gui) for n in history.viewer.FOLDERS[2:])
        for name in ("nitidez", "mtf_control"):
            # Reuse the same checks for the second capture of each sequence.
            with patch.object(
                history, "read", lambda path: read(path.with_name(path.stem + "2.json"))
            ):
                pending += history.trial(name, gui)
    if packages:
        import base64
        import json

        from PIL import Image, ImageChops

        html = (RUST / "target" / viewer.VIEWER).read_text(encoding="utf-8")

        def parse(key):
            start = "const " + key + "="
            return json.loads(
                next(
                    l[len(start) : -1] for l in html.splitlines() if l.startswith(start)
                )
            )

        pairs, images = parse("records"), parse("images")
        assert html == viewer.template().replace(
            "__PAIRS__", json.dumps(pairs)
        ).replace("__IMAGES__", json.dumps(images))
        assert list(map(len, pairs)) == viewer.COUNTS
        used = set()
        for i, key, _, row in viewer.records():
            assert row == pairs[i][key]
            sides = []
            for side in ("python", "rust"):
                digest = row[side]
                used.add(digest)
                prefix, data = images[digest].split(",", 1)
                raw = base64.b64decode(data, validate=True)
                assert (
                    prefix == "data:image/png;base64"
                    and hashlib.sha256(raw).hexdigest() == digest
                )
                with Image.open(io.BytesIO(raw)) as img:
                    assert img.format == "PNG" and list(img.size) == row["size"]
                    sides.append(img.convert("RGB"))
            r, g, b = ImageChops.difference(*sides).split()
            delta = ImageChops.lighter(r, ImageChops.lighter(g, b))
            assert sum(delta.histogram()[1:]) == row["different_pixels"]
        assert used == set(images)
    print(
        sum(viewer.COUNTS),
        "pares de ventanas,",
        sum(n for _, n in counts),
        "con diferencias.",
    )
    return pending


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packages", action="store_true")
    parser.add_argument("--strict", action="store_true")
    opts = parser.parse_args()
    for folder in (
        HERE,
        *(
            RUST / name
            for name in (
                "imagenes",
                "muestras",
                "opciones",
                "perfiles",
                "interaccion",
                "mediciones",
                "plataformas",
            )
        ),
    ):
        prior.receipts(folder, manifest(folder / "SHA256SUMS"))
    prior.receipts(RUST.parent, read(HERE / "sources.json"))
    hashes = manifest(HERE / "paquetes.sha256")
    assert set(hashes) == {WIN, LINUX, SETUP, DEB, viewer.VIEWER}
    if opts.packages:
        prior.receipts(RUST / "target", hashes)
    _, pending = release("windows", hashes, opts.packages)
    gui, open_linux = release("linux", hashes, opts.packages)
    pending += open_linux + visual(gui, opts.packages)
    mac = read(HERE / "results/macos/inspection.json")
    assert mac["arm64"]["raw"] == "inspected" and mac["x86_64"]["raw"] == "source_only"
    assert len(mac["arm64"]["libraries"]) == 9 and len(mac["x86_64"]["libraries"]) == 5
    print(
        "Integridad verificada. Siguen abiertas la equivalencia estricta y las pruebas en macOS."
    )
    return int(opts.strict and bool(pending or "macos" not in PACKAGES))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O")
    sys.exit(main())
