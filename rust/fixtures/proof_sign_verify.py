"""Compare the signed export, including its file bytes and original Python verifier."""
from contextlib import chdir
from dataclasses import asdict
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from probraw.core.models import Recipe
from probraw.provenance import probraw_proof as proof
from probraw.provenance.c2pa import build_render_settings


ROOT = Path(__file__).resolve().parents[1]
TARGET = Path(os.getenv("CARGO_TARGET_DIR", ROOT / "proof-rs" / "target"))
EXAMPLE = (TARGET / "debug/examples" / ("sign.exe" if os.name == "nt" else "sign")).resolve()
NOW = datetime(2024, 7, 5, 17, 34, 12, tzinfo=timezone.utc)


class Clock:
    @staticmethod
    def now(tz):
        return NOW.astimezone(tz)


def native(data):
    # Pass a throwaway phrase by pipe. Never put credentials in argv or a case file.
    return subprocess.run(
        [EXAMPLE], input=json.dumps(data).encode(), capture_output=True, timeout=30,
        creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
    )


def compare(i, mode, suffix, password, reference_only):
    source, output = Path(f"ñ-fuente.{suffix}"), Path("prueba/salida.tif")
    source.write_bytes(f"synthetic image {i}".encode())
    output.parent.mkdir(exist_ok=True)
    output.write_bytes(f"synthetic TIFF {i}".encode())
    profile = None if mode == "no_profile" else Path("perfil D50.icc")
    if profile and mode != "other":
        profile.write_bytes(b"synthetic ICC")
    private, public = Path("private.pem"), Path("test.pub")
    identity = proof.generate_ed25519_identity(private_key_path=private, public_key_path=public,
                                               passphrase=password)
    recipe = Recipe(output_space="srgb", chart_reference="á 📷\u007f", exposure_compensation=1e-7)
    settings_input = {
        "detail_adjustments": {"sharpen": 0.12, "nr": -0.0},
        "render_adjustments": {"label": "Café", "levels": [None, True, 0.00001]},
        "context": {"tiff_compression": "none", "session": r"C:\tmp\sesión",
                    "array": [{"ñ": [42], "a": False}]},
    }
    if i == 0:
        settings_input = {}
    settings = build_render_settings(recipe=recipe, profile_path=profile,
                                     color_management_mode=mode, **settings_input)
    metadata = dict(camera_model="Cámara", lens_model=None, iso=160, exposure_time_seconds=1e-5,
                    capture_datetime=None, dimensions=[20, 22], cfa_pattern="GRBG")
    config = proof.ProbRawProofConfig(private, public if i % 2 else None, password,
                                      "Prueba 📷", "firmante:1" if i % 2 else None)
    c2pa = ({"status": "signed", "embedded": True} if i % 3 == 1 else
            {"status": "local_c2pa_failed", "embedded": False, "error": "desactivado"} if i % 3 else None)
    custom_path = Path("carpeta/firma.json") if i % 2 else None
    with (patch.object(proof, "raw_info", return_value=SimpleNamespace(**metadata)),
          patch.object(proof, "datetime", Clock)):
        expected = proof.sign_probraw_proof(
            output_tiff=output, source_raw=source, recipe=recipe, profile_path=profile,
            color_management_mode=mode, render_settings=settings, config=config,
            proof_path=custom_path, c2pa_embedded=bool(c2pa and c2pa["embedded"]), c2pa_status=c2pa,
        )
    path = Path(expected.proof_path)
    original = path.read_bytes()
    assert expected.signer_public_key_sha256 == identity["public_key_sha256"]
    assert proof.verify_probraw_proof(path, output_tiff=output, source_raw=source,
                                      public_key_path=public)["status"] == "ok"
    if reference_only:
        return
    path.unlink()
    request = dict(output_tiff=str(output), source_raw=str(source), recipe=asdict(recipe),
                   profile_path=str(profile) if profile else None, color_management_mode=mode,
                   raw_metadata=metadata, proof_path=str(custom_path) if custom_path else None,
                   public_key=str(config.public_key_path) if config.public_key_path else None,
                   private_key=str(private), passphrase=password, signer_name=config.signer_name,
                   signer_id=config.signer_id, software_version=proof.__version__,
                   generated_at_utc=NOW.isoformat().replace("+00:00", "Z"),
                   c2pa_status=c2pa, **settings_input)
    if password:
        rejected = native({**request, "passphrase": secrets.token_hex()})
        assert rejected.returncode != 0 and not path.exists()
    # Sign the staged image while retaining its final logical path in the payload.
    if i % 2:
        staged = Path("temporary-stage.tif")
        output.rename(staged)
        request["staged_tiff"] = str(staged)
    result = native(request)
    if i % 2:
        staged.rename(output)
    assert result.returncode == 0 and result.stderr == b"", (mode, result.returncode)
    assert path.read_bytes() == original, f"Different signed bytes for {mode}"
    actual = json.loads(result.stdout)
    assert actual["result"] == asdict(expected), mode
    assert actual["settings"] == settings, mode
    assert proof.verify_probraw_proof(path, output_tiff=output, source_raw=source,
                                      public_key_path=public)["status"] == "ok"
    source.write_bytes(source.read_bytes() + b"!")
    assert proof.verify_probraw_proof(path, output_tiff=output, source_raw=source,
                                      public_key_path=public)["status"] == "failed"


if __name__ == "__main__":
    reference_only = "--reference-only" in sys.argv
    modes = ("no_profile", "camera_rgb_with_input_icc", "assigned_srgb", "standard_srgb",
             "converted_srgb", "other")
    extensions = ("NEF", "DNG", "CR2", "CR3", "ARW", "TIF", "ORF", "RAF", "RW2", "PEF", "png", "jpg")
    for i, suffix in enumerate(extensions):
        with TemporaryDirectory(prefix="probraw-firma-") as temp, chdir(temp):
            compare(i, modes[i % len(modes)], suffix,
                    ("ñ" + secrets.token_hex(14)) if i >= 6 else None, reference_only)
    print(f"{len(extensions)} synthetic signed exports, " +
          ("Python reference" if reference_only else "matching bytes and Python verification"))

