"""Verify release integrity and observations. A failed comparison remains open."""

import argparse
import base64
import hashlib
from pathlib import Path
import sys
import json

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
ROOT = RUST.parent
sys.path.insert(0,str(RUST))
from consola.comprobar import batches, diagnostic, visuals, read, prior

PACKAGES = {
    "windows": "probraw-0.4.4-rust-windows-x64-aphm8609.zip",
    "linux": "probraw-0.4.4-rust-wsl2-linux-x64-ctqzypkc.tar.gz",
}
VIEWER = "probraw-comparacion-aphm8609.html"



def picture(group,key,record):
    if group is None:
        return
    row=group[key]
    assert all(row[field]==value for field,value in record.items())
    for name in ("python","rust"):
        prefix,data=row[name].split(",",1)
        assert prefix=="data:image/png;base64"
        raw=base64.b64decode(data,validate=True)
        assert hashlib.sha256(raw).hexdigest()==row[name+"_sha256"]
        assert [int.from_bytes(raw[i:i+4],"big") for i in [16,20]]==row["size"]


def extra_views(x11,early):
    linux=HERE/"results/linux"
    record=read(linux/"x11.json")
    assert record["desktop"]==read(linux/"exercise.json")["desktop_sha256"]
    assert record["dpi"]==96 and record["scale"]==1
    assert set(record["sizes"])=={"1440x900","1366x858","1800x1020"}
    core=set("sesion ajustar cola carta menu-archivo menu-editar menu-configuracion menu-icc menu-imagen menu-vista menu-ayuda".split())
    edited=set("comparar resultado color nitidez giro historial eliminar deshacer rehacer contextual".split())
    for size,views in record["sizes"].items():
        assert set(views)==(core|edited if size=="1440x900" else core)
        w,h=map(int,size.split("x"))
        for key,row in views.items():
            assert row["pixels"]==row["max_channel"]==0 and not row["bounds"]
            assert row.get("image_pixels",0)==0
            picture(x11,size+"-"+key,dict(python_sha256=row["python"],rust_sha256=row["rust"],
                size=[w,h],pixels=w*h,different_pixels=0))
    changes={s+"-"+k:r for s,record in read(HERE/"results/windows/visual1.json").items()
        for k,r in record["windows"].items() if r["different_pixels"]}
    assert set(changes)=={"1800x1020-"+k for k in ("empty","table","cards")}
    for key,row in changes.items():
        assert row["different_pixels"]==13180
        picture(early,key,row)
    if x11 is not None:
        assert len(x11)==43 and len(early)==3
    print("X11 privado 43/43. Primera prueba Windows 33/36. Tres diferencias conservadas.")
    return len(changes)


def mac_inputs():
    from mac_deps import PINS
    data=read(HERE/"results/inspection.json")
    assert set(data)=={"arm64","x86_64"}
    for arch,report in data.items():
        arm=arch=="arm64"
        assert report["raw"]==("inspected" if arm else "source_only")
        assert len(report["libraries"])==(9 if arm else 5)
        assert report["files"] == PINS[arch]
        symbols={r["kind"]:len(set(r["symbols"])) for r in report["libraries"].values()
                if r.get("symbols")}
        assert symbols==({"raw":17,"blas":7,"c2pa":18} if arm else {"blas":7,"c2pa":18})
    print("macOS. Entradas inspeccionadas. Sin ejecución de ProbRAW en Mac.")


