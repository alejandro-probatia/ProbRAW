"""Compare colour tools, the resulting edits, the audit and the final TIFF."""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import tifffile
from PIL import Image, ImageChops

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from aplicar import acciones as api

launch = api.ejecutar
launch.HERE = HERE
launch.PROBE = HERE.parent / "target/functional-blanco/release" / launch.PROBE.name
sha = launch.sha
A = "01_Muestra.dng"
T = "02_Azul.TIF"
STEPS = [
    ("inicio", "file", A),
    ("tungsteno", "light", 0),
    ("subir", "step", None),
    ("matiz", "tint", 3.5),
    ("flash", "light", 3),
    ("frio", "light", 6),
    ("manual", "light", 7),
    ("editar", "edit", None),
    ("reset", "reset", None),
    ("activar", "toggle", None),
    ("desactivar", "toggle", None),
    ("abrir", "file", T),
    ("oscuro", "pick", [10.0, 10.0]),
    ("saturado", "pick", [120.0, 10.0]),
    ("gris", "pick", [61.0, 50.0]),
    ("esquina", "pick", [0.0, 101.0]),
    ("borde", "pick", [48.5, 58.5]),
    ("carta", "file", A),
    ("neutro", "pick", [181.0, 414.0]),
    ("calido", "pick", [60.0, 60.0]),
    ("exportar", "export", None),
]


def diff_images(a, b):
    with Image.open(a) as ref, Image.open(b) as other:
        assert ref.size == other.size, (a, ref.size, other.size)
        diff = ImageChops.difference(ref.convert("RGB"), other.convert("RGB"))
        return {
            "dimensions": ref.size,
            "python": sha(a),
            "rust": sha(b),
            "pixels": int(np.count_nonzero(np.any(np.asarray(diff) != 0, axis=2))),
            "bounds": diff.getbbox(),
        }


def fixture(root):
    original = api.fixture(root, True)
    p = root / "01_ORG" / T
    image = np.full((102, 138, 3), [26000, 24000, 21000], dtype=np.uint16)
    image[0:23, :30] = 0
    image[0:23, 106:] = 65535
    image[50, 61] = [65535, 0, 500]
    image[59:, 0:56] = [19000, 21000, 24500]
    image[59:, 56:] = [19000, 21223, 21711]
    tifffile.imwrite(p, image, photometric="rgb")
    os.utime(p, ns=(1797336000000000000,) * 2)
    original[p] = sha(p)
    api.write_json(root / ".qa-white", STEPS)
    return original


