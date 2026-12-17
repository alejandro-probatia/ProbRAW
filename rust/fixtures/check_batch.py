"""Exercise actual signed TIFF batches with isolated, ephemeral Ed25519 identities.

The native executable always uses its own clock. Give the reference signer the
same UTC instants to compare every signed byte, including the signature and the
two hashes in the manifest. Never replace a time field in the observed data.
"""
from contextlib import chdir, redirect_stdout, redirect_stderr
from datetime import datetime, timezone
import hashlib
from io import StringIO
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from unittest.mock import patch

from PIL import ImageCms
from probraw.cli import main as oracle
from probraw.provenance import probraw_proof as proof

ROOT = Path(__file__).resolve().parents[2]
BIN = Path(os.getenv("PROBRAW_NATIVE_CLI", ROOT / "rust/app/target/debug" /
                     ("probraw-local.exe" if os.name == "nt" else "probraw-local"))).resolve()
SOURCE = ROOT / "rust/fixtures/images/ramp.tiff"
EOL = os.linesep


def snapshot():
    return {str(p): hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else None
            for p in Path(".").rglob("*")}


def compare(label, compression=None, multi=False):
    with tempfile.TemporaryDirectory(prefix="probraw-batch-") as root, chdir(root):
        home = Path(root) / "home"
        work = Path(root) / "work"
        work.mkdir()
        values = {k:v for k,v in os.environ.items()
                  if not k.startswith(("RUST_ANYTHING_", "PROBRAW_", "ICC_", "NEXORAW_"))}
        values.update(PROBRAW_HOME=str(home), ICC_DETERMINISTIC="1", PYTHONUTF8="1")
        with patch.dict(os.environ, values, clear=True), chdir(work):
            return run(label, compression, multi)


def run(label, compression, multi):
    Path("capturas").mkdir()
    Path("capturas/nota.txt").write_bytes(b"ignored")
    if label != "empty":
        shutil.copy2(SOURCE, "capturas/luz.tiff")
    if multi:
        shutil.copy2(SOURCE, "capturas/luz.tif")
        shutil.copy2(SOURCE, "capturas/Árbol.TIFF")
    profile = Path("sesión.icc")
    if label != "missing-profile":
        profile.write_bytes(ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes())
    if label != "missing-recipe":
        data = {"illuminant_metadata": "luz del día", "exposure_compensation": -0.5,
                "profiling_mode": False, "output_linear": False, "tone_curve": "gamma:2.2"}
        Path("recipe.json").write_text(json.dumps(data), encoding="utf-8")
    args = ["batch-develop", "capturas", "--recipe", "recipe.json", "--out", "out",
            "--no-c2pa", "--workers", "1"]
    if label != "no-profile":
        args.extend(["--profile", str(profile)])
    if compression:
        private, public = Path("private.pem"), Path("public.pem")
        proof.generate_ed25519_identity(private_key_path=private, public_key_path=public)
        args += ["--proof-key", str(private), "--tiff-compression", compression,
                 "--tiff-workers", "2", "--proof-signer-name", "Prueba técnica", "--session-id", "lote-1"]
        if multi:
            args.extend(["--proof-public-key",str(public)])
            Path("out/_linear_audit").mkdir(parents=True)
            Path("out/luz.tiff").write_bytes(b"existing render")
            Path("out/_linear_audit/luz_v002.scene_linear.tiff").write_bytes(b"existing audit")
    original = snapshot()
    baseline = Path("..") / "before"
    shutil.copytree(".", baseline)
    before = datetime.now(timezone.utc).replace(microsecond=0)
    native = subprocess.run([BIN, *args], capture_output=True, timeout=80,
                            env=dict(os.environ, PROBRAW_NATIVE_ONLY="1"),
                            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
    after = datetime.now(timezone.utc)
    native_files = snapshot()
    assert all(native_files[p] == digest for p, digest in original.items())
    if native.returncode == 125:
        assert original == native_files
        raise AssertionError(f"Unsupported native case {label}")
    times = []
    if compression:
        assert native.returncode == 0, native.stderr
        entries = json.loads(native.stdout)["entries"]
        assert len(entries) == (3 if multi else 1)
        for item in entries:
            path = Path(item["proof_path"])
            payload = json.loads(path.read_bytes())
            utc = datetime.fromisoformat(payload["generated_at_utc"])
            assert before <= utc <= after
            times.append(utc)
            assert item["proof_sha256"] == native_files[str(path)]
            assert item["output_sha256"] == native_files[item["output_tiff"]]
            assert item["source_sha256"] == original[item["source_raw"]]
    else:
        assert native.returncode == 2, native
    if Path("out").exists():
        Path("out").rename(Path("..") / "native-output")
    if (baseline / "out").exists():
        shutil.copytree(baseline / "out", "out")
    assert original == snapshot()

    class Clock:
        @staticmethod
        def now(tz):
            return times.pop(0).astimezone(tz)

    stdout, stderr = StringIO(), StringIO()
    with patch.object(proof, "datetime", Clock), redirect_stdout(stdout), redirect_stderr(stderr):
        status = oracle(args)
    expected = snapshot()
    different = [p for p in expected.keys() | native_files.keys()
                 if p not in expected or p not in native_files or expected[p] != native_files[p]]
    assert status == native.returncode, (label, status, native.returncode, stderr.getvalue())
    assert not times
    assert stderr.getvalue().replace("\n", EOL).encode() == native.stderr, (label, stderr.getvalue())
    assert not different, (label, different)
    assert stdout.getvalue().replace("\n", EOL).encode() == native.stdout, label
    print(label, "exact", status, len(native_files) - len(original), "new files and directories")


if __name__ == "__main__":
    for test in ["empty", "missing-recipe", "missing-profile", "no-profile"]:
        compare(test)
    for codec in ("none", "zip", "lzw", "zstd"):
        compare(codec, codec)
    compare("collisions", "zip", True)
