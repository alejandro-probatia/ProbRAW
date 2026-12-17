"""Use isolated profiles. Keep hashes and dimensions, never the original or its previews."""

import hashlib
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageCms

from probraw.display_color import detect_system_display_profile
from probraw.profile.generic import find_standard_output_profile

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
sys.path.insert(0, str(RUST))
from monitor import ejecutar as launch

NEF_SHA = "6fcf5d4079368f7a2ac1c4c9b7638b524bcfe83c8209a2a91d3afed5d12e8cc7"


def inputs(root, formats):
    root.mkdir()
    for profile in ("srgb", "prophoto"):
        shutil.copyfile(
            find_standard_output_profile(profile), root / (profile + ".icc")
        )
    series = root / "Serie"
    series.mkdir(parents=True)
    (root / "Vacia").mkdir()
    (root / ".qa-monitor").touch()
    (root / ".qa-miniaturas").touch()
    if formats:
        from formatos import generate

        (root / ".formats").touch()
        generate(series)
        return {p.name: sha(p) for p in sorted(series.iterdir())}
    chart = RUST.parent / "testdata/charts/synthetic_colorchecker.tiff"
    camera = RUST.parent / "testdata/raw/batch/AMG_20190709_TRASIEGO_0004.NEF"
    assert launch.sha(camera) == NEF_SHA
    shutil.copyfile(chart, series / "A_Carta.tiff")
    for name, w, h in [
        ("B_Pequeña.png", 83, 55),
        ("C_Vertical.tif", 267, 499),
        ("D_Gris.jpg", 328, 224),
    ]:
        y, x = np.mgrid[:h, :w]
        a = np.stack((x % 233, (x + 2 * y) % 256, (y * 3) % 221), axis=-1).astype("u1")
        if name.endswith(".jpg"):
            a = np.repeat(a[:, :, 1:2], 3, axis=2)
        Image.fromarray(a).save(series / name)
    shutil.copyfile(camera, series / "E_Camara.NEF")
    return {p.name: launch.sha(p) for p in sorted(series.iterdir())}


def rgb(a):
    h, w, n = a.shape
    assert n == 3 and a.dtype == np.uint8
    return [
        w,
        h,
        hashlib.sha256(a.tobytes()).hexdigest(),
        "#{:02x}{:02x}{:02x}".format(*tuple(a[h // 2, w // 2])),
    ]


def scale(a, size):
    h, w, _ = a.shape
    ratio = size / max(h, w)
    shape = max(1, round(w * ratio)), max(1, round(h * ratio))
    mode = cv2.INTER_AREA if ratio < 1 else cv2.INTER_LINEAR
    return rgb(cv2.resize(a, shape, interpolation=mode))


def sha(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def cache(work, auto):
    profiles = {
        name: work / "Ensayo" / (name + ".icc") for name in ("srgb", "prophoto")
    }
    if auto:
        profiles["auto"] = auto
    transforms = {
        name: ImageCms.buildTransformFromOpenProfiles(
            ImageCms.createProfile("sRGB"),
            ImageCms.getOpenProfile(str(profile)),
            "RGB",
            "RGB",
            renderingIntent=ImageCms.Intent.RELATIVE_COLORIMETRIC,
        )
        for name, profile in profiles.items()
    }
    entries = {}
    for p in sorted(work.rglob("*.png")):
        if "thumbnails" not in p.parts:
            continue
        with Image.open(p) as photo:
            full = np.asarray(photo.convert("RGB"))
        converted = {
            name: np.asarray(ImageCms.applyTransform(Image.fromarray(full), transform))
            for name, transform in transforms.items()
        }
        converted.setdefault("auto", full)
        digest = rgb(full)[2]
        if digest in entries:
            continue
        entries[digest] = {
            "master": rgb(full),
            "sizes": {str(n): scale(full, n) for n in (72, 132, 161, 220)},
        }
        entries[digest]["converted"] = {
            k: {str(n): scale(a, n) for n in (72, 132, 161, 220)}
            for k, a in converted.items()
        }
    return entries


def run(out, side, small, formats):
    out = out.resolve()
    out.mkdir(parents=True)
    launch.HERE = HERE
    launch.PROBE = RUST / "target/functional-detalle/release" / launch.PROBE.name
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        work = Path(tmp).resolve()
        root = work / "Ensayo"
        originals = inputs(root, formats)
        auto = detect_system_display_profile()
        if small:
            (root / ".small").touch()
        report = {"side": side, "start": 72 if small else 132, "originals": originals}
        report["profiles"] = {
            name: launch.sha(root / (name + ".icc")) for name in ("prophoto", "srgb")
        }
        report["profiles"]["auto"] = sha(auto) if auto else None
        if side == "rust":
            report.update(
                cli=launch.sha(launch.CLI),
                desktop=launch.sha(Path(os.environ["PROBRAW_NATIVE_GUI"])),
                probe=launch.sha(launch.PROBE),
            )
        for stage in ("cold", "disk"):
            dest = out / stage
            dest.mkdir()
            data = launch.launch(work, root, dest, side, resume=stage == "disk")
            assert all(sha(root / "Serie" / n) == s for n, s in originals.items())
            report[stage] = data
            masters = cache(work, auto)
            if stage == "cold":
                report["masters"] = masters
            else:
                assert masters == report["masters"]
            print(
                stage,
                len(masters),
                {
                    k: [x["source"][:2] for x in v["frames"].values()]
                    for k, v in data.items()
                    if k in ("first", "220")
                },
                flush=True,
            )
        with (out / "prueba.json").open("x", encoding="utf8", newline="\n") as f:
            json.dump(report, f, indent=2, ensure_ascii=False)
            f.write("\n")


if __name__ == "__main__":
    if (
        not __debug__
        or len(sys.argv) < 3
        or sys.argv[2] not in ("rust", "python")
        or sys.argv[3:] not in ([], ["--small"], ["--tiff"])
    ):
        raise SystemExit("Sin -O. DESTINO (python | rust) [--small | --tiff]")
    run(Path(sys.argv[1]), sys.argv[2], "--small" in sys.argv, "--tiff" in sys.argv)
