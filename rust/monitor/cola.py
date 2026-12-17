"""Differential replay of a mixed queue in real, isolated Qt windows."""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import tifffile
from PIL import Image, ImageChops

HERE = Path(__file__).resolve().parent
import ejecutar as prueba

from probraw.provenance.probraw_proof import ensure_local_proof_identity
from probraw.session import create_session

STATES = [
    "inicio",
    "mixta",
    "reposo",
    "recuperada",
    "reintento",
    "invalida",
    "limpia",
    "vacia",
]


def fixture(root, raw):
    src = root / "01_ORG"
    dest = root / "02_DRV"
    src.mkdir(parents=True)
    dest.mkdir()
    (root / ".qa-monitor").touch()
    names = ["01-bien.TIF", "02-rota.jpg", "03-nueva.png", "04.txt"]
    if raw:
        names[0] = "01-bien.NEF"
        shutil.copyfile(raw, src / names[0])
        os.utime(src / names[0], ns=(1797336000000000000,) * 2)
    else:
        tifffile.imwrite(
            src / names[0],
            np.random.default_rng(1283).integers(
                0, 65536, (64, 128, 3), dtype=np.uint16
            ),
            photometric="rgb",
            metadata=None,
        )
    (src / names[1]).write_bytes(b"damaged image")
    (src / names[3]).write_bytes(b"not an image")
    Image.new("RGB", (122, 78), (175, 154, 56)).save(root / "copia.png")
    (dest / "01-bien.tiff").write_bytes(b"previous")
    create_session(
        root,
        name="Procesado",
        queue=[{"source": str(src / name), "status": "pending"} for name in names],
        state={
            "batch_input_dir": str(src),
            "batch_output_dir": str(dest),
            "tiff_compression": "none",
            "tiff_maxworkers": 1,
        },
    )
    return [
        src / names[0],
        src / names[1],
        src / names[3],
        root / "copia.png",
        dest / "01-bien.tiff",
    ]


