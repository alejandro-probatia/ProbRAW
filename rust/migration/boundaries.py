"""Measure what the desktop still cannot request from the native-only CLI."""

import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [
    str(HERE.parent / "functional"),
    str(HERE.parent / "functional/closure"),
]
import paths
from battery import identity, settings
from sensor import make_dng


def run(out):
    cli, _desktop, info = identity()
    out.mkdir(parents=True, exist_ok=True)
    plan = {name: args for name, args, _ in paths.plan(False)}
    info["cases"] = {}
    for name in (
        "automatic_dng",
        "automatic_holdout",
        "automatic_split",
        "automatic_excess",
        "automatic_minimum",
        "batch_c2pa",
        "invalid_raw_options",
        "pack_gpl2",
        "pack_gpl3",
    ):
        with tempfile.TemporaryDirectory(dir=out) as t:
            root = Path(t)
            work = root / "input"
            work.mkdir()
            paths.prepare(work)
            if name.startswith("automatic_"):
                (work / "charts/chart.tiff").unlink()
                make_dng(work / "charts/chart.dng")
                args = list(plan["auto-batch"])
                if name in {"automatic_split", "automatic_excess"}:
                    # If this last capture leaks into training, reading it fails.
                    (work / "charts/z-reserved.dng").write_bytes(b"not a valid DNG")
                    if name == "automatic_split":
                        make_dng(work / "charts/second.dng")
                if name in {"automatic_holdout", "automatic_split", "automatic_excess"}:
                    count = "9" if name == "automatic_excess" else "1"
                    args += ["--validation-holdout-count", count]
                if name == "automatic_minimum":
                    args += ["--min-confidence", "0"]
            elif name == "batch_c2pa":
                args = [word for word in plan["generic"] if word != "--no-c2pa"]
            else:
                make_dng(work / "input.dng")
                if name.startswith("pack_"):
                    import rawpy

                    if rawpy.flags["DEMOSAIC_PACK_" + name[-4:].upper()]:
                        continue
                    (work / "bad.json").write_text(
                        json.dumps(
                            {
                                "demosaic_algorithm": "amaze"
                                if name.endswith("3")
                                else "vcd"
                            }
                        ),
                        encoding="utf8",
                    )
                args = [
                    "develop",
                    "input.dng",
                    "--recipe",
                    "bad.json",
                    "--out",
                    "unsupported.tiff",
                ]
            env = settings(root)
            env.update(
                PROBRAW_NATIVE_ONLY="1",
                RUST_ANYTHING_FALLBACK_LOG=str(root / "blocked.log"),
            )
            before = paths.snapshot(work)
            process = subprocess.run(
                [cli, *args],
                cwd=work,
                env=env,
                capture_output=True,
                timeout=200,
                check=False,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            if process.returncode == 2:
                print(process.stderr.decode(errors="replace")[:320])
            after = paths.snapshot(work)
            untouched = all(after.get(k) == v for k, v in before.items())
            result = {
                "exit": process.returncode,
                "args": args,
                "originals_unchanged": untouched,
                "new_files": sorted(set(after) - set(before)),
            }
            if name in {
                "automatic_dng",
                "automatic_holdout",
                "automatic_split",
                "automatic_excess",
                "invalid_raw_options",
                "pack_gpl2",
                "pack_gpl3",
            }:
                if name.startswith("automatic_"):
                    (work / "work").rename(root / "native")
                assert paths.snapshot(work) == before
                reference = subprocess.run(
                    [sys.executable, "-m", "probraw", *args],
                    cwd=work,
                    env=settings(root),
                    capture_output=True,
                    timeout=200,
                    check=False,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
                result["reference_exit"] = reference.returncode
                result["identical"] = (
                    reference.returncode == process.returncode
                    and reference.stdout == process.stdout
                    and reference.stderr == process.stderr
                    and paths.snapshot(work) == after
                )
                print("Comparación", name, result["identical"])
                if not result["identical"]:
                    print(
                        reference.stderr.decode(errors="replace")[:320],
                        [
                            k
                            for k, v in after.items()
                            if paths.snapshot(work).get(k) != v
                        ],
                    )
            info["cases"][name] = result
            print(name, process.returncode, len(result["new_files"]), untouched)
            assert untouched
            if process.returncode == 125:
                assert before == after
    (out / "boundaries.json").write_text(
        json.dumps(info, indent=2) + "\n", encoding="utf8", newline="\n"
    )


if __name__ == "__main__":
    if sys.flags.optimize:
        raise SystemExit("Ejecutar sin -O")
    run(Path(sys.argv[1]).resolve())
