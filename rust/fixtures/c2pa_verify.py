"""Compare native verify-c2pa with the original CLI without network or stored keys."""
from contextlib import chdir, redirect_stderr, redirect_stdout
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from io import StringIO
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import warnings

from PIL import Image
from probraw.cli import main
from probraw.provenance import c2pa as original

FLAGS = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0


def compare(*args):
    command = ["verify-c2pa", *args]
    with redirect_stdout(StringIO(newline=None)) as out, redirect_stderr(StringIO(newline=None)) as err:
        code = main(command)
    expected = (code, *(s.getvalue().replace("\n", os.linesep).encode() for s in (out, err)))
    result = subprocess.run([NATIVE, *command], capture_output=True, timeout=30, creationflags=FLAGS,
                            env=dict(os.environ, PROBRAW_NATIVE_ONLY="1"))
    for name, a, b in zip(("exit", "stdout", "stderr"), expected,
                           (result.returncode, result.stdout, result.stderr)):
        if a != b:
            if isinstance(a, bytes):
                pos = next((i for i, pair in enumerate(zip(a, b)) if pair[0] != pair[1]), min(len(a), len(b)))
                a, b = (s[max(0, pos-40):pos+100] for s in (a, b))
            raise AssertionError((command, name, a, b))
    print("ok", code, *args)
    return json.loads(out.getvalue()) if out.getvalue() else None


def signer(sdk):
    """Ephemeral RSA test chain. The only operation on the private key is sign()."""
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import padding, rsa
    from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID

    root = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    now = datetime.now(timezone.utc)

    def name(text):
        return x509.Name([x509.NameAttribute(NameOID.ORGANIZATION_NAME, "Offline fixtures"),
                          x509.NameAttribute(NameOID.COMMON_NAME, text)])

    def certificate(ca):
        public = (root if ca else key).public_key()
        cert = (x509.CertificateBuilder().subject_name(name("Temporary root" if ca else "Synthetic"))
                .issuer_name(name("Temporary root")).public_key(public).serial_number(x509.random_serial_number())
                .not_valid_before(now - timedelta(days=1)).not_valid_after(now + timedelta(days=2))
                .add_extension(x509.BasicConstraints(ca=ca, path_length=None), critical=True)
                .add_extension(x509.KeyUsage(True, False, False, False, False, ca, ca, False, False), critical=True)
                .add_extension(x509.SubjectKeyIdentifier.from_public_key(public), critical=False))
        if not ca:
            cert = (cert.add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.EMAIL_PROTECTION]), critical=False)
                    .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(root.public_key()), critical=False))
        return cert.sign(root, hashes.SHA256()).public_bytes(serialization.Encoding.PEM).decode("ascii")

    def sign(payload):
        return key.sign(payload, padding.PSS(mgf=padding.MGF1(hashes.SHA256()), salt_length=32), hashes.SHA256())

    return sdk.Signer.from_callback(sign, sdk.C2paSigningAlg.PS256, certificate(False) + certificate(True), tsa_url=None)


def verify():
    raw = "source.raw"
    compare("absent.tif", "--raw", raw)
    Path("unsigned.tiff").write_bytes(bytes(512))
    compare("unsigned.tiff", "--raw", raw)
    Path(raw).write_bytes(b"ProbRAW synthetic source, not a camera file")
    try:
        import c2pa as sdk
    except ImportError:
        print("SDK unavailable. Verified both path errors only.")
        return
    if sdk.sdk_version() not in ("0.80.0","0.92.4"):
        raise RuntimeError("This test requires c2pa-python with SDK 0.80.0 or 0.92.4")
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DeprecationWarning)
        if hasattr(sdk,"load_settings"):
            sdk.load_settings({"verify": {"remote_manifest_fetch": False, "ocsp_fetch": False}})
    compare("unsigned.tiff", "--raw", raw)
    for ext in ("tiff", "tif", "jpg", "png"):
        file = f"source.{ext}"
        Image.new("RGB", (13, 9), (30, 60, 75)).save(file)
        compare(file, "--raw", raw)

    raw_hash = sha256(Path(raw).read_bytes()).hexdigest()
    params = {"gain": 1.0, "ev": 1e-7, "title": "Lámpara"}
    link = {"schema": original.RAW_LINK_ASSERTION_LABEL,
            "raw_identity": {"sha256": raw_hash},
            "render_settings": dict(params, settings_sha256=original._json_sha256(params))}
    definition = {"title": "offline", "format": "image/tiff",
                  "claim_generator_info": [{"name": "offline fixture", "version": "1.0"}],
                  "assertions": [{"label": original.RAW_LINK_ASSERTION_LABEL, "data": link}]}
    # A real but structurally incomplete manifest must fail, even with a matching RAW.
    try:
        with sdk.Context() as context, signer(sdk) as local, sdk.Builder(json.dumps(definition), context) as builder:
            builder.sign_file("source.tiff", "incomplete.tiff", local)
    except sdk.C2paError.Verify as error:
        # The newer SDK rejects the incomplete manifest before writing its TIFF.
        if sdk.sdk_version() != "0.92.4" or "assertion.action.malformed" not in str(error):
            raise
        print("SDK rejected incomplete actions before export")
    else:
        incomplete = compare("incomplete.tiff", "--raw", raw)
        assert "assertion.action.malformed" in incomplete["c2pa_trust_status"]["fatal_codes"]
    signed, report = "signed.tiff", "external.json"
    link["probraw"] = dict(recipe_sha256="0" * 64, icc_profile_sha256=None, output_space="sRGB",
                            color_management_mode="camera", demosaicing_algorithm="linear",
                            render_settings_sha256=link["render_settings"]["settings_sha256"])
    definition = original.build_c2pa_manifest(output_tiff=Path(signed), raw_link_assertion=link)
    with sdk.Context() as context, signer(sdk) as local, sdk.Builder(json.dumps(definition), context) as builder:
        builder.sign_file("source.tiff", signed, local)
    compare(signed, "--raw", raw)
    argv = [signed, "--raw", raw, "--manifest", report]
    compare(*argv)
    for invalid in ("{", "abc", "null", "[]", "{}", '{"entries": []}'):
        Path(report).write_text(invalid, encoding="utf-8")
        compare(*argv)
    data = Path(signed).read_bytes()
    entry = dict(output_tiff="./" + signed, source_sha256=raw_hash, output_sha256=sha256(data).hexdigest())
    for entries in ([dict(entry, output_sha256="wrong")], [dict(entry, output_tiff="unknown")],
                    [dict(entry, output_tiff="unknown", output_sha256="wrong"), entry]):
        Path(report).write_text(json.dumps(dict(entries=entries)), encoding="utf-8")
        checked = compare(*argv)
    assert checked["status"] == "ok" and checked["raw_matches_c2pa_assertion"] and checked["render_settings_hash"]["ok"]
    compare("--m=" + report, "--r=" + raw, signed)
    altered = data.replace(b"c2pa.created", b"x2pa.created", 1)
    assert altered != data
    Path("altered.tiff").write_bytes(altered)
    tampered = compare("altered.tiff", "--raw", raw, "--manifest", report)
    assert tampered is None or tampered["status"] == "failed"
    Path(raw).write_bytes(b"altered")
    assert compare(*argv)["status"] == "failed"
    Path(signed).write_bytes(data[:128])
    compare(*argv)


if __name__ == "__main__":
    NATIVE = Path(sys.argv[1]).resolve(strict=True)
    with TemporaryDirectory(prefix="probraw-c2pa-") as temp, chdir(temp):
        verify()