def platform(name, images, packages):
    folder = HERE / "results" / name
    data = read(folder / "exercise.json")
    cli, desktop = data["cli_sha256"], data["desktop_sha256"]
    ext = ".exe" if name == "windows" else ""
    assert (
        data["files"]["probraw-local" + ext] == cli
        and data["files"]["probraw-desktop" + ext] == desktop
    )
    assert not any(
        Path(f).name.lower().startswith(("python", "libpython"))
        or f.endswith((".py", ".pyd", ".pyc"))
        for f in data["files"]
    )
    if packages:
        prior.archive(RUST / "target" / PACKAGES[name], data["files"])
    diagnostic(folder, cli)
    visuals(folder, images)
    pending = batches(folder, cli, desktop)
    runs = data["tests"]
    assert {k: len(v["messages"]) for k, v in runs.items() if not v["code"]} == dict(
        cli=2, editor=8, sessions=6, inspection=1, standalone=1
    )
    assert "40/40" in runs["cli"]["messages"][0]
    assert all(
        "all 4 files matched byte for byte" in m for m in runs["editor"]["messages"]
    )
    assert "5 reports matched" in runs["inspection"]["messages"][0]
    assert all("exact saved session" in m for m in runs["sessions"]["messages"])
    assert "23 command switches" in runs["standalone"]["messages"][0]
    cam = read(folder / "camera.json")
    assert cam["binary"] == cli and len(cam["cases"]) == 19
    for k, item in cam["cases"].items():
        assert not item["changed"] and item["rust"] == item["python"]
        assert item["rust"]["code"] == (2 if k == "invalid_method" else 0)
        assert ("result.tiff" in item["rust"]) == (k != "invalid_method")
    batch = read(folder / "batch.json")
    assert set(batch["cases"]) == {"on", "off"}
    for mode, c in batch["cases"].items():
        enabled = mode == "on"
        assert not c["delegations"] and c["originals_unchanged"] and c["stamps"] == 3
        assert c["applied"] == c["apply"] == enabled
        assert c["original_shape"] == [480, 720, 3] and c["shape"] == [
            480,
            360 if enabled else 720,
            3,
        ]
        assert c["verified"]["proof"]["exit"] == c["verified"]["c2pa"]["exit"] == 0
        assert (c["rgb_sha256"] != c["baseline_sha256"]) == enabled
    balance = read(folder / "balance.json")
    assert len(balance["runs"]) == 3
    for r in balance["runs"]:
        assert (
            not r["errors"]
            and not r["different_bytes"]
            and r["lengths"][0] == r["lengths"][1]
        )
        for k in ("settings", "output"):
            assert r["files"][k]["python"] == r["files"][k]["rust"]
    signed = read(folder / "cases.json")
    for record in (signed, batch, balance):
        assert (record["cli_sha256"], record["desktop_sha256"]) == (cli, desktop)
    changes, checks = prior.checked_cases(
        signed, {"parallel"} if name == "windows" else set()
    )
    if name == "windows":
        attempts = read(folder / "attempts.json")
        log = attempts["attempts"]
        assert len(log)==2 and "WinError 32" in log[0] and "'python', 2" in log[0]
        assert log[1].startswith("parallel 0 2 ")
        repeat = attempts["repeat"]
        assert repeat["cli_sha256"] == cli and repeat["desktop_sha256"] == desktop
        rep, extra = prior.checked_cases(repeat, only_parallel=True)
        assert rep == 1 and extra == 8
        pending += 1
    cargo=read(folder/"cargo.json")
    assert cargo==dict(standalone_unit=28,standalone_contract=8,full_nef=1,desktop_transfer=1,
                       desktop=40 if name=="windows" else 39,fmt=0,clippy=0)
    review = read(folder / "obligations.json")
    assert not review["attested"] and not review["waived"]
    remaining = sum(review["uncovered"].values())
    print(
        name,
        f"40/40 CLI, 19/19 cámara, 3/3 NEF, 2/2 lotes. Firma {checks}/54 en la primera serie. Rust Anything {remaining} pendientes.",
    )
    return pending + changes + remaining


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--packages", action="store_true")
    parser.add_argument("--strict", action="store_true")
    options = parser.parse_args()
    prior.receipts(HERE, prior.lines((HERE / "SHA256SUMS").read_text(encoding="utf-8")))
    prior.receipts(ROOT, read(HERE / "sources.json"))
    pictures = [None] * 4
    if options.packages:
        artifacts = prior.lines((HERE / "paquetes.sha256").read_text(encoding="utf-8"))
        assert set(artifacts) == set(PACKAGES.values()) | {VIEWER}
        prior.receipts(RUST / "target", artifacts)
        line = next(
            l
            for l in (RUST / "target" / VIEWER).read_text(encoding="utf-8").splitlines()
            if l.startswith("const records=")
        )
        pictures = json.loads(line.removeprefix("const records=").removesuffix(";"))
    pending = sum(
        platform(name, images, options.packages)
        for name, images in zip(PACKAGES, pictures[:2], strict=True)
    )
    pending += extra_views(*pictures[2:])
    mac_inputs()
    missing = {"windows", "linux", "macos"} - set(PACKAGES)
    print(
        "Integridad verificada. Siguen pendientes diferencias, revisión en pantalla, Linux de escritorio y macOS."
    )
    return int(options.strict and bool(pending or missing))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Sin -O")
    raise SystemExit(main())
