"""Trace the five DNGs through native develop before and after the tone curve."""

import json
import os
import subprocess
import sys
from pathlib import Path

import registrar
import tifffile


def stages(session, cli, dest):
    dest.mkdir(parents=True)
    records = {"cli": registrar.file(cli), "scenes": {}}
    for k in registrar.EXPORTS:
        (raw,) = session.rglob(k + ".dng")
        proof = registrar.read(session / "02_DRV" / (k + ".tiff.probraw.proof.json"))[
            "process"
        ]
        original = proof["recipe_parameters"]
        item = {"source": registrar.file(raw), "recipe": proof["recipe_sha256"]}
        records["scenes"][k] = item
        for label in ("curva", "lineal"):
            folder = dest / k / label
            folder.mkdir(parents=True)
            values = dict(original)
            if label == "lineal":
                values["tone_curve"] = "linear"
            settings = folder / "recipe.json"
            settings.write_bytes(json.dumps(values, sort_keys=True).encode())
            path = folder / "out.tiff"
            audit = folder / "camera.tiff"
            fallback = folder / "trace"
            fallback.touch()
            p = subprocess.run(
                [
                    cli,
                    "develop",
                    raw,
                    "--recipe",
                    settings,
                    "--out",
                    path,
                    "--audit-linear",
                    audit,
                ],
                cwd=folder,
                env=dict(
                    os.environ,
                    PROBRAW_NATIVE_ONLY="1",
                    PROBRAW_HOME=str(dest / "home"),
                    RUST_ANYTHING_FALLBACK_LOG=str(fallback),
                ),
                capture_output=True,
                timeout=90,
                check=False,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            assert p.returncode == 0 and not p.stderr and not fallback.read_bytes(), (
                p.returncode,
                p.stderr[:250],
            )
            row = {
                "recipe": registrar.file(settings),
                "code": p.returncode,
                "stdout": registrar.sha(p.stdout),
                "stderr": registrar.sha(p.stderr),
            }
            for key, file in (("camera", audit), ("image", path)):
                with tifffile.TiffFile(file) as t:
                    assert 34675 not in t.pages[0].tags
                    a = t.pages[0].asarray()
                    assert a.dtype.name == "uint16" and a.shape == (480, 720, 3)
                    row[key] = {
                        "file": registrar.file(file),
                        "pixels": registrar.sha(a.tobytes()),
                    }
            item[label] = row
            print(
                k,
                label,
                row["camera"]["pixels"][:10],
                row["image"]["pixels"][:10],
                flush=True,
            )
        assert item["source"] == registrar.file(raw)
    with (dest / "etapas.json").open("x", encoding="utf8", newline="\n") as f:
        json.dump(records, f, indent=2)
        f.write("\n")


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 4:
        raise SystemExit("SESION CONSOLA DESTINO")
    stages(*(Path(p).resolve() for p in sys.argv[1:]))
