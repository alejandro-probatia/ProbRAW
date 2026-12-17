"""Strict differential export with disposable identities and a loopback TSA.
Run from the project root using the reference virtual environment.
"""

from contextlib import chdir, nullcontext
from datetime import datetime, timedelta, timezone
import argparse
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization as ser
from cryptography.hazmat.primitives.asymmetric import ec, rsa, ed25519
from cryptography.x509.oid import NameOID, ExtendedKeyUsageOID

from credential_checks import (
    check,
    ALGORITHMS as ALGS,
    LOCAL,
    PROOF_OK,
    PROOF_ERRORS,
    C2PA_OK,
    C2PA_ERRORS,
)

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "signing"))
import compare as c


def material(folder, alg, secret=None, legacy=False):
    key = {
        "es256": lambda: ec.generate_private_key(ec.SECP256R1()),
        "es384": lambda: ec.generate_private_key(ec.SECP384R1()),
        "es512": lambda: ec.generate_private_key(ec.SECP521R1()),
        "ed25519": ed25519.Ed25519PrivateKey.generate,
    }.get(alg, lambda: rsa.generate_private_key(public_exponent=65537, key_size=2048))()
    root = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    def name(subject):
        return x509.Name(
            [
                x509.NameAttribute(NameOID.ORGANIZATION_NAME, "ProbRAW test only"),
                x509.NameAttribute(NameOID.COMMON_NAME, subject),
            ]
        )

    now = datetime.now(timezone.utc)

    def issue(subject, ca):
        cert = (
            x509.CertificateBuilder()
            .subject_name(name("Test Root" if ca else "Test Signer"))
            .issuer_name(name("Test Root"))
            .serial_number(x509.random_serial_number())
            .public_key(subject.public_key())
            .not_valid_before(now - timedelta(hours=6))
            .not_valid_after(now + timedelta(days=2 if ca else 1))
            .add_extension(
                x509.BasicConstraints(ca=ca, path_length=None), critical=True
            )
            .add_extension(
                x509.KeyUsage(True, False, False, False, False, ca, ca, False, False),
                critical=True,
            )
            .add_extension(
                x509.SubjectKeyIdentifier.from_public_key(subject.public_key()),
                critical=False,
            )
        )
        if not ca:
            cert = cert.add_extension(
                x509.ExtendedKeyUsage([ExtendedKeyUsageOID.EMAIL_PROTECTION]),
                critical=False,
            ).add_extension(
                x509.AuthorityKeyIdentifier.from_issuer_public_key(root.public_key()),
                critical=False,
            )
        return cert.sign(root, hashes.SHA256()).public_bytes(ser.Encoding.PEM)

    (folder / "chain.pem").write_bytes(issue(key, False) + issue(root, True))
    (folder / "signer.pem").write_bytes(
        key.private_bytes(
            ser.Encoding.PEM,
            ser.PrivateFormat.TraditionalOpenSSL if legacy else ser.PrivateFormat.PKCS8,
            ser.NoEncryption()
            if not secret
            else ser.BestAvailableEncryption(secret.encode()),
        )
    )


def c2pa_fixture(label, work, env, url):
    assert url.startswith("http://127.0.0.1:")
    args = c.setup("configured", work, env, url)

    def opt(key, val):
        args[args.index(key) + 1] = val

    kind = {"ec_for_rsa": "es384", "wrong_curve": "es256"}.get(
        label, label if label in ALGS else "ps256"
    )
    password = (
        os.urandom(18).hex() if label in ("legacy_secret", "no_password") else None
    )
    material(work, kind, password, label == "legacy_secret")
    opt("--c2pa-cert", "chain.pem")
    opt("--c2pa-key", "signer.pem")
    opt(
        "--c2pa-alg",
        {
            "rsa_for_ec": "es256",
            "ec_for_rsa": "ps256",
            "wrong_curve": "es384",
            "empty_alg": "",
        }.get(label, ALGS[kind]),
    )
    if label == "bad_cert":
        (work / "chain.pem").write_bytes(b"bad PEM\n")
    if label == "invalid_utf8":
        (work / "signer.pem").write_bytes(b"\xff\x01broken")
    if label == "bad_manifest":
        (work / "qa1.json").write_bytes(b"{broken")
    if label == "missing_manifest":
        (work / "qa1.json").rename(work / "aside.json")
    if label == "cert_dir":
        opt("--c2pa-cert", "targets")
    if label == "key_dir":
        opt("--c2pa-key", "targets")
    if label == "empty_certificate":
        opt("--c2pa-cert", "")
    if label == "empty_key":
        opt("--c2pa-key", "")
    if label == "no_url":
        opt("--c2pa-timestamp-url", "")
    if label == "legacy_secret":
        for key in ["--c2pa-key", "--c2pa-cert", "--c2pa-alg"]:
            i = args.index(key)
            del args[i : i + 2]
        env.update(
            PROBRAW_C2PA_CERT="chain.pem",
            PROBRAW_C2PA_KEY="signer.pem",
            PROBRAW_C2PA_TIMESTAMP_URL=url + "/stamp",
            PROBRAW_C2PA_KEY_PASSPHRASE=password[::-1],
        )
        args.append("--c2pa-sign")
    return args


