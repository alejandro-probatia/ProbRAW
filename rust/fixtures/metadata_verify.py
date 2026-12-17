"""Byte-level CLI comparisons, with transient test files and no Python fallback."""

from __future__ import annotations

from contextlib import chdir, redirect_stderr, redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import warnings
from unittest.mock import patch

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
CLI = Path(os.getenv("PROBRAW_NATIVE_CLI", ROOT / "rust/app/target/debug" /
                     ("probraw-local.exe" if os.name == "nt" else "probraw-local"))).resolve()

from proof_inputs import fixtures
from probraw.cli import main


def reference(args):
    with redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err:
        code = main(["metadata", *args])
    return code, *(s.getvalue().replace("\n", os.linesep).encode("utf8") for s in (out, err))


def native(args):
    env = dict(os.environ, PROBRAW_NATIVE_ONLY="1", RUST_ANYTHING_FALLBACK_LOG="fallback.log")
    env["PATH"] = os.pathsep.join(
        d for d in env["PATH"].split(os.pathsep) if d and not shutil.which("python", path=d)
    )
    result = subprocess.run(
        [CLI, "metadata", *args], capture_output=True, timeout=45, env=env,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    if result.returncode == 125:
        raise AssertionError("attempted delegation")
    assert Path("fallback.log").read_bytes() == b""
    return result.returncode, result.stdout, result.stderr


def compare(label, path, *, no_c2pa=True, out="informe.json", env=None, equals=False):
    args = ["--no-c2pa"] if no_c2pa else []
    if out:
        args += ["--out=" + out] if equals else ["--out", out]
    args.append(path)
    results = []
    with patch.dict(os.environ, env or {}):
        # Stamp each private copy once. An atime newer than mtime and ctime
        # prevents relatime from changing it. A second utime changes ctime.
        if os.name != "nt" and Path(path).is_file():
            os.utime(path, (time.time()+86400, 1685050234.125))
        for run in (reference, native):
            if os.name == "nt" and Path(path).is_file():
                # Windows ExifTool updates the access time of the opened file.
                os.utime(path, (1694030400.25, 1685050234.125))
            if out and Path(out).is_file():
                Path(out).unlink()
            result = run(args)
            disk = Path(out).read_bytes() if out and Path(out).is_file() else None
            results.append((*result, disk))
    for field, expected, actual in zip(("code","stdout","stderr","file"), *results, strict=True):
        if expected != actual:
            if isinstance(expected, bytes) and isinstance(actual, bytes):
                index = next((i for i, pair in enumerate(zip(expected, actual)) if pair[0] != pair[1]),
                             min(len(expected), len(actual)))
                raise AssertionError(f"{label} {field} differs at byte {index}/{len(expected)}")
            raise AssertionError(f"{label} {field} differs")
    code, stdout, _, _ = results[0]
    if not code:
        report = json.loads(stdout)
        if no_c2pa:
            assert report["c2pa"] == {"status": "skipped"}
        print(label, report["exif_gps"]["status"], report["probraw_proof"]["status"], len(stdout))
        return report
    print(label, "exit", code)
    assert code == 2
    return None


def delegated(file):
    sentinel=Path("protected.json")
    sentinel.write_bytes(b"untouched")
    result=subprocess.run(
        [CLI,"metadata",file,"--out",sentinel],capture_output=True,
        env=dict(os.environ,PROBRAW_NATIVE_ONLY="1"),timeout=30,
        creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0),
    )
    assert result.returncode==125 and sentinel.read_bytes()==b"untouched"
    print(file, "delegated before writes")


