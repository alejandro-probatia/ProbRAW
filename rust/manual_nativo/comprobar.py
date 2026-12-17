"""Verify the user guides, installed permissions and unchanged native build."""

import argparse
import io
import sys
import tarfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
sys.path[:0] = [str(RUST), str(RUST.parent)]
from distribucion import comprobar as pkg
from instalacion.comprobar import payload as installed_files
from lecturas_lab import comprobar as lab
from manual_nativo.documentos import CAPTURES, GENERAL, MANUALS, check
from panel_icc.comprobar import keyboard

RELEASE = RUST / "target/manual-99iobxqb"
OLD = RUST / "lecturas_lab"
read = lab.read
digest = lab.digest
manifest = pkg.manifest


def sources():
    for directory in (HERE, OLD):
        pkg.prior.receipts(directory, manifest(directory / "SHA256SUMS"))
    assert (
        digest(OLD / "sources.json")
        == "2914763015e5df0d45f125741f09887216c1a55afb7fb3bccf36fa40e6efd555"
    )
    before, after = read(OLD / "sources.json"), read(HERE / "sources.json")
    assert set(after) == set(before) | set(CAPTURES) | {"rust/lecturas_lab/SHA256SUMS"}
    assert {k for k in before if before[k] != after[k]} == {
        "rust/README.md",
        "rust/HANDOFF.md",
    }
    pkg.prior.receipts(RUST.parent, after)
    assert len(CAPTURES) == 12 and all(after[k] == v for k, v in CAPTURES.items())


def modes(archive, expected):
    with archive.open("rb") as stream:
        assert stream.read(8) == b"!<arch>\n"
        while header := stream.read(60):
            size = int(header[48:58])
            if header[:16].strip().rstrip(b"/") == b"data.tar.xz":
                data = stream.read(size)
                break
            stream.seek(size + size % 2, 1)
        else:
            raise ValueError("Faltan los datos del DEB")
    executables = {
        "probraw",
        "probraw-ui",
        *(
            "tools/argyll/bin/" + n
            for n in ("cctiff", "colprof", "xicclu", "icclu", "iccdump")
        ),
    }
    found = set()
    with tarfile.open(fileobj=io.BytesIO(data), mode="r|xz") as tar:
        for item in tar:
            key = item.name.removeprefix("./")
            if item.isdir():
                assert item.mode == 0o755, (key, oct(item.mode))
            elif item.isfile() and key.startswith("opt/probraw/"):
                name = key.removeprefix("opt/probraw/")
                assert item.mode == (0o755 if name in executables else 0o644), (
                    name,
                    oct(item.mode),
                )
                found.add(name)
    assert found == set(expected) and executables <= found


def account(root):
    result = read(root / "usuario.json")
    assert result["uid"] != result["owner"] and result["uid"] != 0
    for label, folder in (("previous", OLD / "results/linux"), ("current", root)):
        record = result["packages"][label]
        package = read(folder / "packages.json")["deb"]
        assert record["sha256"] == package["sha256"]
        assert record["source"] == digest(
            RUST.parent / "testdata/charts/synthetic_colorchecker.tiff"
        )
        assert record["manifest"] == digest(folder / "payload.sha256")
        assert record["uid"] > 0 and record["owner"] != record["uid"]
        for op in ("version", "tools", "desktop"):
            test = record[op]
            if label == "previous":
                assert test == {"execute": False, "errno": 13, "mode": "0o700"}
            else:
                assert test["execute"] and test["exit"] == 0 and test["mode"] == "0o755"
        if label == "current":
            assert record["version"]["value"] == package["run"]["version"]["output"]
            assert record["tools"]["status"] == "ok"
            assert (
                record["editor"] == package["run"]["editor"]
                and len(record["editor"]) == 4
            )
        else:
            assert not record["editor"]
    print(
        "Ubuntu · Segundo usuario sin privilegios. La consola y el escritorio pasan de acceso denegado a salida 0. Coinciden los cuatro archivos del editor."
    )


def install(root, package, archive, files):
    reports = []
    for name in ("deb1", "deb2"):
        folder = root / name
        data = read(folder / "result.json")
        assert (
            data["package"] == package["sha256"] and data["exercise"] == package["run"]
        )
        assert data["installed"]["query"] == "install ok installed 0.4.4~rust1 amd64"
        tree = data["installed"]["files"]
        assert len(tree) == 236 and len(data["installed"]["icons"]) == 8
        assert {
            k.removeprefix("/opt/probraw/"): v
            for k, v in tree.items()
            if k.startswith("/opt/probraw/")
        } == files
        for exe in ("probraw", "probraw-ui"):
            assert tree["/usr/bin/" + exe] == files[exe]
        assert (
            data["user_before"]
            == read(OLD / "results/linux/deb1/result.json")["user_before"]
        )
        assert data["user_after"] == {
            **data["user_before"],
            "resultado.tiff": package["run"]["editor"]["resultado.tiff"],
        }
        phases = ["--install", "--install", "--remove", "--install", "--purge"]
        for i, (kind, row) in enumerate(zip(phases, data["actions"], strict=True)):
            assert row["operation"] == kind and row["exit"] == 0 and not row["stderr"]
            assert row["user"] == data["user_after" if i else "user_before"]
        assert data["absent_after_purge"]
        assert data["keyboard"]["desktop"] == package["run"]["desktop"]
        keyboard(folder, data["keyboard"])
        reports.append(data)
    assert reports[0]["installed"] == reports[1]["installed"]
    if archive:
        assert installed_files(archive) == tree
        modes(archive, files)
    print(
        "Ubuntu · Dos ciclos completos de dpkg con 236 archivos y enlaces en cada instalación. Se conserva la discrepancia de Ctrl+R."
    )


