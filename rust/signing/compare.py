"""Probe signed CLI exports and check both independent emitters and both verifiers.

Use an isolated RFC 3161 endpoint and fresh keys. Write only hashes, public field
names and test results to the summary. Keep the working directory private.
"""

import argparse
from contextlib import chdir, redirect_stdout, redirect_stderr
from datetime import datetime, timezone
from hashlib import sha256
from io import StringIO
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from unittest.mock import patch

import tifffile
from cryptography import x509
from cryptography.hazmat.primitives import serialization
from tsa import authority

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [
    str(ROOT / "src"),
    str(HERE.parent / "functional"),
    str(HERE.parent / "functional/closure"),
]
import paths
from battery import NEF, identity, settings, sha
from paths_checked import wait_for_close
from sensor import make_dng
from probraw.cli import main as oracle
from probraw.core.recipe import load_recipe
from probraw.provenance import c2pa, probraw_proof as proof

SIGNED = {
    "local",
    "session",
    "configured",
    "encrypted",
    "legacy",
    "parallel",
    "dng",
    "nef",
    "icc",
}
UNSIGNED = {"disabled", "unavailable", "empty_url"}
ERRORS = {
    "required",
    "incomplete",
    "missing_cert",
    "missing_key",
    "bad_key",
    "unsupported",
    "tsa_error",
    "wrong_secret",
}
SCENARIOS = sorted(SIGNED | UNSIGNED | ERRORS)


def now():
    return datetime.now(timezone.utc)


def execute(args, cwd, env):
    return subprocess.run(
        args,
        cwd=cwd,
        env=env,
        capture_output=True,
        timeout=180,
        check=False,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )


def setup(name, work, env, url):
    paths.prepare(work)
    args = next(args for tag, args, _ in paths.plan(False) if tag == "generic").copy()
    args.remove("--no-c2pa")
    # Set the test URL in both potential sources of configuration.
    endpoint = url + ("/offline" if name in {"unavailable", "tsa_error"} else "/stamp")
    args += ["--c2pa-timestamp-url", "" if name == "empty_url" else endpoint]
    if name == "disabled":
        args += ["--no-c2pa", "--c2pa-sign", "--c2pa-cert", "absent"]
    if name == "required":
        args += ["--c2pa-sign"]
    if name == "incomplete":
        args += ["--c2pa-key", "missing.pem"]
    if name in {"missing_cert", "missing_key", "bad_key", "unsupported"}:
        args += [
            "--c2pa-cert",
            "missing.pem" if name == "missing_cert" else "public.pem",
            "--c2pa-key",
            "missing.pem" if name == "missing_key" else "key.pem",
        ]
        if name == "unsupported":
            args += ["--c2pa-alg", "xyz"]
    if name == "session":
        args += [
            "--session-id",
            "Sesión 7/β",
            "--c2pa-technical-manifest",
            "qa1.json",
            "--c2pa-signer-name",
            "Cámara 7/β",
        ]
        for key in ("--proof-key", "--proof-public-key"):
            i = args.index(key)
            del args[i : i + 2]
    if name == "icc":
        args[args.index("srgb.json")] = "r.json"
        args += ["--profile", "standard.icc"]
    if name == "dng":
        make_dng(work / "targets/chart.dng")
    if name == "nef":
        shutil.copyfile(NEF, work / "targets/source.NEF")
    if name == "parallel":
        shutil.copyfile(work / "targets/a.tiff", work / "targets/b.tiff")
        args[args.index("--workers") + 1] = "2"
    if name in {"configured", "encrypted", "wrong_secret", "legacy", "tsa_error"}:
        info = c2pa.ensure_local_c2pa_identity(base_dir=work / "identity")
        cert = Path(info["cert_chain"]).relative_to(work)
        key = Path(info["private_key"]).relative_to(work)
        if name in {"configured", "tsa_error"}:
            args += [
                "--c2pa-cert",
                str(cert),
                "--c2pa-key",
                str(key),
                "--c2pa-alg",
                "ps-256",
                "--c2pa-technical-manifest",
                "qa1.json",
                "--session-id",
                "Sesión 7/β",
                "--c2pa-signer-name",
                "Cámara 7/β",
            ]
        else:
            prefix = "NEXORAW_" if name == "legacy" else "PROBRAW_"
            password = os.urandom(24).hex()
            data = serialization.load_pem_private_key(
                (work / key).read_bytes(), password=None
            )
            key = Path("identity/alternate.pem")
            (work / key).write_bytes(
                data.private_bytes(
                    serialization.Encoding.PEM,
                    serialization.PrivateFormat.TraditionalOpenSSL
                    if name == "legacy"
                    else serialization.PrivateFormat.PKCS8,
                    serialization.BestAvailableEncryption(password.encode()),
                )
            )
            for k, v in dict(
                C2PA_CERT=str(cert),
                C2PA_KEY=str(key),
                C2PA_KEY_PASSPHRASE=password
                if name != "wrong_secret"
                else password[::-1],
                C2PA_TIMESTAMP_URL=endpoint,
                C2PA_SIGNER_NAME="Cámara 7/β",
                C2PA_TECHNICAL_MANIFEST="qa1.json",
                SESSION_ID="Sesión 7/β",
            ).items():
                env[prefix + k] = v
            if name != "legacy":
                args += ["--c2pa-sign"]
    return args


