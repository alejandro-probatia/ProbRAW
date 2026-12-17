"""Reproduce the CLI migration checkpoint using the unmodified Python package."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import tomllib

ROOT = Path(__file__).resolve().parents[1]
RUST = ROOT / "rust"
CASES = RUST / "app-cases"
MANIFEST = "rust/app/Cargo.toml"
EXE = ".exe" if os.name == "nt" else ""
BINARY = f"rust/app/target/debug/probraw-local{EXE}"
PY_TESTS = (
    "test_recipe test_colorimetry test_qa_compare test_development_profile "
    "test_detection_sampling test_utils test_cli_help test_profiling test_mtf_analysis "
    "test_raw_metadata test_rawpy_compat test_pipeline_libraw test_external test_generic_profiles "
    "test_probraw_proof"
).split()


def run(*args, capture=False):
    result = subprocess.run(
        args,
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        encoding="utf-8",
        errors="replace",
        creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
    )
    if not capture or result.returncode:
        print(result.stdout, end="")
    if result.stderr:
        print(result.stderr, end="", file=sys.stderr)
    result.check_returncode()
    return result.stdout


def check_recording():
    config = json.loads((CASES / "rust-anything.json").read_bytes())
    if (config.get("normalize") or config.get("normalizers") or config.get("float_tolerance")
            or config.get("stderr", "exact") != "exact"):
        raise SystemExit("Comparison settings changed. Strict CLI replay is required.")
    recorded = json.loads((CASES / "rust-anything.cases.json").read_bytes())["cases"]
    expected = {
        json.loads(line)["name"]
        for line in (RUST / "fixtures/cli.jsonl").read_text(encoding="utf-8").splitlines()
    }
    if missing := expected - recorded.keys():
        raise SystemExit(f"Inputs absent from recording: {sorted(missing)}")
    if (len(recorded) < 73 or set(config["recorded"]) != recorded.keys()
            or len(config["recorded"]) != len(recorded)):
        raise SystemExit("Incomplete or inconsistent CLI recording")
    platform = {"win32": "windows", "linux": "linux"}.get(sys.platform)
    if platform:
        baseline = json.loads((RUST / f"fixtures/{platform}.json").read_bytes())
        if baseline.keys() != expected:
            raise SystemExit(f"Review the coverage of the {platform} reference")
        changed = [
            name for name, digest in baseline.items()
            if recorded.get(name, {}).get("digest") != digest
        ]
        if changed:
            raise SystemExit(f"{platform} reference has changed. Review these cases: {changed}")
    else:
        print(f"No independent digest reference for {sys.platform}. Checking local replay only.")
    codes = {
        name: tomllib.loads((CASES / f"{name}.toml").read_text(encoding="utf-8"))["status"]["code"]
        for name in recorded
    }
    for name in expected:
        success = name.startswith(("tiff-", "neutrals-0", "neutrals-1")) or name in {
            "version", "help", "qa-unicode", "qa-empty", "nonascii", "develop-options-first",
            "manual-it8", "sample-patch", "neutral-options-first", "raw-info-mock",
            "roi-worker", "multiple-outputs",
        }
        if codes[name] != (0 if success else 2):
            raise SystemExit(f"Unexpected oracle exit code for {name}: {codes[name]}")
    for name, meta in recorded.items():
        if meta.get("wild"):
            print(f"Non-deterministic output: {name} ({meta['wild']})")
            fields = {field.replace(chr(92), "/") for field in meta["wild"]}
            if not name.endswith("-proof-keygen") or fields != {
                "stdout", "file ~/.probraw/proof/probraw-proof-private.pem",
                "file ~/.probraw/proof/probraw-proof-public.pem",
            }:
                raise SystemExit("Review new non-deterministic fields")
    print(f"Recorded {len(codes)} CLI cases, {sum(c == 0 for c in codes.values())} successful")
    return len(codes)


def check_generated_keys():
    """Check the actual files hidden by random-value wildcards, without storing keys."""
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

    public_hashes = set()
    for password in (None, b"temporary-test-input"):
        for cmd in ([sys.executable, "-m", "probraw"], [str(ROOT / BINARY)]):
            with tempfile.TemporaryDirectory(prefix="probraw-keys-") as directory:
                work = Path(directory)
                args = [*cmd, "proof-keygen", "--private-key", "private.pem",
                        "--public-key", "public.pem"]
                if password:
                    args += ["--passphrase", password.decode()]
                result = subprocess.run(args, cwd=work, capture_output=True, check=True,
                                        creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
                private = serialization.load_pem_private_key(
                    (work / "private.pem").read_bytes(), password)
                public = serialization.load_pem_public_key((work / "public.pem").read_bytes())
                if not isinstance(public, Ed25519PublicKey):
                    raise SystemExit("Unexpected Proof key type")
                public.verify(private.sign(b"ProbRAW test"), b"ProbRAW test")
                der = public.public_bytes(serialization.Encoding.DER,
                                          serialization.PublicFormat.SubjectPublicKeyInfo)
                fingerprint = hashlib.sha256(der).hexdigest()
                expected = dict(private_key="private.pem", public_key="public.pem",
                                public_key_sha256=fingerprint, algorithm="Ed25519")
                output = (json.dumps(expected, indent=2) + "\n").replace("\n", os.linesep)
                if result.stderr or result.stdout != output.encode():
                    raise SystemExit("Incorrect Proof key generation output")
                public_hashes.add(fingerprint)
    if len(public_hashes) != 4:
        raise SystemExit("Unexpected repeated Proof key")
    print("Verified four ephemeral Ed25519 key pairs, PEM loading, signatures and exact CLI output")


def check_tiff_reference():
    measured = json.loads(run(sys.executable, "rust/fixtures/reference_tiff.py", capture=True))
    expected = json.loads((RUST / "fixtures/tiff.json").read_bytes())
    if measured != expected:
        raise SystemExit("TIFF reference changed. Inspect rust/fixtures/reference_tiff.py output.")
    print("Verified TIFF bytes, pixels, ICC tag, quantization and compression errors")


def replay(tool, expected_count, *args, require_native=False):
    data = json.loads(run(tool, "app", "replay", ".", *args, "--json", capture=True))
    if data["total"] != expected_count or data["passed"] != data["total"] or data["skipped"]:
        raise SystemExit("Incomplete replay, see rust/app-cases/replay-report.md")
    print(f"{data['build']}: {data['passed']}/{data['total']}, skipped {data['skipped']}")
    if args:
        counts = data.get("fallback")
        if not counts or counts["total"] != data["total"]:
            raise SystemExit("Missing fallback accounting")
        print(f"Answered by Python: {counts['cases']}/{counts['total']}")
        print(f"Without Python fallback: {data['total'] - counts['cases']}/{data['total']}")
        if require_native and counts["cases"]:
            raise SystemExit("A native test delegated to the reference")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record", action="store_true", help="create a first local recording")
    parser.add_argument("--nef", action="store_true", help="include the full size NEF test")
    parser.add_argument("--native-only", action="store_true",
                        help="reject delegations and check the directed cases with no Python on PATH")
    parser.add_argument("--full-python", action="store_true",
                        help="run the entire reference suite including PySide6 offscreen")
    opts = parser.parse_args()
    local = ROOT / "tmp/ra/bin" / ("rust-anything" + EXE)
    tool = str(local) if local.exists() else "rust-anything"
    if run(tool, "--version", capture=True).strip() != "rust-anything 6.0.0":
        raise SystemExit("Expected rust-anything 6.0.0")
    if opts.record and CASES.exists():
        raise SystemExit("Existing recording preserved. Run without --record.")
    with tempfile.TemporaryDirectory(prefix="probraw-verify-") as scratch:
        for key in list(os.environ):
            if key.startswith(("PROBRAW_", "NEXORAW_", "RUST_ANYTHING_", "ICC_")):
                os.environ.pop(key)
        os.environ.update(
            PATH=str(Path(sys.executable).parent) + os.pathsep + os.environ["PATH"],
            PYTHONPATH=str(ROOT / "src"), PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1",
            RUST_ANYTHING_PYTHON=sys.executable, PYO3_PYTHON=sys.executable,
            ICC_DETERMINISTIC="1", PROBRAW_HOME=scratch, QT_QPA_PLATFORM="offscreen",
        )
        if not shutil.which("python"):
            raise SystemExit("Activate a Python environment that supplies the python command")
        if opts.record:
            run(tool, "app", "record", ".", "--name", "probraw-local",
                "--inputs", "rust/fixtures/cli.jsonl", "--no-traps",
                "--fresh", "rust/fixtures/images", "--", "python", "-m", "probraw")
        if not CASES.exists():
            raise SystemExit("No local recording. Review the CLI examples before using --record.")
        expected_count = check_recording()
        check_tiff_reference()
        if opts.full_python:
            run(sys.executable, "-c", "from PySide6 import QtWidgets")
            os.environ["PROBRAW_SETTINGS_DIR"] = str(Path(scratch) / "qt_settings")
            del os.environ["ICC_DETERMINISTIC"]
            run(sys.executable, "-m", "pytest", "-o", "addopts=", "-q", "-rs", "tests")
            os.environ["ICC_DETERMINISTIC"] = "1"
            del os.environ["PROBRAW_SETTINGS_DIR"]
        else:
            run(sys.executable, "-m", "pytest", "-o", "addopts=", "-q", "tests/regression",
                *(f"tests/{name}.py" for name in PY_TESTS))
        run("cargo", "fmt", "--manifest-path", MANIFEST, "--", "--check")
        run("cargo", "clippy", "--manifest-path", MANIFEST, "--locked",
            "--all-targets", "--", "-D", "warnings")
        run("cargo", "build", "--manifest-path", MANIFEST, "--locked")
        if opts.native_only:
            os.environ["PROBRAW_NATIVE_ONLY"] = "1"
        run("cargo", "test", "--manifest-path", MANIFEST, "--locked", "--",
            "--test-threads=2", *(["--include-ignored"] if opts.nef else []))
        check_generated_keys()
        replay(tool, expected_count)
        replay(tool, expected_count, "--build", BINARY, require_native=opts.native_only)
        if opts.native_only:
            run(sys.executable, "rust/fixtures/check_native.py", str(ROOT / BINARY))
            run(sys.executable, "rust/fixtures/check_raster.py")
            run(sys.executable, "rust/fixtures/profile_check.py")
            run(sys.executable, "rust/fixtures/check_batch.py")
            run(sys.executable, "rust/fixtures/check_usage.py")
            run(sys.executable, "rust/fixtures/check_formats.py")
            if opts.nef:
                run(sys.executable, "rust/fixtures/check_nef.py")
        print("Checkpoint only. Use obligations --check and unit gates separately.")


if __name__ == "__main__":
    main()

