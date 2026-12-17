"""Store, reload and retune a policy across real signed batch processes."""

import json
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parents[1] / "src")]
from paralelismo.probar import prepare, sha, snapshot
from recorridos.material import autonomous, call, environment

from probraw.performance import CONFIGURED_ENV_KEYS
from probraw.provenance.probraw_proof import generate_ed25519_identity


def main(cli, out):
    report = {"cli": sha(cli), "cases": {}}
    with tempfile.TemporaryDirectory(prefix="tiff-") as tmp:
        work = Path(tmp)
        env = autonomous(environment(work, cli))
        for key in CONFIGURED_ENV_KEYS:
            env.pop(key, None)
        log = work / "log"
        policy = work / "performance.json"
        env.update(
            PROBRAW_PERFORMANCE_CONFIG=str(policy),
            PROBRAW_BATCH_MEMORY_RESERVE_MB="1",
            PROBRAW_BATCH_WORKER_RAM_MB="1",
            RUST_ANYTHING_FALLBACK_LOG=str(log),
        )
        key = work / "key"
        pub = work / "public"
        generate_ed25519_identity(private_key_path=key, public_key_path=pub)
        prepare(work, "tiff", env)
        src = work / "original"
        for letter in "def":
            shutil.copyfile(src / "a.tiff", src / (letter + ".tiff"))
        expected = snapshot(src)

        def launch(*args, **options):
            result = call([cli, *args], work, env | options)
            assert result.returncode == 0 and not result.stderr, (
                args[0],
                result.returncode,
                result.stderr[:230],
            )
            return json.loads(result.stdout)

        def test(name, mode=None, **settings):
            if mode:
                saved = launch("tune-performance", "--mode", mode, "--path", policy)
                assert (
                    saved["policy"] == json.loads(policy.read_bytes())["policy"]
                    and saved["policy"]["mode"] == mode
                )
            digest = sha(policy)
            active = launch("tune-performance", **settings)
            status = active["active_policy"]
            target = work / name
            profile = target / "_profiles/sRGB.icm"
            profile.parent.mkdir(parents=True)
            shutil.copyfile(cli.parent / "tools/argyll/ref/sRGB.icm", profile)
            launch(
                "batch-develop",
                "original",
                "--out",
                name,
                "--recipe",
                "recipe.json",
                "--no-c2pa",
                "--proof-key",
                key,
                "--proof-public-key",
                pub,
                "--tiff-compression",
                "zip",
                **settings,
            )
            assert sha(policy) == digest and expected == snapshot(src)
            budget = status["usable_cpus"] // min(
                len(expected), status["batch_worker_cap"]
            )
            entries = []
            for original in sorted(src.glob("*.tiff")):
                image = target / original.name
                proof = target / (original.name + ".probraw.proof.json")
                signed = json.loads(proof.read_bytes())
                workers = signed["process"]["render_settings"]["context"][
                    "tiff_maxworkers"
                ]
                assert workers == budget
                check = launch(
                    "verify-proof",
                    proof,
                    "--raw",
                    original,
                    "--tiff",
                    image,
                    "--public-key",
                    pub,
                )
                assert check["status"] == "ok"
                entries.append(
                    {
                        "image": sha(image),
                        "linear": sha(
                            target
                            / "_linear_audit"
                            / (original.stem + ".scene_linear.tiff")
                        ),
                        "signed": sha(proof),
                        "verified": True,
                        "threads": workers,
                    }
                )
            assert len(entries) == 6
            print(
                name,
                status["mode"],
                status["batch_worker_cap"],
                budget,
                len(entries),
                flush=True,
            )
            report["cases"][name] = {
                "active": status,
                "loaded": active["configured_policy_loaded"],
                "saved": digest,
                "images": entries,
            }

        test("conservative", "conservative")
        test("override", PROBRAW_BATCH_NATIVE_THREADS="16")
        test(
            "forced", PROBRAW_BATCH_NATIVE_THREADS="16", PROBRAW_PERFORMANCE_FORCE="yes"
        )
        test("disabled", PROBRAW_DISABLE_PERFORMANCE_CONFIG="true")
        test("balanced", "balanced")
        test("restore", "conservative")
        assert log.read_bytes() == b""
    out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Se necesitan aserciones")
    main(Path(sys.argv[1]).resolve(strict=True), Path(sys.argv[2]))
