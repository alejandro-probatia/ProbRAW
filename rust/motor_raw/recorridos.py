"""Check native CLI provenance across a cache upgrade and a signed batch."""

import json
import os
import shutil
import subprocess
import sys
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

from conversion import CLI, RAW, RUST, SOURCE, SPEC, run, sha

from probraw.core.recipe import load_recipe, save_recipe
from probraw.provenance.probraw_proof import generate_ed25519_identity

sys.path.insert(0, str(RUST))
from functional.closure.sensor import make_dng


def verified(entry, public, work):
    source = Path(entry["source_raw"])
    tiff = Path(entry["output_tiff"])
    proof = Path(entry["proof_path"])
    output = ["--tiff", tiff, "--raw", source, "--public-key", public]
    assert sha(tiff) == entry["output_sha256"]
    assert sha(source) == entry["source_sha256"]
    signed = json.loads(proof.read_bytes())
    context = signed["process"]["render_settings"]["context"]
    record = entry.get("libraw_execution")
    side = json.loads(Path(str(source) + ".probraw.json").read_bytes())
    for item in (side["outputs"][-1], side["raw_processing"], context):
        assert item.get("libraw_execution") == record and (
            "libraw_execution" in item
        ) == (record is not None)
    assert run(CLI, ["verify-proof", proof, *output], work)["status"] == "ok"
    if record:
        context["libraw_execution"]["camera_coefficients"] = "0.18.7"
    else:
        context["libraw_execution"] = {"camera_coefficients": "0.18.7"}
    fake = work / "altered.json"
    fake.write_text(json.dumps(signed, ensure_ascii=False), encoding="utf8")
    response = subprocess.run(
        [CLI, "verify-proof", fake, *output],
        capture_output=True,
        check=False,
        env=dict(
            os.environ,
            PROBRAW_NATIVE_ONLY="1",
            PROBRAW_HOME=str(work / "home"),
            RUST_ANYTHING_FALLBACK_LOG=str(work / "fallback"),
        ),
        timeout=120,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    assert response.returncode == 2, (response.returncode, response.stderr[:140])
    reason = json.loads(response.stdout)["status"]
    assert reason != "ok"
    return {
        "proof": sha(proof),
        "tiff": sha(tiff),
        "audit": sha(Path(entry["linear_audit_tiff"])),
        "trace": record,
        "verified": 0,
        "altered": response.returncode,
        "status": reason,
        "history": [r.get("libraw_execution") for r in side["outputs"]],
    }


def develop(work, original, previous, method):
    cache = work / "cache"
    spec = work / "recipe.json"
    recipe = replace(
        load_recipe(SPEC),
        output_space="prophoto_rgb",
        demosaic_algorithm=method,
        use_cache=True,
    )
    save_recipe(recipe, spec)
    out = work / "out.tiff"
    audit = work / "camera.tiff"
    args = [
        "develop",
        original,
        "--recipe",
        spec,
        "--out",
        out,
        "--audit-linear",
        audit,
        "--cache-dir",
        cache,
    ]
    steps = {}
    for name, exe in (("before", previous), ("upgrade", CLI), ("repeat", CLI)):
        info = run(exe, args, work)["develop"]
        trace = info.pop("libraw_execution", None)
        if name == "before":
            reference = info
        else:
            assert info == reference, sorted(
                k for k in info if info[k] != reference.get(k)
            )
        steps[name] = {
            "trace": trace,
            "tiff": sha(out),
            "audit": sha(audit),
            "cache": sorted(x.name for x in cache.rglob("*") if x.is_file()),
        }
        print(method, name, len(steps[name]["cache"]), trace, flush=True)
        out.unlink()
        audit.unlink()
    for field in ("tiff", "audit"):
        assert len({x[field] for x in steps.values()}) == 1
    save_recipe(replace(recipe, output_linear=False, profiling_mode=False), spec)
    return steps


def exercise(previous, dest):
    assert sha(RAW) == SOURCE
    output = {"previous": sha(previous), "cli": sha(CLI), "source": SOURCE}
    with TemporaryDirectory(dir=dest.parent) as tmp:
        work = Path(tmp)
        key, pub = work / "private.pem", work / "public.pem"
        generate_ed25519_identity(private_key_path=key, public_key_path=pub)
        src = work / "original"
        src.mkdir()
        original = src / "camara.NEF"
        shutil.copyfile(RAW, original)
        make_dng(src / "control.dng")
        control = sha(src / "control.dng")
        for method in ("dcb", "amaze") if os.name == "nt" else ("dcb",):
            steps = develop(work, original, previous, method)
            target = work / ("output-" + method)
            run(
                CLI,
                [
                    "batch-develop",
                    src,
                    "--out",
                    target,
                    "--recipe",
                    work / "recipe.json",
                    "--proof-key",
                    key,
                    "--proof-public-key",
                    pub,
                    "--no-c2pa",
                    "--workers",
                    "2",
                    "--tiff-compression",
                    "none",
                    "--cache-dir",
                    work / "cache",
                ],
                work,
            )
            batch = json.loads((target / "batch_manifest.json").read_bytes())
            assert len(batch["entries"]) == 2
            for entry in batch["entries"]:
                name = Path(entry["source_raw"]).stem
                steps[name] = verified(entry, pub, work)
                print(
                    method,
                    name,
                    steps[name]["status"],
                    steps[name]["trace"],
                    flush=True,
                )
            assert steps["camara"]["audit"] == steps["before"]["audit"]
            assert steps["camara"]["trace"] == steps["repeat"]["trace"]
            assert steps["control"]["trace"] is None
            assert sha(original) == SOURCE and sha(src / "control.dng") == control
            output[method] = steps
        fallback = work / "fallback"
        assert not fallback.exists() or not fallback.stat().st_size
    assert sha(RAW) == SOURCE
    with dest.open("x", encoding="utf8", newline="\n") as file:
        json.dump(output, file, indent=2)
        file.write("\n")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Sin -O")
    exercise(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
