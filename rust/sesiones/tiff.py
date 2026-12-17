"""Verify TIFF compression from real desktop controls and signed Proof contexts."""

import argparse
import json
import os
import subprocess
import tempfile
from pathlib import Path

import numpy as np
import tifffile
from prueba import CLI, PROBE, create_session, launch, sha

from probraw.core.utils import _write_tiff_array, tiff_compression_for_metadata
from probraw.performance import available_cpu_count


def verify(work, source, image):
    path = Path(str(image) + ".probraw.proof.json")
    proof = json.loads(path.read_bytes())
    # No public service. The loopback URL is intentionally unavailable, so
    # compare the full unsigned TIFF and verify its detached Proof.
    assert not proof["c2pa"]["embedded"]
    assert proof["subject"]["output_tiff"]["sha256"] == sha(image)
    result = subprocess.run(
        [CLI, "verify-proof", path, "--tiff", image, "--raw", source],
        cwd=work,
        check=False,
        capture_output=True,
        timeout=30,
        env={
            **os.environ,
            "PROBRAW_HOME": str(work / "rust/.probraw"),
            "PROBRAW_NATIVE_ONLY": "1",
        },
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    assert result.returncode == 0, (result.stderr[-240:], result.stdout[-300:])
    return proof["process"]["render_settings"]["context"]


def run(out):
    out.mkdir(parents=True)
    root = out / "Ensayo"
    source = root / "01_ORG/Test.TIF"
    source.parent.mkdir(parents=True)
    (root / ".qa-session").touch()
    (root / ".qa-tiff").touch()
    (root / "02_DRV").mkdir()
    pixels = np.random.default_rng(20261215).integers(
        0, 65536, (521, 517, 3), dtype=np.uint16
    )
    _write_tiff_array(source, pixels)
    original = sha(source)
    create_session(root, name="Ensayo")
    jobs = launch(out, root, out, "rust")
    assert original == sha(source)
    cpus = available_cpu_count()
    results = []
    for mode in ("single", "batch"):
        with tifffile.TiffFile(jobs["none-1"][mode]) as t:
            page = t.pages[0]
            samples = page.asarray()
            icc = page.tags[34675].value
            assert samples.dtype == np.uint16 and samples.shape == pixels.shape and icc
        for codec in ("none", "zip", "lzw", "jpeg", "zstd"):
            for count in (1, 3, 0):
                job = jobs[f"{codec}-{count}"]
                image = Path(job[mode])
                assert image.resolve().is_relative_to((root / "02_DRV").resolve())
                context = verify(out, source, image)
                assert context["entrypoint"] == "gui_" + mode + "_develop"
                limit = count or None
                if mode == "batch":
                    limit = (count or cpus) if codec != "none" else None
                    assert job["workers"] == (limit or 0), (
                        codec,
                        count,
                        job["workers"],
                        limit,
                    )
                assert context["tiff_maxworkers"] == limit, (
                    mode,
                    codec,
                    count,
                    context,
                )
                assert context["tiff_compression"] == tiff_compression_for_metadata(
                    codec
                )
                expected = out / "python.tiff"
                _write_tiff_array(
                    expected,
                    samples,
                    icc_profile=icc,
                    compression=codec,
                    maxworkers=limit,
                )
                with tifffile.TiffFile(image) as actual:
                    strips = len(actual.pages[0].dataoffsets)
                    assert strips > 1 or codec == "none"
                a, b = sha(expected), sha(image)
                print(mode, codec, count, limit, strips, a == b, flush=True)
                results.append(
                    {
                        "mode": mode,
                        "codec": codec,
                        "requested": count,
                        "workers": limit,
                        "strips": strips,
                        "proof": True,
                        "python": a,
                        "rust": b,
                    }
                )
    return {
        "cpus": cpus,
        "source": original,
        "cli": sha(CLI),
        "probe": sha(PROBE),
        "results": results,
    }


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O")
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("out", type=Path)
    target = args.parse_args().out.resolve()
    with tempfile.TemporaryDirectory(dir=target.parent, prefix="tiff-") as tmp:
        report = run(Path(tmp) / "series")
    with target.open("x", encoding="utf-8", newline="\n") as f:
        json.dump(report, f, indent=2)
        f.write("\n")
    raise SystemExit(int(any(c["python"] != c["rust"] for c in report["results"])))
