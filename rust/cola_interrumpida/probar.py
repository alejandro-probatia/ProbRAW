"""Ejecuta una cola mixta reproducible, con o sin cancelación, en Qt fuera de pantalla."""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import tifffile

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
sys.path.insert(0, str(RUST))
from monitor import ejecutar as test

from probraw.session import create_session


def fixture(root, compression="zip"):
    src = root / "01_ORG"
    dest = root / "02_DRV"
    src.mkdir(parents=True)
    dest.mkdir()
    (root / ".qa-monitor").touch()
    (root / ".qa-interrumpir").touch()
    names = [
        "01-azul.tiff",
        "02-rota.jpg",
        "03-ausente.tiff",
        "04-ámbar.tiff",
        "05-verde.tiff",
    ]
    protected = {}
    for i, name in enumerate(names):
        path = src / name
        if i == 1:
            path.write_bytes(b"not a JPEG")
        else:
            if i == 2:
                path = root / "copia.tiff"
            pixels = np.random.default_rng(246 + i).integers(
                0, 65536, (85 + i, 140 + 2 * i, 3), dtype=np.uint16
            )
            tifffile.imwrite(path, pixels, photometric="rgb", metadata=None)
        protected[path] = test.sha(path)
    collision = dest / names[0]
    collision.write_bytes(b"previous")
    protected[collision] = test.sha(collision)
    create_session(
        root,
        name="Cola",
        queue=[{"source": str(src / name), "status": "pending"} for name in names],
        state={
            "batch_input_dir": str(src),
            "batch_output_dir": str(dest),
            "tiff_compression": compression,
            "tiff_maxworkers": 2,
        },
    )
    return protected


def run(out, probe, cancel, workers, incomplete=False, compression="zip"):
    if probe:
        test.PROBE = probe / test.PROBE.name
        # The standalone desktop also resolves C2PA next to its executable.
        c2pa = probe / "c2pa"
        if incomplete:
            assert not c2pa.exists()
        elif not c2pa.exists():
            shutil.copytree(test.CLI.parent / "c2pa", c2pa)
        native = probe / "native"
        if not native.exists():
            shutil.copytree(test.CLI.parent / "native", native)
        os.environ["PATH"] = str(test.CLI.parent) + os.pathsep + os.environ["PATH"]
    side = "rust" if probe else "python"
    test.HERE = HERE
    assert not cancel or (probe and workers == 2)
    out.mkdir(parents=True)
    report = {"side": side, "workers": workers, "cli": test.sha(test.CLI), "runs": {}}
    if probe:
        report.update(
            probe=test.sha(test.PROBE),
            desktop=test.sha(Path(os.environ["PROBRAW_NATIVE_GUI"])),
        )
    tempbase = Path("tmp") if os.name == "nt" else Path(os.environ["TMPDIR"])
    tempbase.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=tempbase, prefix="qa-cola-") as tmp:
        work = Path(tmp).resolve()
        root = work / "Cola"
        dest = root / "02_DRV"
        sources = fixture(root, compression)
        if compression != "zip":
            report["compression_override"] = compression
        report["originals"] = {
            f.relative_to(root).as_posix(): h for f, h in sources.items()
        }
        if cancel:
            (root / ".qa-cancel").touch()
        previous = {}
        for tag in ("cancelar", "volver") if cancel else ("directo",):
            stage = out / tag
            stage.mkdir()
            resume = tag == "volver"
            if resume:
                (root / ".qa-resume").touch()
            states = test.launch(
                work, root, stage, side, resume=resume, workers=workers
            )
            assert all(f.is_file() and test.sha(f) == h for f, h in sources.items())
            outputs = {p.name: test.sha(p) for p in dest.iterdir() if p.is_file()}
            assert all(outputs[n] == h for n, h in previous.items())
            previous = outputs
            checks = {}
            for p in dest.glob("*.tiff"):
                if p in sources:
                    continue
                raw = root / "01_ORG" / p.name.replace("_v002", "")
                f = p.with_name(p.name + ".probraw.proof.json")
                command = [test.CLI, "verify-proof", f, "--tiff", p, "--raw", raw]
                process = subprocess.run(
                    command,
                    cwd=work,
                    env={
                        **os.environ,
                        "PROBRAW_NATIVE_ONLY": "1",
                        "PROBRAW_HOME": str(work / side / ".probraw"),
                    },
                    check=False,
                    capture_output=True,
                    timeout=45,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
                assert process.returncode == 0, (
                    process.stdout[-180:],
                    process.stderr[-230:],
                )
                with tifffile.TiffFile(p) as file:
                    pixels = file.asarray()
                    assert (
                        np.array_equal(pixels, tifffile.imread(raw))
                        and pixels.dtype == np.uint16
                    )
                    checks[p.name] = {
                        "source": test.sha(raw),
                        "proof": test.sha(f),
                        "verified": True,
                        "tiff": test.sha(p),
                        "compression": file.pages[0].compression.name,
                        "pixels": hashlib.sha256(pixels.tobytes()).hexdigest(),
                    }
            data = test.clean(states, work)
            text = json.dumps(data, ensure_ascii=False)
            text = text.replace(json.dumps(repr(str(work))[1:-1])[1:-1], "$ROOT")
            report["runs"][tag] = {
                "states": json.loads(text),
                "files": outputs,
                "checks": checks,
            }
            print(side, tag, "TIFF", sorted(checks), flush=True)
            for k, r in data.items():
                if k in ("mixta", "errores", "parar", "reparada"):
                    print(k, r["summary"], r["tasks"][-1], r["global"][0], flush=True)
        (out / "resultado.json").write_text(
            json.dumps(report, indent=2, ensure_ascii=False) + "\n",
            encoding="utf8",
            newline="\n",
        )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    p.add_argument("probe", nargs="?", type=Path)
    p.add_argument("--cancel", action="store_true")
    p.add_argument("--without-c2pa", action="store_true")
    p.add_argument("--compression", choices=("zip", "none"), default="zip")
    args = p.parse_args()
    assert not args.without_c2pa or args.probe
    run(
        args.out.resolve(),
        args.probe.resolve(strict=True) if args.probe else None,
        args.cancel,
        2 if args.cancel else 1,
        args.without_c2pa,
        args.compression,
    )
