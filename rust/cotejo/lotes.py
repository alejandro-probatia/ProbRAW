"""Inspect and cross-verify the batch result against the recipe and original DNG."""

import json
import shutil
import sys
import tempfile
from pathlib import Path

from recetas import autonomous, call, cases, environment, files, recipe_bytes, sha

from probraw.provenance import probraw_proof


def run(before, current, base, target):
    target.mkdir(parents=True)
    original = base / "project/data/sensor/chart.dng"
    digest = sha(original.read_bytes())
    settings = environment(base, current)
    runtimes = {
        "python": ([sys.executable, "-m", "probraw"], settings),
        "before": ([before], autonomous(environment(base, before))),
        "current": ([current], autonomous(settings)),
    }
    results = {
        "dng": digest,
        "cli": {
            "current": sha(current.read_bytes()),
            "before": sha(before.read_bytes()),
        },
        "cases": {},
    }
    with tempfile.TemporaryDirectory(dir=target) as k:
        private, public = Path(k) / "ephemeral.key", Path(k) / "test.pub"
        probraw_proof.generate_ed25519_identity(
            private_key_path=private, public_key_path=public
        )
        for name in (
            "fijo",
            "camara",
            "auto",
            "alias",
            "libraw",
            "tres",
            "texto",
            "texto-yml",
            "cero",
            "desconocido",
            "incompleto",
        ):
            recipe = {
                **cases()[name],
                "output_space": "srgb",
                "output_linear": False,
                "profiling_mode": False,
                "tone_curve": "srgb",
            }
            doc, content = recipe_bytes(name, recipe)
            records = results["cases"][name] = {}
            for stage, (prefix, env) in runtimes.items():
                with tempfile.TemporaryDirectory(dir=target) as temp:
                    root = Path(temp)
                    (root / "sensor").mkdir()
                    shutil.copyfile(original, root / "sensor/chart.dng")
                    shutil.copyfile(public, root / "test.pub")
                    (root / doc).write_bytes(content)
                    entry = files(root)
                    args = [
                        "batch-develop",
                        "sensor",
                        "--out",
                        "renders",
                        "--recipe",
                        doc,
                        "--workers",
                        "1",
                        "--proof-key",
                        str(private),
                        "--proof-public-key",
                        "test.pub",
                        "--no-c2pa",
                    ]
                    p = call([*prefix, *args], root, env)
                    seen = files(root)
                    assert all(seen[key] == v for key, v in entry.items())
                    result = records[stage] = {
                        "code": p.returncode,
                        "stdout": sha(p.stdout),
                        "stderr": sha(p.stderr),
                        "files": {f: d for f, d in seen.items() if f not in entry},
                    }
                    print(name, stage, p.returncode, len(result["files"]), flush=True)
                    if p.returncode:
                        continue
                    report = json.loads(p.stdout)
                    assert report == json.loads(
                        (root / "renders/batch_manifest.json").read_bytes()
                    )
                    (row,) = report["entries"]
                    assert (
                        row["source_sha256"] == digest
                        and row["output_sha256"] == seen["renders/chart.tiff"]
                    )
                    proof = "renders/chart.tiff.probraw.proof.json"
                    assert row["proof_sha256"] == seen[proof]
                    state = json.loads(
                        (root / "sensor/chart.dng.probraw.json").read_bytes()
                    )
                    result["wb"] = {
                        n: state["raw_processing"]["postprocess_kwargs"][n]
                        for n in ("use_auto_wb", "use_camera_wb", "user_wb")
                    }
                    result["recipe"] = {
                        n: state["recipe"][n]
                        for n in ("wb_multipliers", "white_balance_mode")
                    }
                    checks = result["proof"] = {}
                    for reader in ("python", "current"):
                        cmd, reader_env = runtimes[reader]
                        read = call(
                            [
                                *cmd,
                                "verify-proof",
                                proof,
                                "--tiff",
                                "renders/chart.tiff",
                                "--raw",
                                "sensor/chart.dng",
                                "--public-key",
                                "test.pub",
                            ],
                            root,
                            reader_env,
                        )
                        assert (
                            read.returncode == 0
                            and json.loads(read.stdout)["status"] == "ok"
                        )
                        checks[reader] = {
                            "code": read.returncode,
                            "stdout": sha(read.stdout),
                            "stderr": sha(read.stderr),
                        }
                    assert files(root) == seen
    assert digest == sha(original.read_bytes())
    (target / "lotes.json").write_text(
        json.dumps(results, indent=2) + "\n", encoding="utf8", newline="\n"
    )


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 5:
        raise SystemExit("CLI_ANTERIOR CLI_ACTUAL MATERIAL SALIDA_NUEVA")
    run(*(Path(s).resolve() for s in sys.argv[1:]))