def digest(data):
    return sha256(data).hexdigest()


def record(result, work, before):
    after = paths.snapshot(work)
    assert all(after.get(k) == v for k, v in before.items())
    return {
        "exit": result.returncode,
        "stdout": digest(result.stdout),
        "stderr": digest(result.stderr),
        "outputs": {k: v for k, v in after.items() if k not in before},
    }


def verify(cli, env, command, code):
    args = list(map(str, command))
    with redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err:
        py = oracle(args)
    rs = execute([cli, *args], Path.cwd(), env)
    expected = [s.getvalue().replace("\n", os.linesep).encode() for s in (out, err)]
    assert py == rs.returncode == code, (
        args[0],
        py,
        rs.returncode,
        code,
        rs.stderr[:150],
    )
    assert expected == [rs.stdout, rs.stderr], (
        args[0],
        len(expected[0]),
        len(rs.stdout),
        err.getvalue()[:100],
        rs.stderr[:100],
    )
    return dict(exit=code, stdout=digest(rs.stdout), stderr=digest(rs.stderr))


def fingerprint(path):
    with tifffile.TiffFile(path) as tf:
        page = tf.pages[0]
        return dict(
            pixels=digest(page.asarray().tobytes()),
            icc=digest(page.tags[34675].value),
            dimensions=list(page.shape),
            bits=page.bitspersample,
        )


