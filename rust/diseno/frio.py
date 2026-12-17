"""Independent cold ICC runs and direct retries on disposable copies of synthetic samples."""

import json
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "informes"))
from medir import RECIPE, SAMPLES, call, environment, hashes, identify, sha


def run(cli, base, out, side):
    out.mkdir(parents=True)
    env = environment(out, cli)
    assert "ICC_ARGYLL_COLPROF_ARGS" not in env
    cache = Path(env["PROBRAW_ARGYLL_CACHE_DIR"]) / "colprof"
    assert not cache.exists()
    initial = hashes(base / "project/data")
    record = {
        "cli": sha(cli.read_bytes()),
        "first": side,
        "samples": initial["samples.json"],
        "runs": {},
    }

    def save():
        (out / "cold.json").write_text(
            json.dumps(record, indent=2) + "\n", encoding="utf-8", newline="\n"
        )

    for case in ["conflict", "valid", "shared"]:
        engines = (
            [side]
            if case == "conflict"
            else [side, "python" if side == "rust" else "rust"]
        )
        for engine in engines:
            prefix, settings = identify(engine, cli, env)
            folder = out / case / engine
            folder.mkdir(parents=True)
            (folder / "data").mkdir()
            for filename in (SAMPLES, RECIPE):
                original = base / "project" / filename
                target = folder / filename
                shutil.copyfile(original, target)
                assert not target.samefile(original)
                assert sha(target.read_bytes()) == initial[target.name]
            assert (folder / RECIPE).read_bytes().strip() == b"{}"
            report = {
                "conflict": SAMPLES,
                "valid": "informe.json",
                "shared": "destino.profile.json",
            }[case]
            args = [
                "build-profile",
                SAMPLES,
                "--recipe",
                RECIPE,
                "--report",
                report,
                "--out",
                "destino.icc",
            ]
            before = hashes(folder)
            cold = not cache.exists()
            start = time.monotonic()
            print(case, engine, cold, flush=True)
            p = call([*prefix, *args], folder, settings, timeout=7200)
            elapsed = round(time.monotonic() - start, 3)
            after = hashes(folder)
            row = {
                "args": args,
                "before": before,
                "after": after,
                "code": p.returncode,
                "stdout": sha(p.stdout),
                "stderr": sha(p.stderr),
                "seconds": elapsed,
                "cache_before_empty": cold,
                "cached": hashes(cache),
            }
            record["runs"][case + "-" + engine] = row
            (folder.parent / (engine + ".stdout")).write_bytes(p.stdout)
            (folder.parent / (engine + ".stderr")).write_bytes(p.stderr)
            print(
                case,
                engine,
                p.returncode,
                elapsed,
                len(row["cached"]),
                p.stderr[-130:],
                flush=True,
            )
            save()
            if engine == "rust" and case != "valid":
                assert p.returncode == 2 and before == after
            else:
                assert (
                    p.returncode == 0 and after["destino.icc"] in row["cached"].values()
                )
                assert json.loads(p.stdout) == json.loads(
                    (folder / report).read_bytes()
                )
    assert hashes(base / "project/data") == initial


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 5 or sys.argv[4] not in ("python", "rust"):
        raise SystemExit("CLI MATERIALES CARPETA_NUEVA python|rust")
    run(
        Path(sys.argv[1]).resolve(strict=True),
        Path(sys.argv[2]).resolve(strict=True),
        Path(sys.argv[3]).resolve(),
        sys.argv[4],
    )