def compare(out, keyboard=False):
    out.mkdir(parents=True)
    table = {
        "cli": sha(launch.CLI),
        "probe": sha(launch.PROBE),
        "desktop": sha(Path(os.environ["PROBRAW_NATIVE_GUI"])),
    }
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        work = Path(tmp).resolve()
        api.ensure_local_proof_identity(base_dir=work / "identity")
        for side in ["python", "rust"]:
            root = work / "Ensayo"
            original = fixture(root)
            if keyboard:
                (root / ".qa-white-keys").touch()
            state = launch.launch(work, root, out, side)
            assert all(sha(p) == h for p, h in original.items())
            files = {}
            for f in (root / "02_DRV").rglob("*"):
                if not f.is_file() or f.name == "01_Muestra.tiff":
                    continue
                key = f.relative_to(root / "02_DRV").as_posix()
                files[key] = sha(f)
                shutil.copyfile(f, out / (side + "-" + f.name))
            name = "01_Muestra_v002.tiff"
            image = root / "02_DRV" / name
            proof = image.with_name(name + ".probraw.proof.json")
            check = subprocess.run(
                [
                    launch.CLI,
                    "verify-proof",
                    proof,
                    "--tiff",
                    image,
                    "--raw",
                    root / "01_ORG" / A,
                ],
                cwd=work,
                env={
                    **os.environ,
                    "PROBRAW_NATIVE_ONLY": "1",
                    "PROBRAW_HOME": str(work / side / ".probraw"),
                },
                capture_output=True,
                timeout=35,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                check=True,
            )
            with tifffile.TiffFile(image) as tf:
                page = tf.pages[0]
                tiff = {
                    "shape": page.shape,
                    "bits": page.bitspersample,
                    "pixels": hashlib.sha256(page.asarray().tobytes()).hexdigest(),
                }
            # Hash the complete, unmodified report including absolute paths.
            # Do not publish the temporary machine's directory or private keys.
            report = state["exportar"]["report"].encode("utf-8")
            state["exportar"]["report"] = {
                "sha256": hashlib.sha256(report).hexdigest(),
                "bytes": len(report),
            }
            table[side] = {
                "tiff": tiff,
                "verification": check.returncode,
                "states": launch.clean(state, work),
                "outputs": files,
                "source": {f.name: h for f, h in original.items()},
            }
            print(side, len(state), list(files), flush=True)
            root.rename(work / ("run-" + side))
        if keyboard:
            control = out / "control"
            control.mkdir()
            root = work / "Ensayo"
            assert work.resolve() == work and (work / "python").resolve().parent == work
            (work / "python").rename(work / "first-profile")
            original = fixture(root)
            (root / ".qa-white-keys").touch()
            unsigned_time = json.loads((out / ("rust-" + proof.name)).read_bytes())[
                "generated_at_utc"
            ]
            (root / ".qa-white-time").write_text(unsigned_time, encoding="utf-8")
            check = launch.launch(work, root, control, "python")
            assert all(sha(p) == h for p, h in original.items())
            table["replay"] = {
                "outputs": {
                    f.name: sha(f)
                    for f in (root / "02_DRV").iterdir()
                    if f.is_file() and f.name in table["rust"]["outputs"]
                },
                "report": hashlib.sha256(
                    check["exportar"]["report"].encode("utf-8")
                ).hexdigest(),
                "screens": {},
                "elapsed": {},
            }
            for label, _, _ in STEPS:
                table["replay"]["screens"][label] = diff_images(
                    control / f"python-{label}.png", out / f"rust-{label}.png"
                )
                table["replay"]["elapsed"][label] = [
                    (folder / f"{side}-{label}-ms.txt").read_text(encoding="utf-8")
                    for folder, side in [
                        (out, "python"),
                        (out, "rust"),
                        (control, "python"),
                    ]
                ]
    table.update(screens={}, panels={}, changes={}, edits={})
    table["proof_fields"] = list(
        api.differences(
            *(
                json.loads(
                    (
                        out / (side + "-01_Muestra_v002.tiff.probraw.proof.json")
                    ).read_bytes()
                )
                for side in ["python", "rust"]
            )
        )
    )
    assert table["rust"]["source"] == table["python"]["source"]
    for label, _, _ in STEPS:
        a, b = [table[k]["states"][label] for k in ("python", "rust")]
        table["changes"][label] = [
            k for k in sorted(a.keys() | b.keys()) if a.get(k) != b.get(k)
        ]
        for field, prefix in (("screens", ""), ("panels", "panel-")):
            table[field][label] = diff_images(
                *(out / f"{k}-{prefix}{label}.png" for k in ("python", "rust"))
            )
        docs = [out / f"{k}-{label}-edit.json" for k in ("python", "rust")]
        table["edits"][label] = {
            "python": sha(docs[0]),
            "rust": sha(docs[1]),
            "fields": list(
                api.differences(*(json.loads(t.read_bytes()) for t in docs))
            ),
        }
        print(
            label,
            table["changes"][label],
            table["panels"][label]["pixels"],
            table["screens"][label]["pixels"],
            flush=True,
        )
    api.write_json(out / "color.json", table)
    return int(
        any(table["changes"].values())
        or any(x["pixels"] for x in table["screens"].values())
        or any(x["pixels"] for x in table["panels"].values())
        or any(x["python"] != x["rust"] for x in table["edits"].values())
        or table["python"]["outputs"] != table["rust"]["outputs"]
    )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar Python sin -O")
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("out", type=Path)
    args.add_argument(
        "--keyboard",
        action="store_true",
        help="Press Up in the temperature field and repeat with common timings",
    )
    opts = args.parse_args()
    sys.exit(compare(opts.out.resolve(), opts.keyboard))