def check_signed(name, item, cli, env, window, include_negatives):
    image = Path(item["output_tiff"])
    source = Path(item["source_raw"])
    profile = Path(item["profile_path"])
    proof_file = Path(item["proof_path"])
    report = json.loads(proof_file.read_bytes())
    signed = name in SIGNED
    assert item["source_sha256"] == sha(source)
    assert (
        item["output_sha256"]
        == sha(image)
        == report["subject"]["output_tiff"]["sha256"]
    )
    assert item["proof_sha256"] == sha(proof_file)
    assert item["c2pa_embedded"] == report["c2pa"]["embedded"] == signed
    actual = report["c2pa"]["status"]
    expected = (
        "signed"
        if signed
        else "not_configured"
        if name == "disabled"
        else "local_c2pa_failed"
    )
    assert actual["status"] == expected, (name, actual.get("error", "")[:180])
    control = {"image": fingerprint(image), "status": expected, "checks": {}}
    checks = control["checks"]
    verifyproof = ["verify-proof", proof_file, "--tiff", image, "--raw", source]
    checks["proof"] = verify(cli, env, verifyproof, 0)
    if not signed:
        if name != "disabled":
            assert actual["fallback"] == "probraw_proof"
        control["c2pa_status_sha256"] = digest(
            json.dumps(actual, sort_keys=True).encode()
        )
        return control
    assert actual["output_sha256_after_signing"] == sha(image)
    recipe = load_recipe(Path("r.json" if name == "icc" else "srgb.json"))
    mode = item["color_management_mode"]
    settings = c2pa.build_render_settings(
        recipe=recipe,
        profile_path=profile,
        color_management_mode=mode,
        context={
            "entrypoint": "batch_develop",
            "linear_audit_tiff": item["linear_audit_tiff"],
            "tiff_compression": "none",
        },
    )
    assert settings == report["process"]["render_settings"], (
        name,
        paths.changed_fields(settings, report["process"]["render_settings"]),
    )
    store = c2pa.C2PAPythonClient().read_manifest_store(image)
    m = store["manifests"][store["active_manifest"]]
    assert m["title"] == image.name
    assert len(m.get("ingredients", [])) == int(name != "nef")
    link = c2pa.extract_raw_link_assertion(store)
    instant = datetime.fromisoformat(link["probraw"]["generated_at_utc"])
    assert window[0] <= instant <= window[1]
    extra = name in {"session", "configured", "encrypted", "legacy"}
    expected = c2pa.build_raw_link_assertion(
        source_raw=source,
        recipe=recipe,
        profile_path=profile,
        color_management_mode=mode,
        technical_manifest_path=Path("qa1.json") if extra else None,
        session_id="Sesión 7/β" if extra else None,
        generated_at_utc=instant,
        render_settings=settings,
    )
    assert link == expected, (name, paths.changed_fields(expected, link))
    actions = next(
        a["data"]["actions"]
        for a in m["assertions"]
        if a["label"].startswith("c2pa.actions")
    )
    expected_actions = c2pa.build_c2pa_manifest(
        output_tiff=image,
        raw_link_assertion=expected,
        signer_name="Cámara 7/β" if extra else "ProbRAW",
    )["assertions"][0]["data"]["actions"]
    for target in expected_actions:
        action = next(a for a in actions if a["action"] == target["action"])
        assert all(action.get(k) == v for k, v in target.items()), (
            name,
            paths.changed_fields(target, action),
        )
    verification = c2pa.verify_c2pa_raw_link(
        signed_tiff=image,
        source_raw=source,
        external_manifest_path=Path("render/batch_manifest.json"),
    )
    assert verification["status"] == "ok", (name, verification["c2pa_trust_status"])
    assert verification["c2pa_trust_status"]["untrusted_signing_credential_only"]
    verifylink = [
        "verify-c2pa",
        image,
        "--raw",
        source,
        "--manifest",
        "render/batch_manifest.json",
    ]
    checks["c2pa"] = verify(cli, env, verifylink, 0)
    if include_negatives:
        manifest = Path(verifylink[-1])
        wrong = c2pa.verify_c2pa_raw_link(
            signed_tiff=image,
            source_raw=Path("failure.tif"),
            external_manifest_path=manifest,
        )
        assert wrong["c2pa_signature_valid"] and not wrong["raw_matches_c2pa_assertion"]
        checks["wrong_input"] = verify(
            cli, env, [*verifylink[:3], "failure.tif", *verifylink[4:]], 2
        )
        checks["wrong_proof_input"] = verify(
            cli, env, [*verifyproof[:-1], "failure.tif"], 2
        )
        other = Path("test-change.tiff")
        with tifffile.TiffFile(image) as tf:
            offset = tf.pages[0].dataoffsets[0]
        data = bytearray(image.read_bytes())
        data[offset] ^= 1
        other.write_bytes(data)
        damaged = c2pa.verify_c2pa_raw_link(
            signed_tiff=other, source_raw=source, external_manifest_path=manifest
        )
        assert (
            not damaged["c2pa_signature_valid"]
            and not damaged["external_manifest"]["ok"]
        )
        checks["changed_tiff"] = verify(
            cli, env, [verifylink[0], other, *verifylink[2:]], 2
        )
        checks["changed_proof_tiff"] = verify(
            cli, env, ["verify-proof", proof_file, "--tiff", other, "--raw", source], 2
        )
        other.unlink()

    class Clock:
        @staticmethod
        def now(tz):
            return datetime.fromisoformat(report["generated_at_utc"]).astimezone(tz)

    cfg = proof.ProbRawProofConfig(
        private_key_path=Path("key.pem"),
        public_key_path=Path("public.pem"),
        signer_id="Sesión 7/β" if name == "configured" else None,
    )
    if name == "session":
        cfg = proof.ProbRawProofConfig(
            private_key_path=Path(env["PROBRAW_HOME"])
            / "proof/probraw-proof-private.pem"
        )
    with patch.object(proof, "datetime", Clock):
        reference = Path("test-control.json")
        proof.sign_probraw_proof(
            output_tiff=image,
            source_raw=source,
            recipe=recipe,
            profile_path=profile,
            color_management_mode=mode,
            render_settings=settings,
            config=cfg,
            proof_path=reference,
            c2pa_embedded=True,
            c2pa_status=actual,
        )
        assert reference.read_bytes() == proof_file.read_bytes(), (
            name,
            paths.changed_fields(report, json.loads(reference.read_bytes())),
        )
        reference.unlink()
    control.update(
        algorithm=m["signature_info"]["alg"],
        timestamp=bool(m["signature_info"].get("time")),
        identity=actual.get("identity", "configured"),
        ingredients=len(m.get("ingredients", [])),
        link_matches=True,
        actions_match=True,
        proof_regenerated=True,
        untrusted_only=True,
    )
    return control


