"""Contraste reproducible de fotografías, transformación de color y parte firmada de cada TIFF."""
import hashlib
import io
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageCms
import tifffile


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def delta(actual, expected):
    assert actual.shape == expected.shape
    d = np.abs(actual.astype(np.int32) - expected.astype(np.int32))
    return dict(samples=d.size, different=int(np.count_nonzero(d)), mean=round(float(d.mean()), 6),
                p99=round(float(np.percentile(d, 99)), 4), maximum=int(d.max()))


def colors(tiff, source, array, icc, frame):
    with Image.open(frame) as shown:
        preview = np.asarray(shown.convert("RGB"))
    profile = ImageCms.ImageCmsProfile(io.BytesIO(icc))
    srgb = ImageCms.createProfile("sRGB")
    # Same 8-bit RGB approximation as the beta, including Pillow's high byte.
    with Image.open(tiff) as im:
        high = np.asarray(ImageCms.profileToProfile(im, profile, srgb, outputMode="RGB"))
    # Reconstruct the quantization of the RAW viewer before conversion to sRGB.
    rounded = Image.fromarray(((array.astype(np.int32) + 128) // 257).astype("uint8"))
    converted = np.asarray(ImageCms.profileToProfile(
        rounded, profile, srgb, outputMode="RGB", renderingIntent=1
    ))
    results = {"high_byte": delta(preview, high), "rounded": delta(preview, converted)}
    if source.suffix.lower() != ".dng":
        if source.suffix.lower() == ".tiff":
            original = tifffile.imread(source)
        else:
            with Image.open(source) as im:
                original = np.asarray(im.convert("RGB"))
        if original.dtype == np.uint8:
            original = original.astype(np.uint16) * 257
        assert original.dtype == np.uint16
        results["decoded"] = delta(original, array)
    return results


def measure(directory, report, name, data):
    path = directory / "Entregas" / name
    raw = path.read_bytes()
    proof = path.with_name(name + ".probraw.proof.json").read_bytes()
    assert sha(raw) == data["tiff"] and sha(proof) == data["proof"]
    record = json.loads(proof)
    proc, c2pa = record["process"], record["c2pa"]
    assert c2pa["embedded"] and c2pa["status"]["status"] == "signed"
    assert c2pa["status"]["output_sha256_after_signing"] == data["tiff"]
    with tifffile.TiffFile(path) as f:
        assert len(f.pages) == 2 and list(f.pages[1].tags.keys()) == [52545]
        cut = f.pages[1].offset
        icc = f.pages[0].tags[34675].value
        a = f.pages[0].asarray()
        assert sha(a.tobytes()) == data["pixels"] and sha(icc) == proc["icc_profile_sha256"]
        assert a.dtype == np.uint16
    recipe = proc["recipe_parameters"]
    ref = recipe.get("chart_reference")
    if ref and Path(ref).is_absolute():
        ref = "$CASE/" + Path(ref).resolve().relative_to((directory / "Caso").resolve()).as_posix()
    profile = Path(proc["icc_profile_path_auxiliary"])
    root = (directory / "Caso").resolve()
    assert sha(profile.read_bytes()) == sha(icc)
    relative = (profile.resolve().relative_to(root).as_posix()
                if profile.resolve().is_relative_to(root) else profile.name)
    selected = report["states"][Path(name).stem]["when"]["selected"]
    result = dict(origin=data["source"], requested=selected, before_signature=sha(raw[:cut]),
                  offset=cut, signature_block=sha(raw[cut:]), icc=sha(icc), profile=relative,
                  recipe=proc["recipe_sha256"], settings=proc["render_settings_sha256"],
                  reference=ref, args=recipe.get("argyll_colprof_args"), curve=recipe["tone_curve"],
                  identity=c2pa["status"]["identity"])
    frame = directory / (path.stem + "-visor.png")
    if frame.is_file():
        source = directory / "Caso" / data["source"]
        assert sha(source.read_bytes()) == data["original"]
        result["view"] = colors(path, source, a, icc, frame)
    return result


def compare(dirs):
    previous, current, beta = [Path(p) for p in dirs]
    result = {}
    for key, base in zip(("antes", "actual", "python"), (previous, current, beta)):
        result[key] = {}
        for file in sorted(base.glob("*/resultado.json")):
            report = read(file)
            result[key][file.parent.name] = {
                name: measure(file.parent, report, name, data)
                for name, data in report["outputs"].items()
            }
    for name in ("fija", "menu", "estable"):
        file = Path("beta/Entregas") / (name + ".tiff.probraw.proof.json")
        a, b = [read(where / file)["process"] for where in (beta, current)]
        assert a["recipe_parameters"] == b["recipe_parameters"]
        assert {k for k in a.keys() | b.keys() if a.get(k) != b.get(k)} == {
            "icc_profile_path_auxiliary", "render_settings", "render_settings_sha256"
        }
        left, right = a["render_settings"], b["render_settings"]
        assert left.pop("settings_sha256") != right.pop("settings_sha256")
        assert (left["color_management"].pop("icc_profile_path_auxiliary")
                != right["color_management"].pop("icc_profile_path_auxiliary"))
        assert left == right
    return result


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 4:
        raise SystemExit("contrastar.py ANTES ACTUAL PYTHON")
    print(json.dumps(compare(sys.argv[1:]), ensure_ascii=False, indent=2))
