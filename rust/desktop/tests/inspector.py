"""Exercise the hidden Qt inspector against real native commands and Python Proof."""

from pathlib import Path
from datetime import datetime
import json
import os
import shutil
import subprocess
import tempfile

from verify import CLI, EXE, ROOT, TARGET, gui_env, load_recipe
from probraw.provenance.c2pa import build_render_settings
from probraw.provenance.probraw_proof import (
    ProbRawProofConfig, generate_ed25519_identity, sign_probraw_proof, verify_probraw_proof,
)


def check(directory: Path):
    image = directory / "A.tiff"
    second = directory / "B.TIFF"
    shutil.copyfile(ROOT / "rust/fixtures/images/ramp.tiff", image)
    shutil.copyfile(ROOT / "testdata/charts/synthetic_colorchecker.tiff", second)
    recipe = ROOT / "testdata/recipes/scientific_recipe.yml"
    proof = directory / "test.probraw.proof.json"
    key = directory / "temporary.pem"
    generate_ed25519_identity(private_key_path=key)
    settings = build_render_settings(recipe=load_recipe(recipe), profile_path=None,
                                     color_management_mode="camera_rgb")
    sign_probraw_proof(output_tiff=image, source_raw=second, recipe=load_recipe(recipe),
                       profile_path=None, color_management_mode="camera_rgb",
                       render_settings=settings, config=ProbRawProofConfig(private_key_path=key),
                       proof_path=proof)
    inputs = {p: p.read_bytes() for p in directory.iterdir() if p.is_file()}
    env = gui_env(directory)
    options = dict(cwd=directory, env=env, capture_output=True, timeout=180,
                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    result = subprocess.run([EXE, "--check-inspector-offscreen", image, recipe, directory], **options)
    if result.returncode:
        raise RuntimeError((result.returncode, result.stderr))
    assert all(p.read_bytes() == data for p, data in inputs.items())
    assert {p.stem for p in directory.iterdir() if p.is_file() and p not in inputs} == {
        "metadata", "proof", "mismatch", "display", "color"
    }
    for name, path, status in [("proof", image, "ok"), ("mismatch", second, "failed")]:
        expected = verify_probraw_proof(proof, output_tiff=path)
        assert expected["status"] == status
        report = (directory / f"{name}.json").read_bytes()
        assert report == json.dumps(expected, ensure_ascii=False, indent=2).encode("utf-8"), name
    for name, arguments in [
        ("metadata", ["metadata", image, "--no-c2pa"]),
        ("display", ["check-display-profile"]),
        ("color", ["check-color-environment"]),
    ]:
        if name == "metadata" and os.name == "nt":
            # NTFS updates the last access time on this temporary copy when
            # Qt and the checks above open it. Reproduce the first read's
            # input timestamp for the independent CLI invocation. Preserve
            # mtime and both actual reports, including every ExifTool tag.
            saved = json.loads((directory / "metadata.json").read_bytes())
            access = saved["exif_gps"]["all"]["File:FileAccessDate"]
            stamp = datetime.strptime(access, "%Y:%m:%d %H:%M:%S%z")
            os.utime(image, ns=(int(stamp.timestamp()) * 10**9, image.stat().st_mtime_ns))
        cli = subprocess.run([CLI, *arguments], check=True, **options)
        report = (directory / f"{name}.json").read_bytes()
        assert report == cli.stdout.replace(b"\r\n", b"\n").rstrip(b"\n"), name
    print("Inspector: 5 reports matched, including valid and mismatched TIFF, navigation and read-only inputs")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(dir=TARGET) as temp:
        check(Path(temp))