def proof_fixture(name, work, home, env):
    c.paths.prepare(work)
    args = next(x.copy() for t, x, _ in c.paths.plan(False) if t == "generic")

    def option(key, path):
        args[args.index(key) + 1] = str(path)

    def drop(key):
        i = args.index(key)
        del args[i : i + 2]

    if name in LOCAL or name in ("env", "legacy", "empty_private"):
        if name == "empty_private":
            option("--proof-key", "")
        else:
            drop("--proof-key")
        drop("--proof-public-key")
        local = home / "proof"
        local.mkdir(parents=True)
        secret = local / "probraw-proof-private.pem"
        pub = local / "probraw-proof-public.pem"
        if name != "public_only":
            shutil.copyfile(work / "key.pem", secret)
        if name != "private_only":
            shutil.copyfile(work / "public.pem", pub)
        if name == "local_bad_private":
            secret.write_bytes(b"not PEM")
        if name == "local_bad_public":
            pub.write_bytes(b"not PEM")
        if name == "wrong_local_type":
            pub.write_bytes(
                rsa.generate_private_key(public_exponent=65537, key_size=2048)
                .public_key()
                .public_bytes(ser.Encoding.PEM, ser.PublicFormat.SubjectPublicKeyInfo)
            )
        if name in ("env", "legacy"):
            prefix = "PROBRAW_" if name == "env" else "NEXORAW_"
            for k, v in {
                "KEY": "key.pem",
                "PUBLIC_KEY": "public.pem",
                "SIGNER_NAME": "Probador Ñ",
                "SIGNER_ID": "Analista/1",
            }.items():
                env[prefix + "PROOF_" + k] = v
    if name == "missing_key":
        option("--proof-key", "otro.pem")
    if name == "missing_public":
        option("--proof-public-key", "otro.pem")
    if name == "directory":
        option("--proof-key", "targets")
    if name == "public_directory":
        option("--proof-public-key", "targets")
    if name == "different_public":
        c.proof.generate_ed25519_identity(
            private_key_path=work / "other.pem", public_key_path=work / "other.pub.pem"
        )
        option("--proof-public-key", "other.pub.pem")
    if name == "not_pem":
        (work / "key.pem").write_bytes(b"not PEM")
    if name == "invalid_utf8":
        (work / "key.pem").write_bytes(b"\xff\x01broken")
    if name in ("rsa", "rsa_public"):
        rsa_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        if name == "rsa":
            (work / "key.pem").write_bytes(
                rsa_key.private_bytes(
                    ser.Encoding.PEM, ser.PrivateFormat.PKCS8, ser.NoEncryption()
                )
            )
        else:
            (work / "public.pem").write_bytes(
                rsa_key.public_key().public_bytes(
                    ser.Encoding.PEM, ser.PublicFormat.SubjectPublicKeyInfo
                )
            )
    if name.startswith("password_"):
        token = os.urandom(18).hex()
        if name != "password_plain":
            key = ser.load_pem_private_key(
                (work / "key.pem").read_bytes(), password=None
            )
            (work / "key.pem").write_bytes(
                key.private_bytes(
                    ser.Encoding.PEM,
                    ser.PrivateFormat.PKCS8,
                    ser.BestAvailableEncryption(token.encode()),
                )
            )
        if name != "password_missing":
            # Use environment for all secret material.
            drop("--proof-key")
            drop("--proof-public-key")
            env.update(
                PROBRAW_PROOF_KEY="key.pem",
                PROBRAW_PROOF_PUBLIC_KEY="public.pem",
                PROBRAW_PROOF_KEY_PASSPHRASE=token[::-1]
                if name == "password_bad"
                else token,
            )
    if name == "empty_public":
        option("--proof-public-key", "")
    for item, k in (
        ("empty_name", "--proof-signer-name"),
        ("empty_id", "--proof-signer-id"),
        ("empty_pass", "--proof-key-passphrase"),
        ("empty_session", "--session-id"),
    ):
        if name == item:
            args.extend([k, ""])
    assert "--no-c2pa" in args
    return args


# A disposable Python process with the single time field set to the observed
# Rust Proof instant. Keep independent runs and differences separately.
CLOCK = """
from probraw.provenance import probraw_proof
from probraw.cli import main
from datetime import datetime
import sys
class Clock:
    @staticmethod
    def now(tz):
        return datetime.fromisoformat(sys.argv[1]).astimezone(tz)
probraw_proof.datetime=Clock
raise SystemExit(main(sys.argv[2:]))
"""


