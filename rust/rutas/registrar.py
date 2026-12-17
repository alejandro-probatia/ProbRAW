"""Cross-check full TIFFs, RAW originals, Proof and Qt state without publishing private paths."""

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import tifffile
from PIL import Image

SERIES = [
    "betaU",
    "betaN",
    "previaU",
    "previaN",
    "previaC",
    "pruebaU",
    "pruebaN",
    "actualC",
    "actualCancel",
]
EXPORTS = ["rapida-1", "lista-1", "doble-1", "doble-2", "leyendo-1"]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def file(path):
    return sha(path.read_bytes())


def read(path):
    return json.loads(path.read_bytes())


def check_proof(work, side, cli, proof, tiff, raw, valid):
    p = subprocess.run(
        [cli, "verify-proof", proof, "--tiff", tiff, "--raw", raw],
        cwd=work,
        env={
            **os.environ,
            "PROBRAW_NATIVE_ONLY": "1",
            "PROBRAW_HOME": str(work / side / ".probraw"),
            "RUST_ANYTHING_FALLBACK_LOG": str(work / "verificador"),
        },
        timeout=45,
        check=False,
        capture_output=True,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    expected = (0, "ok") if valid else (2, "failed")
    result = json.loads(p.stdout)
    assert (
        (p.returncode, result["status"]) == expected
        and result["signature_valid"]
        and not p.stderr
    )
    assert not (work / "verificador").read_bytes()
    return {
        "code": p.returncode,
        "status": result["status"],
        "signature_valid": result["signature_valid"],
        "stdout": sha(p.stdout),
        "source": file(raw),
    }


def collect(work, cli):
    side = "python" if work.name.startswith("beta") else "rust"
    root = work / "Sesion"
    dest = root / "02_DRV"
    out = work / "medidas"
    inputs = read(out / "originales.json")
    sources = {Path(k).stem: root / k for k in inputs if k.endswith(".dng")}
    for key, h in inputs.items():
        assert file(root / key) == h
    frames = read(out / (side + ".json"))
    for key, v in frames.items():
        report = v.pop("report")
        v["report_sha256"] = sha(report.encode())
        if report:
            r = json.loads(report)
            assert Path(r["output_dir"]) == dest
            r["output_dir"] = "02_DRV"
            for artifact in [*r["outputs"], *r["errors"]]:
                for k in ("source", "output", "proof", "raw_sidecar"):
                    if artifact.get(k):
                        path = Path(artifact[k])
                        assert path.is_file(), path
                        artifact[k] = path.relative_to(root).as_posix()
            v["relative_report"] = r
        image = out / (key + ".png")
        if image.exists():
            with Image.open(image) as pic:
                v["image"] = {
                    "size": list(pic.size),
                    "pixels": sha(pic.convert("RGB").tobytes()),
                    "sha256": file(image),
                }
        assert v["queue"] == 0
    rendered = {}
    for p in sorted(dest.glob("*.tiff")):
        proof = p.with_name(p.name + ".probraw.proof.json")
        raw = sources[p.stem]
        wrong = next(f for f in sources.values() if f != raw)
        assert file(raw) != file(wrong)
        with tifffile.TiffFile(p) as t:
            a = t.pages[0].asarray()
            assert a.dtype == np.uint16 and a.shape == (480, 720, 3)
        recipe = read(proof)["process"]["recipe_parameters"]
        rendered[p.stem] = {
            "file": file(p),
            "pixels": sha(a.tobytes()),
            "proof": file(proof),
            "brightness": recipe["libraw_bright"],
            "actual": check_proof(work, side, cli, proof, p, raw, True),
            "different": check_proof(work, side, cli, proof, p, wrong, False),
        }
    assert len(rendered) == len(list(dest.glob("*.proof.json")))
    return {"input": inputs, "states": frames, "files": rendered}


def main():
    lab, cli, out = (Path(x).resolve() for x in sys.argv[1:4])
    result = {"cli": file(cli), "series": {}}
    for name in SERIES:
        q = collect(lab / name, cli)
        result["series"][name] = q
        print(
            name,
            len(q["files"]),
            [v["file"][:8] for v in q["files"].values()],
            flush=True,
        )
    with out.open("x", encoding="utf8", newline="\n") as w:
        w.write(json.dumps(result, indent=2, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 4:
        raise SystemExit("LAB CONSOLA SALIDA.json")
    main()
