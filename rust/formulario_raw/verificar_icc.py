"""Compare implicit and explicit ICC selection in a relocated installation."""

import hashlib
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

import numpy as np
import tifffile

RUST = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RUST))
from distribucion.aislar import EXT, WIN, execute, settings, sha
from functional.closure.sensor import make_dng


def run(previous, current, out):
    out.mkdir(parents=True)
    with tempfile.TemporaryDirectory(prefix="Imagen ñ ", dir=out) as temp:
        root = Path(temp)
        work = root / "trabajo"
        work.mkdir()
        installed = root / "Aplicación portátil"
        shutil.copytree(current, installed)
        cli = installed / ("probraw" + EXT)
        old = installed / ("probraw-anterior" + EXT)
        shutil.copyfile(previous / ("probraw" + EXT), old)
        old.chmod(0o700)
        profiles = installed / "tools/argyll/ref"
        env = settings(root)
        env.update(PATH=str(work), C2PA_TIMESTAMP_URL="http://127.0.0.1:1/stamp")
        if WIN:
            env["PATH"] += os.pathsep + str(Path(env["SYSTEMROOT"]) / "System32")
        assert not any(
            shutil.which(tool, path=env["PATH"])
            for tool in ["python", "colprof", "cctiff", "xicclu"]
        )
        result = {"previous": sha(old), "cli": sha(cli), "cases": {}}
        for space, file, curve in [
            ("prophoto_rgb", "ProPhoto.icm", "gamma:1.8"),
            ("srgb", "sRGB.icm", "srgb"),
            ("adobe_rgb", "ClayRGB1998.icm", "gamma:2.2"),
        ]:
            reference = profiles / file
            original = sha(reference)
            cases = {}
            result["cases"][space] = cases
            for label, binary, explicit in [
                ("previous", old, False),
                ("current", cli, False),
                ("prior_explicit", old, True),
                ("explicit", cli, True),
            ]:
                run = work / space / label
                source = run / "sensor"
                source.mkdir(parents=True)
                dng = source / "Carta.dng"
                make_dng(dng)
                before = sha(dng)
                (run / "receta.json").write_text(
                    json.dumps(
                        {
                            "output_space": space,
                            "output_linear": False,
                            "profiling_mode": False,
                            "tone_curve": curve,
                        }
                    ),
                    encoding="utf8",
                )
                opts = dict(env)
                if explicit:
                    opts["PROBRAW_STANDARD_ICC_DIR"] = str(profiles)
                trial = execute(
                    [
                        binary,
                        "batch-develop",
                        "sensor",
                        "--out",
                        "salida",
                        "--recipe",
                        "receta.json",
                        "--workers",
                        "1",
                        "--no-c2pa",
                    ],
                    opts,
                    run,
                )
                assert sha(dng) == before and sha(reference) == original
                data = {
                    "source": before,
                    "packaged": original,
                    "exit": trial.returncode,
                }
                cases[label] = data
                dest = run / "salida"
                print(
                    space,
                    label,
                    trial.returncode,
                    trial.stderr.decode("utf8", "replace")[:125],
                    [p.name for p in dest.glob("*")],
                    flush=True,
                )
                if not trial.returncode:
                    path = dest / "Carta.tiff"
                    with tifffile.TiffFile(path) as t:
                        page = t.pages[0]
                        data["icc"] = hashlib.sha256(page.tags[34675].value).hexdigest()
                        data["shape"] = list(page.shape)
                        assert page.dtype == np.uint16
                    data["tiff"] = sha(path)
                    data["linear"] = sha(
                        dest / "_linear_audit" / "Carta.scene_linear.tiff"
                    )
                    data["files"] = sorted(
                        p.relative_to(dest).as_posix()
                        for p in dest.rglob("*")
                        if p.is_file()
                    )
                    data["stored"] = json.loads(
                        (source / "Carta.dng.probraw.json").read_bytes()
                    )["color_management"]["icc_profile_sha256"]
                    (profile,) = (dest / "_profiles").iterdir()
                    data["profile"] = sha(profile)
                    assert data["profile"] == data["stored"] == data["icc"]
                    if not (space == "adobe_rgb" and profile.name != file):
                        assert original == data["profile"]
                    data["name"] = profile.name
                    check = execute(
                        [
                            binary,
                            "verify-proof",
                            "salida/Carta.tiff.probraw.proof.json",
                            "--tiff",
                            "salida/Carta.tiff",
                            "--raw",
                            "sensor/Carta.dng",
                        ],
                        opts,
                        run,
                    )
                    print(
                        "proof",
                        check.returncode,
                        check.stdout[:100],
                        check.stderr[:100],
                        flush=True,
                    )
                    data["checked"] = check.returncode
                    assert data["source"] == sha(dng) and not check.returncode
                else:
                    assert (
                        label == "previous"
                        and trial.returncode == 125
                        and not list(dest.rglob("*.tiff"))
                    )
            assert cases["current"] == cases["explicit"] == cases["prior_explicit"]
    (out / "perfiles.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf8", newline="\n"
    )


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 4:
        raise SystemExit("PAQUETE_ANTERIOR PAQUETE_NUEVO SALIDA")
    run(*(Path(p).resolve() for p in sys.argv[1:]))