def compare(out, raw=None):
    out.mkdir(parents=True)
    proofs = {}
    sides = {}
    source_hash = prueba.sha(raw) if raw else None
    report = {
        "cli": prueba.sha(prueba.CLI),
        "probe": prueba.sha(prueba.PROBE),
        "checks": {},
        "screens": {},
        "emissions": {},
        "files": {},
        "tiffs": {},
    }
    with tempfile.TemporaryDirectory(dir=out.parent, prefix="cola-") as tmp:
        work = Path(tmp).resolve()
        root = work / "Ensayo"
        ensure_local_proof_identity(base_dir=work / "identity")
        for side in ["python", "rust"]:
            inputs = {p: prueba.sha(p) for p in fixture(root, raw)}
            start = datetime.now(UTC).replace(microsecond=0)
            data = prueba.launch(work, root, out, side)
            stop = datetime.now(UTC).replace(microsecond=0)
            times = {}
            report["emissions"][side] = {
                "start": start.isoformat(),
                "stop": stop.isoformat(),
                "issued": times,
            }
            assert all(
                p.is_file() and prueba.sha(p) == value for p, value in inputs.items()
            )

            def private_paths(value):
                if isinstance(value, str):
                    return value.replace(repr(str(work))[1:-1], "$ROOT")
                if isinstance(value, list):
                    return [private_paths(v) for v in value]
                if isinstance(value, dict):
                    return {k: private_paths(v) for k, v in value.items()}
                return value

            report["checks"][side] = private_paths(prueba.clean(data, work))
            if raw:
                path = root / "01_ORG/01-bien.NEF.probraw.json"
                sides[side] = json.loads(path.read_bytes())
                assert sides[side]["source"]["sha256"] == source_hash
                assert (
                    start <= datetime.fromisoformat(sides[side]["updated_at"]) <= stop
                )
                (out / (side + "-ajustes.json")).write_bytes(path.read_bytes())
                report.setdefault("sidecars", {})[side] = prueba.sha(path)
            files = {
                p.relative_to(root).as_posix(): prueba.sha(p)
                for p in (root / "02_DRV").rglob("*")
                if p.is_file()
            }
            report["files"][side] = files
            report["tiffs"][side] = {}
            for p in (root / "02_DRV").glob("*.tiff"):
                if p.name == "01-bien.tiff":
                    continue
                proof = json.loads(Path(str(p) + ".probraw.proof.json").read_bytes())
                source = (
                    root
                    / "01_ORG"
                    / (
                        ("01-bien.NEF" if raw else "01-bien.TIF")
                        if p.name.startswith("01-")
                        else "03-nueva.png"
                    )
                )
                result = subprocess.run(
                    [
                        prueba.CLI,
                        "verify-proof",
                        str(p) + ".probraw.proof.json",
                        "--tiff",
                        p,
                        "--raw",
                        source,
                    ],
                    cwd=work,
                    env={
                        **os.environ,
                        "PROBRAW_NATIVE_ONLY": "1",
                        "PROBRAW_HOME": str(work / side / ".probraw"),
                    },
                    capture_output=True,
                    timeout=30,
                    check=False,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
                assert result.returncode == 0, (
                    side,
                    p,
                    result.stdout[-340:],
                    result.stderr[-300:],
                )
                issued = proof["generated_at_utc"]
                assert (
                    issued.endswith("Z")
                    and start <= datetime.fromisoformat(issued) <= stop
                )
                times[p.name] = issued
                proofs.setdefault(p.name, {})[side] = proof
                with tifffile.TiffFile(p) as tif:
                    page = tif.pages[0]
                    icc = page.tags[34675].value
                    pixels = page.asarray()
                    record = {
                        "verified": True,
                        "settings": hashlib.sha256(
                            json.dumps(
                                proof["process"]["render_settings"],
                                sort_keys=True,
                                ensure_ascii=False,
                            ).encode()
                        ).hexdigest(),
                        "samples": hashlib.sha256(pixels.tobytes()).hexdigest(),
                        "icc": hashlib.sha256(icc).hexdigest(),
                        "software": page.software,
                        "compression": int(page.compression),
                        "bytes": p.stat().st_size,
                        "embedded": proof["c2pa"]["embedded"],
                        "rgb": pixels.reshape(-1, 3)[:3].tolist(),
                    }
                    report["tiffs"][side][p.name] = record
                debug = out / "details"
                debug.mkdir(exist_ok=True)
                (debug / (side + "-" + p.name + ".json")).write_text(
                    json.dumps(
                        proof["process"]["render_settings"],
                        ensure_ascii=False,
                        indent=2,
                    ),
                    encoding="utf-8",
                )

            print(side, sorted(files), flush=True)
            assert root.parent == work and (root / ".qa-monitor").is_file()
            root.rename(work / ("run-" + side))

        # Third execution is separate from the independent real-clock pair.
        assert set(proofs) == {"01-bien_v002.tiff", "03-nueva.tiff"}
        clock = [proofs[name]["rust"]["generated_at_utc"] for name in sorted(proofs)]
        assert clock == sorted(clock)
        control = out / "control"
        control.mkdir()
        original = {p: prueba.sha(p) for p in fixture(root, raw)}
        prueba.launch(
            work,
            root,
            control,
            "python",
            times=clock,
            sidecar_time=sides["rust"]["updated_at"] if raw else None,
        )
        if raw:
            path = root / "01_ORG/01-bien.NEF.probraw.json"
            sides["control"] = json.loads(path.read_bytes())
            assert prueba.sha(raw) == source_hash
            report["source_intact"] = True
            report["sidecars"]["control"] = prueba.sha(path)
            report["profile_relative"] = {
                side: data["color_management"]["icc_profile_path"].startswith(
                    "00_configuraciones/profiles/standard/"
                )
                for side, data in sides.items()
            }
            report["control_count"] = {
                side: [
                    len(data[k]) for k in ("detail_adjustments", "render_adjustments")
                ]
                for side, data in sides.items()
            }
            (out / "control-ajustes.json").write_bytes(path.read_bytes())
        assert all(prueba.sha(p) == digest for p, digest in original.items())
        report["same_instants"] = {
            p.relative_to(root).as_posix(): prueba.sha(p)
            for p in (root / "02_DRV").rglob("*")
            if p.is_file()
        }
        print(
            "same instants",
            report["same_instants"] == report["files"]["rust"],
            flush=True,
        )

    def differences(a, b, path):
        if type(a) is not type(b):
            yield path
        elif isinstance(a, dict):
            for key in sorted(set(a) | set(b)):
                label = path + "." + key
                if key not in a or key not in b:
                    yield label
                else:
                    yield from differences(a[key], b[key], label)
        elif isinstance(a, list) and len(a) == len(b):
            for index, (left, right) in enumerate(zip(a, b, strict=True)):
                yield from differences(left, right, f"{path}[{index}]")
        elif a != b:
            yield path

    if raw:
        report["sidecar_differences"] = {
            side: list(differences(sides[side], sides["rust"], ""))
            for side in ["python", "control"]
        }
        print("Sidecar differences", report["sidecar_differences"], flush=True)
    report["proof_differences"] = {
        name: list(differences(pair.get("python"), pair.get("rust"), ""))
        for name, pair in proofs.items()
    }
    for name, fields in report["proof_differences"].items():
        print(name, fields, flush=True)
    a, b = report["checks"].values()
    bad = []
    for label in a:
        if label.endswith("-progress"):
            if a[label] != b[label]:
                bad.append(label)
            print(label, len(a[label]), len(b[label]), a[label] == b[label])
            continue
        changed = [k for k in a[label] if a[label][k] != b[label][k]]
        pa, pb = [out / (side + "-" + label + ".png") for side in ["python", "rust"]]
        with Image.open(pa) as im1, Image.open(pb) as im2:
            count = -1
            bounds = None
            dims = [list(im1.size), list(im2.size)]
            if im1.size == im2.size:
                d = ImageChops.difference(im1.convert("RGB"), im2.convert("RGB"))
                r, g, blue = d.split()
                count = sum(
                    ImageChops.lighter(r, ImageChops.lighter(g, blue)).histogram()[1:]
                )
                bounds = d.getbbox()
        report["screens"][label] = {
            "python": prueba.sha(pa),
            "rust": prueba.sha(pb),
            "pixels": count,
            "dimensions": dims,
            "bounds": bounds,
        }
        print(label, changed, count, bounds)
        if changed or count:
            bad.append(label)
    report["different"] = bad
    with (out / "report.json").open("x", encoding="utf-8", newline="\n") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
        f.write("\n")
    return int(
        bool(bad)
        or (raw and len(set(report["sidecars"].values())) != 1)
        or report["files"]["python"] != report["files"]["rust"]
        or report["same_instants"] != report["files"]["rust"]
    )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O")
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("out", type=Path)
    args.add_argument(
        "--nef",
        action="store_true",
        help="Use a private working copy of the NEF fixture",
    )
    options = args.parse_args()
    raw = (
        prueba.ROOT / "testdata/raw/batch/AMG_20190709_TRASIEGO_0004.NEF"
        if options.nef
        else None
    )
    raise SystemExit(compare(options.out.resolve(), raw))
