"""Exercise default profile publication on separate synthetic measurements.

The optional cache must come from the same measurements, tool and flags. Keep
its original filename and verify the generated ICC against its exact contents.
"""

import json
import shutil
import sys
import tempfile
from pathlib import Path

from medir import call, environment, hashes, identify, sha


def trial(cli, out, cache=None):
    samples = Path(__file__).with_name("agregadas.json")
    digest = sha(samples.read_bytes())
    assert len(json.loads(samples.read_bytes())["samples"]) == 24
    output = {"inputs": digest, "cli": sha(cli.read_bytes()), "cases": {}}
    out.mkdir(parents=True)
    with tempfile.TemporaryDirectory(dir=out) as temp:
        root = Path(temp)
        env = environment(root, cli)
        assert "ICC_ARGYLL_COLPROF_ARGS" not in env
        directory = Path(env["PROBRAW_ARGYLL_CACHE_DIR"]) / "colprof"
        if cache is not None:
            assert cache.suffix == ".icc" and len(bytes.fromhex(cache.stem)) == 32
            directory.mkdir(parents=True)
            shutil.copyfile(cache, directory / cache.name)
        for name, report in [
            ("valid", "resultado.json"),
            ("input", "muestras.json"),
            ("shared", "camara.profile.json"),
        ]:
            for side in ("python", "actual"):
                prefix, settings = identify(side, cli, env)
                work = root / name / side
                work.mkdir(parents=True)
                shutil.copyfile(samples, work / "muestras.json")
                (work / "receta.json").write_bytes(b"{}")
                before = hashes(work)
                args = [
                    "build-profile",
                    "muestras.json",
                    "--recipe",
                    "receta.json",
                    "--report",
                    report,
                    "--out",
                    "camara.icc",
                ]
                p = call(
                    [*prefix, *args],
                    work,
                    settings,
                    timeout=3600 if cache is None else 90,
                )
                after = hashes(work)
                if p.returncode == 0:
                    assert (work / "camara.icc").is_file()
                    meta = json.loads((work / report).read_bytes())["metadata"]
                    assert meta["argyll_profile_model_flag"] == "-al"
                    if cache is not None:
                        assert after["camara.icc"] == sha(cache.read_bytes())
                row = {
                    "code": p.returncode,
                    "args": args,
                    "before": before,
                    "after": after,
                    "stdout": sha(p.stdout),
                    "stderr": sha(p.stderr),
                }
                output["cases"].setdefault(name, {})[side] = row
                print(
                    name,
                    side,
                    p.returncode,
                    before["muestras.json"] != after["muestras.json"],
                    p.stderr[-145:],
                    flush=True,
                )
        output["cache"] = hashes(directory)
        assert len(output["cache"]) == 1
    assert sha(samples.read_bytes()) == digest
    (out / "perfil.json").write_text(
        json.dumps(output, indent=2) + "\n", encoding="utf8", newline="\n"
    )


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) not in (3, 4):
        raise SystemExit("CLI DIRECTORIO_NUEVO [ICC_DE_CACHE]")
    trial(
        Path(sys.argv[1]).resolve(strict=True),
        Path(sys.argv[2]).resolve(),
        Path(sys.argv[3]).resolve(strict=True) if len(sys.argv) == 4 else None,
    )
