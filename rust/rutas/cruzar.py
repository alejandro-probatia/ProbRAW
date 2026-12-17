"""Repeat the ASCII test with a different ProPhoto profile, changing no installed files."""

import json
import shutil
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

import recorrido
import registrar
import tifffile


def compare(work, probe, profile):
    run = recorrido.run
    expected = registrar.file(profile)
    execute = run.subprocess.run
    with tempfile.TemporaryDirectory(dir=work.parent) as directory:
        other = Path(directory) / "ProPhoto.icm"
        shutil.copyfile(profile, other)
        assert registrar.file(other) == expected

        def controlled(cmd, **kwargs):
            if cmd[0] == run.PROBE:
                kwargs["env"]["PROBRAW_STANDARD_ICC_DIR"] = str(other.parent)
            return execute(cmd, **kwargs)

        with patch.object(run.subprocess, "run", controlled):
            recorrido.replay(work, probe, "rust", "ascii")
        assert registrar.file(other) == expected
    trial = registrar.collect(work, run.CLI)
    assert trial["files"].keys() == set(registrar.EXPORTS)
    for name in trial["files"]:
        image = work / "Sesion" / "02_DRV" / (name + ".tiff")
        with tifffile.TiffFile(image) as f:
            assert registrar.sha(f.pages[0].tags[34675].value) == expected
        proof = registrar.read(image.with_name(image.name + ".probraw.proof.json"))
        assert proof["process"]["icc_profile_sha256"] == expected
    with (work / "cruce.json").open("x", encoding="utf8", newline="\n") as f:
        json.dump(
            {"cli": registrar.file(run.CLI), "icc": expected, "trial": trial},
            f,
            indent=2,
            ensure_ascii=False,
        )
        f.write("\n")


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 4:
        raise SystemExit("DESTINO CONTROLADOR PERFIL")
    compare(*(Path(x).resolve() for x in sys.argv[1:]))