def trial(name, case, cli, server):
    work = case / "image"
    work.mkdir()
    env = c.settings(case)
    home = Path(env["PROBRAW_HOME"])
    if server:
        env.update(NO_PROXY="127.0.0.1,localhost", no_proxy="127.0.0.1,localhost")
        args = c2pa_fixture(name, work, env, server.url)
    else:
        args = proof_fixture(name, work, home, env)
        kept = c.paths.snapshot(home)
        shutil.copytree(work, case / "control")
    trace = case / "calls"
    guard = dict(env, PROBRAW_NATIVE_ONLY="1", RUST_ANYTHING_FALLBACK_LOG=str(trace))
    before = c.paths.snapshot(work)
    shutil.copytree(work, case / "copy")
    outcome = {}
    checks = {}
    for system, command, runenv in [
        ("rust", [cli], guard),
        ("python", [sys.executable, "-m", "probraw"], env),
    ]:
        stamps = server.stamps if server else 0
        started = c.now().replace(microsecond=0)
        run = c.execute([*command, *args], work, runenv)
        ended = c.now()
        entry = c.record(run, work, before)
        if server:
            entry["stamps"] = server.stamps - stamps
        outcome[system] = entry
        if run.returncode:
            entry["error"] = (
                run.stderr.decode("utf8", "replace")
                .strip()
                .splitlines()[-1]
                .replace(str(home), "$HOME")[: 220 if server else 260]
                if run.stderr
                else ""
            )
        else:
            manifest = json.loads(run.stdout)
            assert manifest == json.loads(
                (work / "render/batch_manifest.json").read_bytes()
            )
            item = manifest["entries"][0]
            with chdir(work):
                if server:
                    entry["tested"] = c.check_signed(
                        "configured", item, cli, guard, (started, ended), False
                    )
                else:
                    checks[system] = c.verify(
                        cli,
                        guard,
                        [
                            "verify-proof",
                            item["proof_path"],
                            "--tiff",
                            item["output_tiff"],
                            "--raw",
                            item["source_raw"],
                        ],
                        2 if name == "different_public" else 0,
                    )
                    if system == "rust":
                        instant = json.loads(Path(item["proof_path"]).read_bytes())[
                            "generated_at_utc"
                        ]
        if not server:
            assert c.paths.snapshot(home) == kept
        assert before.items() <= c.paths.snapshot(work).items()
        c.wait_for_close(work, case / system)
        if system == "rust":
            c.wait_for_close(case / "copy", work)
    assert not trace.read_bytes()
    outcome["originals_unchanged"] = True
    if not server:
        outcome["identity_unchanged"] = True
    outcome["delegations"] = 0
    a, b = outcome["python"], outcome["rust"]
    diff = {
        k: [] for k in ("exit", "stdout", "stderr", "stamps") if a.get(k) != b.get(k)
    }
    for f in a["outputs"].keys() | b["outputs"].keys():
        if a["outputs"].get(f) == b["outputs"].get(f):
            continue
        diff[f] = []
        if f.endswith(".json") and all(f in v["outputs"] for v in (a, b)):
            diff[f] = c.paths.changed_fields(
                *[json.loads((case / k / f).read_bytes()) for k in ("python", "rust")]
            ) or [".serialization"]
    outcome["differences"] = dict(sorted(diff.items()))
    if not server and a["exit"] == b["exit"] == 0:
        outcome["verification"] = checks
        c.wait_for_close(case / "control", work)
        result = c.execute([sys.executable, "-c", CLOCK, instant, *args], work, env)
        ref = c.record(result, work, before)
        assert c.paths.snapshot(home) == kept
        outcome["same_instant"] = ref
        outcome["same_instant_identical"] = ref == b

    return outcome


def main(folder, signed, subset):
    folder.mkdir(parents=True, exist_ok=False)
    cli, _, data = c.identity()
    data["tests"] = {}
    names = C2PA_OK | C2PA_ERRORS if signed else PROOF_OK | PROOF_ERRORS
    output = folder / ("variants.json" if signed else "proof.json")
    with c.authority(folder) if signed else nullcontext() as server:
        for name in subset or sorted(names):
            assert name in names and name not in data["tests"]
            with tempfile.TemporaryDirectory(dir=folder) as temp:
                row = trial(name, Path(temp), cli, server)
                data["tests"][name] = row
                output.write_text(
                    json.dumps(data, indent=2, ensure_ascii=False) + "\n",
                    encoding="utf-8",
                    newline="\n",
                )
                print(
                    name,
                    row["python"]["exit"],
                    row["rust"]["exit"],
                    list(row["differences"]),
                    flush=True,
                )
                check(name, row, signed)
    assert c.sha(cli) == data["cli_sha256"]
    return int(any(v["differences"] for v in data["tests"].values()))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Sin -O")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("suite", choices=["proof", "c2pa"])
    p.add_argument("--only", nargs="+")
    opts = p.parse_args()
    raise SystemExit(main(opts.folder.resolve(), opts.suite == "c2pa", opts.only))