def preferences(folder, run):
    data = read(folder / "report.json")
    assert data["cli"] == run["cli"] and data["probe"] != run["desktop"]
    assert (
        not data["differences"] and data["checks"]["python"] == data["checks"]["rust"]
    )
    state = data["checks"]["rust"]
    assert state["language"] == state["reopen"]["language"] == [1, False, "es"]
    assert (
        state["pages"]
        == state["reopen"]["pages"]
        == ["General", "Firma / C2PA", "Vista previa / monitor"]
    )
    assert (
        state["reopen"]["restored"] == [False, True]
        and state["reopen"]["restored_path"] == "Perfil de prueba.icc"
    )
    assert (
        state["initial_algorithm"] == "ps384"
        and state["reopen"]["initial_algorithm"] == "es384"
    )
    assert (
        state["stable_pair"]
        and state["fingerprint_match"]
        and all(state["identity"].values())
    )
    assert not state["initial_password"] and not state["reopen"]["initial_password"]
    assert state["cancel_cache"] and state["reopened"]
    assert data["screens"].keys() == {
        "general",
        "signature",
        "monitor",
        "manual",
        "system",
    }
    for screen in data["screens"].values():
        assert screen["size"] == [[760, 620]] * 2 and screen["pixels"] == 0
    assert data["screens"]["general"]["rust"] == digest(folder / "rust-general.png")


def validate(system, hashes, packages):
    folder = HERE / "results" / system
    old = OLD / "results" / system
    win = system == "windows"
    payload, base = [manifest(d / "payload.sha256") for d in (folder, old)]
    assert set(payload) - set(base) == set(CAPTURES) | {GENERAL} and set(base) <= set(
        payload
    )
    assert {key for key in base if base[key] != payload[key]} == set(MANUALS) | {
        "LEEME.md"
    }
    assert check(system, payload) == {
        **{k: [21, 13] for k in MANUALS},
        "LEEME.md": [2, 0],
    }
    records = read(folder / "packages.json")
    assert records.keys() == pkg.PACKAGES[system].keys()
    previous = lab.distribution(old, manifest(OLD / "paquetes.sha256"), False, win)
    run = {
        **previous,
        "manifest": digest(folder / "payload.sha256"),
        "files": len(payload),
    }
    assert len(payload) == (695 if win else 221)
    for kind, name in pkg.PACKAGES[system].items():
        assert records[kind] == {"sha256": hashes[name], "run": run}
        if packages and kind != "deb":
            pkg.prior.archive(RELEASE / name, payload)
    preferences(folder, run)
    if win and packages:
        setup = (RELEASE / pkg.SETUP).read_bytes()
        assert setup[:2] == b"MZ" and b"Inno Setup Setup Data (6.7.0)" in setup
    if not win:
        files = {**payload, "SHA256SUMS": run["manifest"]}
        if packages:
            pkg.debian(RELEASE / pkg.DEB, files, folder / "control")
        install(folder, records["deb"], RELEASE / pkg.DEB if packages else None, files)
        account(folder)
    print(
        system,
        "· 44 enlaces verificados. Cinco capturas de Configuración idénticas. Consola y escritorio sin cambios de contenido.",
    )
    # The same exact application binaries and native libraries were measured.
    lab.geometry(old, win, previous)
    lab.exports(old, previous)
    lab.performance_checks(old, previous)
    lab.navigation(old, previous)
    lab.verify(old, previous, win)
    lab.verify_zoom(old)
    return lab.inspect_direct(old, win, previous)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packages", action="store_true")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    sources()
    hashes = manifest(HERE / "paquetes.sha256")
    previous = manifest(OLD / "paquetes.sha256")
    assert hashes.keys() == previous.keys()
    assert {k for k in hashes if previous[k] != hashes[k]} == {
        pkg.WIN,
        pkg.LINUX,
        pkg.DEB,
        pkg.SETUP,
    }
    if args.packages:
        pkg.prior.receipts(RELEASE, hashes)
    differences = [validate(s, hashes, args.packages) for s in ("windows", "linux")]
    assert differences == [5, 4]
    rows = list(lab.records())
    assert len(rows) == 362 and sum(not r[-1] for r in rows) == 160
    if args.packages:
        lab.galeria.render(RELEASE / lab.galeria.GALLERY)
        lab.viewer.check(RELEASE / lab.HTML, rows)
        lab.check_gallery(RELEASE / lab.HTML, OLD / "results")
        lab.pantallas.HERE = OLD
        lab.pantallas.render(RELEASE / lab.pantallas.HTML)
    print(
        "Las guías y la distribución pasan los controles. Coinciden 16 de 96 ventanas completas a igual escala."
    )
    if args.strict and (any(differences) or any(row[-1] for row in rows)):
        print(
            "Pendientes la equivalencia visual y funcional y la revisión de las diferencias en Windows y Ubuntu."
        )
        return 1
    return 0


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O.")
    raise SystemExit(main())
