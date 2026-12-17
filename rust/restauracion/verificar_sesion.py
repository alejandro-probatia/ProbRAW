"""Summarize only public digests and control values. Verify all TIFF/Proof pairs."""

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import tifffile
from PIL import Image


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def comparison(a, b):
    with Image.open(a) as i, Image.open(b) as j:
        x, y = np.array(i.convert("RGB")), np.array(j.convert("RGB"))
    assert x.shape == y.shape
    return int(np.count_nonzero(np.any(x != y, axis=2)))


def fields(a, b, prefix=""):
    if isinstance(a, dict) and isinstance(b, dict):
        return [
            leaf
            for k in sorted(set(a) | set(b))
            for leaf in (
                fields(a.get(k), b.get(k), prefix + k + ".")
                if k in a and k in b
                else [prefix + k]
            )
        ]
    return [] if a == b else [prefix.rstrip(".")]


def summarize(base, out, cli):
    records = {"cli": sha(cli.read_bytes()), "runs": {}}
    compare = {}
    names = [
        "prevC",
        "postC",
        "betaC",
        "postControl",
        "betaControl",
        "postU",
        "betaU",
        "postE",
    ]
    for name in names:
        work = base / name
        side = "python" if name.startswith("beta") else "rust"
        root = work / ("Sesión" if name.endswith("U") else "Sesion")
        src, dst = root / "01_ORG", root / "02_DRV"
        inputs = list(src.glob("*.dng"))
        assert len(inputs) == 9
        digests = {sha(p.read_bytes()) for p in inputs}
        assert digests == {records.setdefault("raw", next(iter(digests)))}
        row = records["runs"][name] = {"steps": {}, "outputs": {}, "sidecars": {}}
        for state in sorted(work.glob("*/" + side + ".json")):
            stage = state.parent.name
            row["sidecars"][stage] = read(state.parent / "cambios.json")
            for key, v in read(state).items():
                assert not v["prompts"]
                r = v["recipe"]
                details = {
                    k: v[k]
                    for k in ("current", "cached", "hint", "warning", "selection")
                    if k in v
                }
                details.update(
                    mode=r["white_balance_mode"],
                    values=r["wb_multipliers"],
                    bright=r["libraw_bright"],
                )
                if stage == "invalid" and key == "09":
                    details["error_in_log"] = v["error"]
                p = state.parent / (key + ".png")
                if p.exists():
                    with Image.open(p) as im:
                        details["shape"] = list(im.size)
                        details["rgb"] = sha(im.convert("RGB").tobytes())
                row["steps"][stage + "/" + key] = details
        compare[name] = {}
        for image in sorted(dst.glob("*.tiff")):
            raw = src / (image.stem + ".dng")
            proof = image.with_name(image.name + ".probraw.proof.json")
            result = subprocess.run(
                [cli, "verify-proof", proof, "--tiff", image, "--raw", raw],
                cwd=work,
                capture_output=True,
                check=False,
                timeout=40,
                env={
                    **os.environ,
                    "PROBRAW_NATIVE_ONLY": "1",
                    "PROBRAW_HOME": str(work / side / ".probraw"),
                },
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            assert result.returncode == 0, (name, image.stem, result.stderr[-380:])
            info = read(proof)
            compare[name][image.stem] = info
            with tifffile.TiffFile(image) as t:
                samples = t.pages[0].asarray()
                assert samples.shape == (480, 720, 3) and samples.dtype == np.uint16
            recipe = info["process"]["recipe_parameters"]
            row["outputs"][image.stem] = {
                "tiff": sha(image.read_bytes()),
                "pixels": sha(samples.tobytes()),
                "mode": recipe["white_balance_mode"],
                "bright": recipe["libraw_bright"],
                "proof": sha(proof.read_bytes()),
                "verified": result.returncode,
            }
        assert len(row["outputs"]) == len(list(dst.glob("*.proof.json")))
        if name.endswith("C"):
            row["navigation_pixels"] = comparison(
                work / "adyacente/02.png", work / "directa/02.png"
            )
            row["identity_pixels"] = comparison(
                work / "original/03.png", work / "original/04.png"
            )
        if name == "betaU":
            log = (work / "ruta/preview.log").read_text(encoding="utf-8")
            row["io_error"] = "Input/output error" in log
    records["comparison"] = {}
    for key, beta in compare["betaC"].items():
        cur = compare["postC"][key]
        orig = base / "betaC/exportar" / (key + ".png")
        new = base / "postC/exportar" / (key + ".png")
        records["comparison"][key] = {
            "preview_pixels": comparison(orig, new),
            "proof_differences": fields(beta, cur),
            "tiff_equal": records["runs"]["betaC"]["outputs"][key]["tiff"]
            == records["runs"]["postC"]["outputs"][key]["tiff"],
        }
    print(
        [
            (k, len(v["outputs"]), v.get("navigation_pixels"), v.get("identity_pixels"))
            for k, v in records["runs"].items()
        ]
    )
    print(
        [
            (k, v["preview_pixels"], v["tiff_equal"])
            for k, v in records["comparison"].items()
        ]
    )
    out.write_text(
        json.dumps(records, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Se requieren comprobaciones de Python")
    summarize(*(Path(p).resolve() for p in sys.argv[1:]))
