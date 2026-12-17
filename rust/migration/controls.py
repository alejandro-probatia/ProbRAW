"""Independent controls for DNG, metadata, CGATS, implicit local signing and JPEG."""

import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from contextlib import chdir, redirect_stderr, redirect_stdout
from datetime import UTC, datetime
from io import StringIO
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path[:0] = [
    str(HERE.parent / "functional"),
    str(HERE.parent / "functional/closure"),
]
import paths
from battery import identity, settings, sha
from sensor import make_dng

from probraw.cli import main as oracle
from probraw.profile import builder
from probraw.provenance import probraw_proof


def invoke(command):
    proc = subprocess.run(
        command,
        check=False,
        capture_output=True,
        timeout=260,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    if proc.returncode:
        print(proc.stderr.decode(errors="replace")[-800:])
        raise RuntimeError(f"{Path(command[0]).name} · {proc.returncode}")
    return proc


def compare(a, b):
    return {
        "python": hashlib.sha256(a).hexdigest(),
        "rust": hashlib.sha256(b).hexdigest(),
        "identical": a == b,
    }


def streams(a, b):
    return {k: compare(getattr(a, k), getattr(b, k)) for k in ("stdout", "stderr")}


def aligned(args, library, instants):
    class Clock:
        @staticmethod
        def now(tz):
            return instants.pop(0).astimezone(tz)

    stdout, stderr = StringIO(), StringIO()
    with (
        patch.object(library, "datetime", Clock),
        redirect_stdout(stdout),
        redirect_stderr(stderr),
    ):
        status = oracle(args)
    assert status == 0 and not instants
    return subprocess.CompletedProcess(
        args,
        status,
        *(s.getvalue().replace("\n", os.linesep).encode() for s in (stdout, stderr)),
    )


def test(directory, cli):
    paths.prepare(directory)
    plan = {k: args for k, args, _ in paths.plan(False)}
    raw = Path("fixture.dng")
    make_dng(raw)
    original = sha(raw)
    results = {}
    target = Path("dest.tiff")
    from rawpy import DemosaicAlgorithm

    for entry in DemosaicAlgorithm:
        if not entry.isSupported:
            continue
        mode = entry.name.lower()
        Path("method.json").write_text(
            json.dumps({"demosaic_algorithm": mode}), encoding="utf8"
        )
        args = ["develop", raw, "--recipe", "method.json", "--out", target]
        ref = invoke([sys.executable, "-m", "probraw", *args])
        gold = target.read_bytes()
        target.unlink()
        binary = invoke([cli, *args])
        results[mode] = {
            "tiff": compare(gold, target.read_bytes()),
            **streams(ref, binary),
        }
        target.unlink()
        assert sha(raw) == original
        print(mode, "TIFF", results[mode]["tiff"]["identical"], flush=True)
    source = Path("targets/a.tiff")
    # Prime initial access on filesystems using relatime.
    digest = sha(source)

    stamp = source.stat().st_mtime_ns

    def metadata(cmd):
        # NTFS exposes its last-access time to ExifTool. Supply identical
        # input timestamps for both readers of this disposable test file.
        # On POSIX utime would *change* the observable inode change time.
        if os.name == "nt":
            os.utime(source, ns=(stamp, stamp))
        p = invoke([*cmd, *plan["metadata"]])
        data = Path("meta.json").read_bytes()
        Path("meta.json").unlink()
        return p, data

    ref, expected = metadata([sys.executable, "-m", "probraw"])
    binary, data = metadata([cli])
    if expected != data:
        print("metadata", paths.changed_fields(json.loads(expected), json.loads(data)))
    results["metadata"] = {"file": compare(expected, data), **streams(ref, binary)}
    for key in ("chart-manual", "sample"):
        invoke([cli, *plan[key]])
    start = datetime.now(UTC)
    binary = invoke([cli, *plan["cgats"]])
    cgats = Path("chart.ti3")
    native = cgats.read_bytes()
    stamp = datetime.fromisoformat(
        re.search(r'CREATED "([^"]+)"', native.decode()).group(1)
    )
    assert start <= stamp <= datetime.now(UTC)
    cgats.unlink()
    ref = aligned(plan["cgats"], builder, [stamp])
    results["cgats"] = {
        "file": compare(cgats.read_bytes(), native),
        **streams(ref, binary),
    }
    args = [
        "batch-develop",
        "targets",
        "--recipe",
        "r.json",
        "--profile",
        "standard.icc",
        "--out",
        "batch",
        "--no-c2pa",
        "--workers",
        "1",
    ]
    assert not Path(os.environ["PROBRAW_HOME"], "proof").exists()
    before = datetime.now(UTC).replace(microsecond=0)
    binary = invoke([cli, *args])
    generated = json.loads(Path("batch/a.tiff.probraw.proof.json").read_bytes())[
        "generated_at_utc"
    ]
    instant = datetime.fromisoformat(generated)
    assert before <= instant <= datetime.now(UTC)
    keys = Path(os.environ["PROBRAW_HOME"], "proof")
    fingerprints = paths.snapshot(keys)
    assert len(fingerprints) == 2
    Path("batch").rename("native")
    ref = aligned(args, probraw_proof, [instant])
    assert fingerprints == paths.snapshot(keys)
    assert paths.snapshot(Path("batch")).keys() == paths.snapshot(Path("native")).keys()
    results["implicit_proof"] = {
        p.relative_to("batch").as_posix(): compare(
            p.read_bytes(), (Path("native") / p.relative_to("batch")).read_bytes()
        )
        for p in Path("batch").rglob("*")
        if p.is_file()
    }
    results["implicit_proof"].update(streams(ref, binary))
    assert sha(source) == digest and sha(raw) == original
    return results


def run(out):
    cli, _gui, meta = identity()
    out.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        root = Path(tmp)
        env = settings(root)
        env.update(
            PROBRAW_NATIVE_ONLY="1",
            RUST_ANYTHING_FALLBACK_LOG=str(root / "fallback.log"),
        )
        folder = root / "case"
        folder.mkdir()
        with patch.dict(os.environ, env, clear=True), chdir(folder):
            results = test(folder, cli)
            assert (
                not (root / "fallback.log").exists()
                or not (root / "fallback.log").stat().st_size
            )
        jpeg = invoke([sys.executable, HERE / "jpeg.py"])
        assert b"Two JPEG batches matched" in jpeg.stdout
        meta.update(
            tests=results,
            metadata_input="same_file_ntfs_set_times"
            if os.name == "nt"
            else "same_file_relatime",
            source_unchanged=True,
            delegations=0,
            jpeg_cases=2,
            jpeg_log_sha256=hashlib.sha256(jpeg.stdout).hexdigest(),
        )
        (out / "controls.json").write_text(
            json.dumps(meta, indent=2) + "\n", encoding="utf8", newline="\n"
        )
        differences = [
            (k, f)
            for k, case in results.items()
            for f, data in case.items()
            if not data["identical"]
        ]
        print("Diferencias", differences)
        if differences:
            raise SystemExit(1)


if __name__ == "__main__":
    if sys.flags.optimize:
        raise SystemExit("Ejecutar sin -O")
    run(Path(sys.argv[1]).resolve())
