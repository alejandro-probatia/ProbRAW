"""Verify a camera ICC, cropped RAW and the TIFF, profile and Proof from Ctrl+R."""

import argparse
import json
import os
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from aplicar import acciones
from visor import abrir

STATES = ["abierta", "calibracion", *abrir.STATES[1:], "recuperada"]
ACTIVATE = False
LINK = False
GENERIC = False
BATCHES = abrir.BATCHES
ICC = HERE / "carta.icc"
NAME = "Cámara de ensayo.icc"
KEY = "prueba-carta"


def camera(recipe):
    recipe.update(
        output_space="scene_linear_camera_rgb", output_linear=True, tone_curve="linear"
    )


def fixture(root, manual):
    originals = abrir.fixture(root, manual)
    (root / ".qa-camara").touch()
    folder = root / "00_configuraciones"
    path = folder / "profiles" / NAME
    path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ICC, path)
    os.utime(path, ns=(1797336000000000000,) * 2)
    rel = path.relative_to(root).as_posix()
    session = folder / "session.json"
    proj = json.loads(session.read_bytes())
    proj["metadata"]["created_at"] = proj["metadata"]["updated_at"] = (
        "2026-03-19T13:04:05+00:00"
    )
    state = proj["state"]
    icc = {
        "id": KEY,
        "name": "Cámara de prueba",
        "path": rel,
        "source": "generated",
        "status": "validated",
        "created_at": "2026-03-19T13:04:05+00:00",
        "updated_at": "2026-03-19T13:04:05+00:00",
    }
    state.update(icc_profiles=[icc], active_icc_profile_id=KEY)
    profile = state["development_profiles"][1]
    if not manual or LINK:
        profile.update(
            icc_profile_path=rel,
            kind="chart",
            profile_type="advanced",
            profile_status="validated",
        )
        icc.update(
            development_profile_id="B",
            development_profile_path=profile["manifest_path"],
        )
        manifest = root / profile["manifest_path"]
        settings = json.loads(manifest.read_bytes())
        settings.update(
            icc_profile_path=rel,
            kind="chart",
            profile_type="advanced",
            profile_status="validated",
        )
        camera(settings["recipe"])
        acciones.write_json(manifest, settings)
    originals[path] = acciones.sha(path)
    if LINK:
        (root / ".qa-vincular").touch()
    if GENERIC:
        (root / ".qa-generico").touch()
    if ACTIVATE:
        (root / ".qa-activar").touch()
        state["active_icc_profile_id"] = ""
        acciones.write_json(session, proj)
        return originals
    acciones.write_json(session, proj)
    edits = root / "01_ORG/01_Muestra.dng.probraw.json"
    data = json.loads(edits.read_bytes())
    if not manual:
        data["development_profile"].update(kind="chart", profile_type="advanced")
    data["color_management"] = {
        "mode": "camera_rgb_with_input_icc",
        "icc_profile_role": "session_input_icc",
        "icc_profile_path": rel,
        "icc_profile_sha256": acciones.sha(path),
    }
    camera(data["recipe"])
    acciones.write_json(edits, data)
    return originals


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O")
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("out", type=Path)
    mode = args.add_mutually_exclusive_group()
    for flag in ("manual", "activar", "vincular", "generico"):
        mode.add_argument("--" + flag, action="store_true")
    options = args.parse_args()
    if options.generico:
        GENERIC = True
        options.manual = True
        STATES.insert(2, "estandar")
    if options.activar or options.vincular:
        LINK = options.vincular
        ACTIVATE = True
        options.manual = True
        STATES.insert(2, "activada")
    acciones.ejecutar.HERE = HERE
    from recoger import write

    out = options.out.resolve()
    code = acciones.compare(out, options.manual, sys.modules[__name__])
    evidence = write(out)
    differences = any(v["pixels"] for v in evidence["buffers"].values())
    for docs in evidence["stages"].values():
        for doc in docs.values():
            if (
                doc["rust"]["sha256"] != doc["python"]["sha256"]
                or doc["rust"]["sha256"] != doc["control"]["sha256"]
            ):
                differences = True
    raise SystemExit(int(bool(code or differences)))
