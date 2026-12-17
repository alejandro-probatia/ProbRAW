"""Check the native Proof CLI with short-lived identities in temporary directories."""
from base64 import b64decode
from contextlib import chdir, redirect_stderr, redirect_stdout
from hashlib import sha256
from io import StringIO
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import (
    load_pem_private_key, load_pem_public_key, Encoding, PublicFormat,
)

from probraw.cli import main
from probraw.core.models import Recipe
from probraw.provenance import probraw_proof as proof
from probraw.provenance.c2pa import build_render_settings
from proof_inputs import fixtures

HERE = Path(__file__).resolve().parent
TARGET = Path(os.getenv("CARGO_TARGET_DIR", HERE.parent / "proof-rs" / "target"))
EXAMPLE = (TARGET / "debug/examples" / ("proof.exe" if os.name == "nt" else "proof")).resolve()


def native(*args):
    result = subprocess.run(
        [EXAMPLE, *args], capture_output=True, timeout=30,
        creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
    )
    return result.returncode, result.stdout, result.stderr


def channels(body):
    return body.replace("\n", os.linesep).encode()


def check(*args):
    with redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err:
        code = main(list(args))
    observed = native(*args)
    expected = code, channels(out.getvalue()), channels(err.getvalue())
    if observed != expected:
        for field, a, b in zip(("exit", "stdout", "stderr"), expected, observed, strict=True):
            if a != b:
                raise AssertionError(f"{args[0]} {args[1]} {field}: {str(a)[:180]} vs {str(b)[:180]}")
    return code


def identity(passphrase, overwrite):
    private, public = Path("prueba ñ/id.secret.pem"), Path("prueba ñ/id.secret.pub.pem")
    args = ["proof-keygen", "--private-key", private.as_posix()]
    if passphrase:
        args.extend(["--passphrase", passphrase, f"--public-key={public.as_posix()}"])
    if overwrite:
        args.append("--overwrite")
    code, out, err = native(*args)
    assert code == 0 and not err
    pem = private.read_bytes()
    assert b"\r" not in pem and pem.endswith(b"\n")
    if os.name != "nt":
        assert private.stat().st_mode & 0o777 == 0o600
    der = b64decode(b"".join(pem.splitlines()[1:-1]), validate=True)
    assert len(der) == (166 if passphrase else 48)
    if passphrase:
        # PBKDF2, salt of 16 bytes, 2048 iterations, HMAC-SHA256, AES-256-CBC.
        for item in ("06092a864886f70d01050c", "02020800", "06082a864886f70d0209",
                     "060960864801650304012a0410"):
            assert bytes.fromhex(item) in der
        try:
            load_pem_private_key(pem, b"deliberately incorrect")
        except ValueError:
            pass
        else:
            raise AssertionError("Incorrect password accepted")
    secret = load_pem_private_key(pem, passphrase.encode() if passphrase else None)
    key = load_pem_public_key(public.read_bytes())
    key.verify(secret.sign(b"challenge"), b"challenge")
    assert public.read_bytes() == key.public_bytes(Encoding.PEM, PublicFormat.SubjectPublicKeyInfo)
    fingerprint = sha256(key.public_bytes(Encoding.DER, PublicFormat.SubjectPublicKeyInfo)).hexdigest()
    expected = dict(private_key=str(private), public_key=str(public),
                    public_key_sha256=fingerprint, algorithm="Ed25519")
    assert out == channels(json.dumps(expected, indent=2) + "\n")
    assert check("proof-keygen", "--private-key", private.as_posix()) == 2
    assert private.read_bytes() == pem
    # A true original sidecar using the freshly generated native key. Avoid
    # invoking a metadata reader against our artificial RAW input.
    recipe = Recipe()
    metadata = SimpleNamespace(camera_model="Cámara", lens_model=None, iso=100,
                               exposure_time_seconds=1e-5, capture_datetime=None,
                               dimensions=[20, 20], cfa_pattern="RGGB")
    with patch.object(proof, "raw_info", return_value=metadata):
        result = proof.sign_probraw_proof(
            source_raw=Path("raw.nef"), output_tiff=Path("out.tif"), recipe=recipe,
            profile_path=None, color_management_mode="no_profile",
            render_settings=build_render_settings(recipe=recipe, profile_path=None,
                                                  color_management_mode="no_profile"),
            config=proof.ProbRawProofConfig(private, public, passphrase, signer_name="Firmante ñ"),
        )
    args = ("verify-proof", result.proof_path, "--tiff", "out.tif", "--raw=raw.nef")
    assert check(*args) == 0
    assert check(*args, "--public-key", public.as_posix()) == 0
    assert check(*args, "--public-key", "other.pub") == 2
    original = Path("out.tif").read_bytes()
    Path("out.tif").write_bytes(original + b"!")
    assert check(*args) == 2
    Path("out.tif").write_bytes(original)
    return fingerprint


def run(*, full_cli=False):
    variants = fixtures(Path("."), Ed25519PrivateKey.generate())
    signatures = {identity(None, False), identity("temporal ñ 🔑", True)}
    assert len(signatures) == 2
    checks = 0
    for line in (HERE / "cli.jsonl").read_text(encoding="utf-8").splitlines():
        case = json.loads(line)
        if case["args"][:1] == ["verify-proof"]:
            check(*case["args"])
            checks += 1
    for variant in variants:
        for flags in ([], ["--tiff", "out.tif", "--raw=raw.nef", "--public-key", "test.pub"],
                      ["--tiff", "raw.nef", "--raw", "absent"], ["--public-key=other.pub"]):
            check("verify-proof", f"{variant}.json", *flags)
            checks += 1
    for args in (
        ["verify-proof", "--public-key", "missing.pub", "ok.json"],
        ["verify-proof", "--", "-absent.json"],
        ["proof-keygen", "--private-key", "fresh.pem", "--public-key=test.pub"],
        ["proof-keygen", "--private-key", "fresh.pem", "--passphrase", "q" * 1024],
    ):
        assert check(*args) == 2
        checks += 1
    assert not Path("fresh.pem").exists()
    invalid = ["proof-keygen", "--private-key", "unused.pem", "--undefined"]
    if full_cli:
        # The packaged CLI, unlike the standalone unit, owns argparse errors.
        # Require the same diagnostic, both byte streams and the same exit code.
        with redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err:
            try:
                main(invalid)
            except SystemExit as exc:
                assert exc.code == 2
            else:
                raise AssertionError("The reference accepted an undefined option")
        assert native(*invalid) == (2, channels(out.getvalue()), channels(err.getvalue()))
        checks += 1
    else:
        assert native(*invalid)[0] == 125
    assert not Path("unused.pem").exists()
    print(f"{checks} matching CLI cases and two temporary key pairs verified including "
          "PKCS#8 parameters, wrong password, overwrite, original sidecar and TIFF tampering")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        EXAMPLE = Path(sys.argv[1]).resolve()
    with TemporaryDirectory(prefix="probraw-proof-") as temp, chdir(temp):
        run(full_cli=sys.argv[2:] == ["--cli"])