def verify_c2pa():
    from PIL import Image
    from c2pa_verify import signer
    from probraw.provenance import c2pa as original
    try:
        import c2pa as sdk
    except ImportError:
        print("C2PA SDK unavailable, reader comparisons not run")
        return
    assert sdk.sdk_version() in ("0.80.0", "0.92.4")
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DeprecationWarning)
        if hasattr(sdk, "load_settings"):
            sdk.load_settings({"verify": {"remote_manifest_fetch": False, "ocsp_fetch": False}})
    for file in ["ramp.TIFF", "cámara ñ.tif", "truncated.tif", "img.png", "file.jpg"]:
        if file == "truncated.tif":
            Path(file).write_bytes(bytes(512))
        elif not Path(file).exists():
            Image.new("RGB", (17, 13), (27, 61, 99)).save(file)
        report = compare("c2pa-" + file, file, no_c2pa=False)
        assert report["c2pa"]["status"] == "absent_or_invalid"
    link = dict(schema=original.RAW_LINK_ASSERTION_LABEL, raw_identity={"sha256": "1"*64},
                probraw=dict(recipe_sha256="0"*64, icc_profile_sha256=None, output_space="sRGB",
                             color_management_mode="camera", demosaicing_algorithm="linear"))
    variable = "with-parameters.tif"
    manifest = original.build_c2pa_manifest(output_tiff=Path(variable), raw_link_assertion=link)
    with sdk.Context() as context, signer(sdk) as local, sdk.Builder(json.dumps(manifest), context) as builder:
        builder.sign_file("ramp.TIFF", variable, local)
    # Demonstrate the SDK's non-deterministic map order on the original file.
    # These reads are separate from all strict differential checks.
    reads = [original.C2PAPythonClient().read_manifest_store(Path(variable)) for _ in range(3)]
    print("Python, distinct serialized stores in three reads:", len({json.dumps(s) for s in reads}))
    # Keep the entire store as returned by the SDK. A different order in
    # separate reads is recorded as a strict difference in signing/inspect_file.py.
    code, stdout, stderr = native([variable])
    assert code == 0 and not stderr
    report = json.loads(stdout)["c2pa"]
    assert report["status"] == "ok" and report["manifest_store"] == reads[0]

    # Independently sign actions without parameters. No fields are removed
    # from either reader's output and every byte of both reports must match.
    manifest = original.build_c2pa_manifest(output_tiff=Path("signed.tif"), raw_link_assertion=link)
    for action in manifest["assertions"][0]["data"]["actions"]:
        del action["parameters"]
    with sdk.Context() as context, signer(sdk) as local, sdk.Builder(json.dumps(manifest), context) as builder:
        builder.sign_file("ramp.TIFF", "signed.tif", local)
    payload = compare("c2pa-signed", "signed.tif", no_c2pa=False)["c2pa"]
    assert payload["status"] == "ok" and "c2pa.actions.v2" in payload["assertion_labels"]
    assert payload["manifest_store"] and payload["signature_info"]
    before = Path("signed.tif").read_bytes()
    changed = before.replace(b"c2pa.created", b"x2pa.created", 1)
    assert changed != before
    Path("changed.tif").write_bytes(changed)
    compare("c2pa-changed", "changed.tif", no_c2pa=False)


def verify():
    compare("absent", "./no existe.cámara", no_c2pa=False)
    compare("absent-no-c2pa", "dir/ausente.nef")
    ramp = ROOT / "rust/fixtures/images/ramp.tiff"
    shutil.copyfile(ramp, "ramp.TIFF")
    shutil.copyfile(ramp, "cámara ñ.tif")
    compare("host-locale", "ramp.TIFF", out=None)
    with patch.dict(os.environ, {"LANG":"C","LC_ALL":"C","LC_CTYPE":"C","PROBRAW_TOOL_DIR":""}):
        report=compare("tiff", "./ramp.TIFF", out="subcarpeta/archivo ñ.json", equals=True)
        assert report["exif_gps"]["status"] == "ok"
        compare("escaped-path", "cámara ñ.tif")
        report=compare("exiftool-absent", "cámara ñ.tif", env={"PATH":""})
        assert report["exif_gps"]["status"] == "unavailable"
        for filename, text in (("unrelated.json",'{"title":"Archivo"}'),
                               ("invalid.json", '{"key": '), ("empty.json", "")):
            Path(filename).write_text(text,encoding="utf8")
            compare(filename, filename)
        folder=Path("firmas")
        fixtures(folder, Ed25519PrivateKey.generate())
        for name in ("ok","tampered","missing-signature","missing-embedded","legacy"):
            compare(name, f"firmas/{name}.json",env={"PATH":""})
        for name, prefix in (("legacy","iccraw"),("tampered","nexoraw"),("ok","probraw")):
            shutil.copyfile(folder / (name + ".json"),folder / f"out.tif.{prefix}.proof.json")
            compare("prefers-"+prefix, "firmas/out.tif",env={"PATH":""})
        capture = ROOT / "testdata/raw/batch/AMG_20190709_TRASIEGO_0004.NEF"
        if capture.exists():
            shutil.copyfile(capture,"capture.NEF")
            report=compare("real-nef", "capture.NEF")
            assert report["exif_gps"]["status"] == "ok" and report["exif_gps"]["exif"]
            compare("nef-with-c2pa", "capture.NEF", no_c2pa=False)
        for ext in ("arw","cr2","cr3","raw","raf","pef","rw2","orf","dng"):
            file = "empty." + ext
            Path(file).write_bytes(bytes(512))
            compare("invalid-"+ext, file, no_c2pa=False, env={"PATH": ""})
        verify_c2pa()
        # A format without a native C2PA reader delegates before writing.
        delegated("unrelated.json")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp, chdir(tmp):
        verify()