def run_case(name, base, cli, srv):
    case = base / name
    work = case / "input"
    work.mkdir(parents=True)
    env = settings(case)
    env.update(NO_PROXY="127.0.0.1,localhost", no_proxy="127.0.0.1,localhost")
    args = setup(name, work, env, srv.url)
    assert "--c2pa-timestamp-url" in args
    trace = case / "trace.log"
    guard = dict(env, PROBRAW_NATIVE_ONLY="1", RUST_ANYTHING_FALLBACK_LOG=str(trace))
    shutil.copytree(work, case / "saved")
    before = paths.snapshot(work)
    data = {}
    files = {}
    checks = {}
    for which, exe in [("rust", [cli]), ("python", [sys.executable, "-m", "probraw"])]:
        config = guard if which == "rust" else env
        count = (srv.stamps, srv.failed)
        start = now().replace(microsecond=0)
        result = execute([*exe, *args], work, config)
        end = now()
        record_data = record(result, work, before)
        data[which] = record_data
        assert result.returncode == (2 if name in ERRORS else 0), (
            name,
            which,
            result.returncode,
            result.stderr[-194:],
        )
        files[which] = (srv.stamps - count[0], srv.failed - count[1])
        assert files[which][0] == (2 if name == "parallel" else int(name in SIGNED)), (
            name,
            which,
            files[which],
        )
        if result.returncode == 0:
            with chdir(work):
                manifest = json.loads(Path("render/batch_manifest.json").read_bytes())
                assert json.loads(result.stdout) == manifest
                checks[which] = [
                    check_signed(name, item, cli, guard, (start, end), name == "local")
                    for item in manifest["entries"]
                ]
                assert len(checks[which]) == (2 if name == "parallel" else 1)
        else:
            assert not any(
                k.endswith((".proof.json", "batch_manifest.json"))
                for k in record_data["outputs"]
            )
            assert not any(
                k.endswith(".tiff") and "linear_audit" not in k
                for k in record_data["outputs"]
            )
        if which == "rust":
            home = case / "home"
            created = paths.snapshot(home)
            if name in {
                "local",
                "session",
                "dng",
                "nef",
                "unavailable",
                "empty_url",
                "parallel",
                "icc",
            }:
                directory = home / "c2pa"
                certs = x509.load_pem_x509_certificates(
                    (directory / "probraw-c2pa-cert-chain.pem").read_bytes()
                )
                assert len(certs) == 2
                certs[0].verify_directly_issued_by(certs[1])
                key = directory / "probraw-c2pa-private-key.pem"
                assert (
                    serialization.load_pem_private_key(
                        key.read_bytes(), password=None
                    ).public_key()
                    == certs[0].public_key()
                )
                if os.name != "nt":
                    assert (key.stat().st_mode & 0o077) == 0
            else:
                assert not (home / "c2pa").exists()
        assert paths.snapshot(home) == created
        assert record(result, work, before) == record_data
        wait_for_close(work, case / which)
        if which == "rust":
            wait_for_close(case / "saved", work)
    assert not trace.read_bytes()
    assert files["rust"] == files["python"]
    r, p = data["rust"], data["python"]
    assert r["outputs"].keys() == p["outputs"].keys()
    assert [c["image"] for c in checks.get("rust", [])] == [
        c["image"] for c in checks.get("python", [])
    ]
    if name in UNSIGNED:
        assert (
            checks["rust"][0]["c2pa_status_sha256"]
            == checks["python"][0]["c2pa_status_sha256"]
        )
    changes = {k: [] for k in ("exit", "stdout", "stderr") if r[k] != p[k]}
    for k, val in r["outputs"].items():
        if val == p["outputs"][k]:
            continue
        changes[k] = []
        if k.endswith(".json"):
            get = lambda which: json.loads((case / which / k).read_bytes())
            changes[k] = paths.changed_fields(get("python"), get("rust")) or [
                ".serialization"
            ]
    if name in ERRORS and changes:
        raise AssertionError(("error mismatch", name, list(changes)))
    return dict(
        **data,
        checks=checks,
        direct_differences=changes,
        originals_unchanged=True,
        identity_unchanged=True,
        delegations=0,
        stamps=files["rust"][0],
        failed_requests=files["rust"][1],
    )


def main():
    if sys.flags.optimize:
        raise SystemExit("Ejecutar sin -O")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--only", nargs="+", choices=SCENARIOS)
    args = parser.parse_args()
    base = args.out.resolve()
    base.mkdir(parents=True, exist_ok=False)
    cli, _, data = identity()
    data["cases"] = {}
    fail = []
    with authority(base) as srv:
        for name in args.only or SCENARIOS:
            try:
                case = run_case(name, base, cli, srv)
                data["cases"][name] = case
                print(
                    name,
                    case["rust"]["exit"],
                    case["stamps"],
                    list(case["direct_differences"]),
                    flush=True,
                )
                (base / "cases.json").write_text(
                    json.dumps(data, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf8",
                    newline="\n",
                )
            except Exception as exc:
                fail.append(name)
                import traceback

                print(
                    name,
                    type(exc).__name__,
                    traceback.extract_tb(exc.__traceback__)[-1].lineno,
                    str(exc)[:250],
                    flush=True,
                )
    assert sha(cli) == data["cli_sha256"]
    print("failed", fail, flush=True)
    return int(bool(fail))


if __name__ == "__main__":
    sys.exit(main())
