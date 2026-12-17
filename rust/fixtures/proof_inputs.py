"""Generate synthetic ProbRAW Proof fixtures. No private material is written."""
from base64 import b64encode
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

from probraw.provenance import probraw_proof as proof

DEST = Path(__file__).resolve().parents[1] / "proof-rs" / ".rust-anything" / "inputs"


def digest(data):
    return sha256(data).hexdigest()


def fixtures(folder, key):
    folder.mkdir(parents=True, exist_ok=True)
    public = key.public_key()
    pem = public.public_bytes(Encoding.PEM, PublicFormat.SubjectPublicKeyInfo)
    fingerprint = digest(public.public_bytes(Encoding.DER, PublicFormat.SubjectPublicKeyInfo))
    (folder / "test.pub").write_bytes(pem)
    (folder / "other.pub").write_bytes(Ed25519PrivateKey.generate().public_key().public_bytes(
        Encoding.PEM, PublicFormat.SubjectPublicKeyInfo))
    (folder / "raw.nef").write_bytes(b"synthetic RAW")
    (folder / "out.tif").write_bytes(b"synthetic TIFF")
    variants = ("ok", "tampered", "bad-hash", "bad-key", "short", "wrong-settings",
                "missing-settings", "missing-embedded", "missing-hash", "missing-signature",
                "no-subject", "legacy", "no-value", "spaces")
    for variant in variants:
        settings = {"z": [1e-5, 1e-9, 1e18, True, None, -0.0, {"a": " \"\u000f"}],
                    "á": 0.56, "é": "😀"}
        settings["settings_sha256"] = digest(proof._canonical_json(settings))
        data = {
            "schema": "org.probatia.iccraw.proof.v1" if variant == "legacy" else proof.PROOF_SCHEMA,
            "subject": {"source_raw": {"sha256": digest(b"synthetic RAW")},
                        "output_tiff": {"sha256": digest(b"synthetic TIFF")}},
            "process": {"render_settings": settings, "render_settings_sha256": settings["settings_sha256"]},
            "signer": {"name": "España 📷", "public_key_pem": pem.decode(),
                       "public_key_sha256": fingerprint},
        }
        if variant == "missing-settings":
            data.pop("process")
        if variant == "missing-hash":
            data["process"].pop("render_settings_sha256")
        if variant == "wrong-settings":
            settings["z"].append("different")
        if variant == "bad-key":
            data["signer"]["public_key_sha256"] = "wrong"
        if variant == "missing-embedded":
            data["signer"].pop("public_key_pem")
        if variant == "no-subject":
            data.pop("subject")
        signed = proof._canonical_json(data)
        value = b64encode(key.sign(signed)).decode()
        if variant == "tampered":
            data["signer"]["name"] += "!"
        if variant != "missing-signature":
            data["signature"] = {
                "algorithm": proof.PROOF_ALGORITHM, "canonicalization": proof.PROOF_CANONICALIZATION,
                "signed_payload_sha256": "wrong" if variant == "bad-hash" else digest(signed),
                "value": "AAAA" if variant == "short" else value,
            }
            if variant == "no-value":
                data["signature"].pop("value")
            if variant == "spaces":
                data["signature"]["value"] = value[:10] + "\n " + value[10:]
        (folder / f"{variant}.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return variants


def inputs():
    variants = fixtures(DEST, Ed25519PrivateKey.generate())

    def path(name):
        return {"$path": str(DEST / name)}

    for name in ("a.tif", "image.2026.tiff", "sin extensión", ".hidden", "b.tif", "ñ/archivo", "c.tif"):
        for fn in ("default_proof_sidecar_path", "existing_proof_sidecar_path"):
            yield {"fn": fn, "args": [path(name)]}
    for label in ("iccraw", "nexoraw", "probraw"):
        for name in ("b.tif", "c.tif", "a.tif")[:("probraw", "nexoraw", "iccraw").index(label) + 1]:
            (DEST / f"{name}.{label}.proof.json").write_text("{}", encoding="utf-8")
    for variant, tiff, raw, public in product(
            variants, (None, "out.tif", "absent", "raw.nef"),
            (None, "raw.nef", "absent"), (None, "test.pub", "other.pub")):
        options = {"output_tiff": tiff, "source_raw": raw, "public_key_path": public}
        yield {"fn": "verify_probraw_proof", "args": [path(variant + ".json")],
               "kwargs": {k: path(v) for k, v in options.items() if v}}
    yield {"fn": "verify_probraw_proof", "args": [path("missing.json")]}
    yield {"fn": "verify_probraw_proof", "args": [path("ok.json")],
           "kwargs": {"public_key_path": path("missing.pub")}}


if __name__ == "__main__":
    cases = list(inputs())
    (DEST / "proof.jsonl").write_text("".join(json.dumps(c) + "\n" for c in cases), encoding="utf-8")

