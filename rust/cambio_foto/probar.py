"""Reproducir la orden de exportar TIFF inmediatamente después de elegir otra foto."""
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import tifffile
from PIL import Image

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
sys.path.insert(0, str(RUST))
from monitor import ejecutar as qa
from archivo_visor import probar as visor
from functional.closure.sensor import make_dng

PLANS = {
    "rapida": [
        dict(name="A", folder="Uno", load=0, export=True, pixels=True),
        dict(name="B", load=1, export=True, pixels=True),
        dict(name="menu", load=0, pick=1, export=True, pixels=True, shot=True),
        dict(name="tecla", load=0, pick=1, export=True, key=True, pixels=True),
        dict(name="boton", load=0, pick=1, export=True, button=True, pixels=True),
        dict(name="doble", load=0, pick=1, export=True, mode="repeat"),
        dict(name="cancelar", load=0, pick=1, export=True, mode="reject"),
        dict(name="abrir", mode="open", key=True),
        dict(name="guardar", export=True, key=True),
    ],
    "cambio": [
        dict(name="otra", folder="Uno", load=0, pick=1, export=True, then=2, shot=True),
        dict(name="volver", load=0, pick=1, export=True, then=2, back=1),
        dict(name="quitar", load=0, pick=1, export=True, mode="clear"),
        dict(name="fallo", load=0, pick=3, export=True, shot=True),
        dict(name="valida", pick=1, export=True),
        dict(name="primer_fallo", folder="Uno", pick=3, export=True),
        dict(name="primera", pick=1, export=True),
        dict(name="segunda", pick=0, export=True),
    ],
    "carpeta": [
        dict(name="salir", folder="Uno", load=0, pick=1, export=True, move="Dos"),
        dict(name="cambio", folder="Uno", load=0, pick=1, export=True, move="Dos", other=1, shot=True),
        dict(name="en_dos", export=True, pixels=True),
        dict(name="en_uno", folder="Uno", pick=1, export=True, pixels=True),
        dict(name="recarga", pick=0, export=True, move="Uno", other=0),
        dict(name="despues", export=True, pixels=True),
    ],
    "lectura": [
        dict(name="pendiente", folder="Uno", load=0, pick=1, decode=True, export=True),
        dict(name="lectura_cambio", load=0, pick=1, export=True, mode="new-read"),
        dict(name="lectura_parar", load=0, pick=1, export=True, mode="stop-read"),
        dict(name="dentro", load=0, mode="inside", export=True),
        dict(name="deseleccion", load=0, mode="leave", export=True),
        dict(name="estable", load=0, export=True),
    ],
    "ajustes": [
        dict(name="edicion", folder="Uno", load=0, pick=1, edit=73, export=True, shot=True, pixels=True),
        dict(name="reabrir", folder="Uno", load=1, export=True, pixels=True),
        dict(name="dos_ediciones", load=0, pick=1, edit=42, export=True, then=2, again=25),
        dict(name="reabrir_B", folder="Uno", load=1, export=True),
        dict(name="reabrir_C", load=2, export=True),
        dict(name="guardar_y_salir", load=0, pick=1, edit=67, move="Dos", other=1),
        dict(name="gemela", export=True),
        dict(name="restaurada", folder="Uno", load=1, export=True),
    ],
    "raster": [
        dict(name="tiff_base", folder="Tomas", load=1, export=True, pixels=True),
        dict(name="tiff_otra", load=2, export=True, pixels=True),
        dict(name="tiff_rapida", load=1, pick=2, export=True, key=True, pixels=True, shot=True),
        dict(name="tiff_rota", load=1, pick=0, export=True),
        dict(name="tiff_cambio", load=1, pick=2, export=True, then=3),
        dict(name="tiff_despues", export=True),
    ],
    "grande": [
        dict(name="ultima", folder="Grande", pick=511, export=True, pixels=True),
        dict(name="salto", pick=0, export=True, then=250, back=509),
        dict(name="penultima", pick=510, export=True, shot=True, pixels=True),
        dict(name="a_raw", pick=1, export=True, move="Dos", other=1),
        dict(name="a_lista", folder="Grande", pick=300, export=True, pixels=True),
    ],
    "formatos": [
        dict(name="png", folder="Fotos", load=0, export=True, pixels=True),
        dict(name="jpg", load=1, export=True, pixels=True),
        dict(name="de_png_a_jpg", load=0, pick=1, export=True, pixels=True),
        dict(name="de_jpg_a_png", load=1, pick=0, export=True, pixels=True),
    ],
    "perfil": [
        dict(name="estandar", session=True, folder="Uno", load=0, export=True),
        dict(name="configurada", chart=True, export=True, shot=True),
        dict(name="siguiente", pick=1, export=True),
    ],
    "beta": [
        dict(name="fija", folder="Uno", load=0, export=True),
        dict(name="menu", pick=1, export=True),
        dict(name="estable", export=True),
        dict(name="rapida", load=0, pick=1, export=True, then=2),
        dict(name="fallida", load=0, pick=3, export=True),
    ],
}


def prepare(dest, name):
    data = dest / "Caso"
    (dest / "Entregas").mkdir(parents=True)
    visor.generate(data)
    if name == "perfil":
        shutil.copyfile(RUST.parent / "testdata/references/colorchecker24_colorchecker2005_d50.json",
                        data / "Carta local.json")
    for d in ("Uno", "Dos"):
        (data / d).mkdir()
        for i, k in enumerate(("A", "B", "C")):
            make_dng(data / d / (k + ".dng"), clipped=bool((i + (d == "Dos")) % 2))
        (data / d / "D.dng").write_bytes(b"broken dng")
    if name == "formatos":
        photos = data / "Fotos"
        photos.mkdir()
        with Image.open(data / "Tomas" / "B ñ.tiff") as image:
            image.convert("RGB").save(photos / "A sin pérdidas.png")
            image.convert("RGB").transpose(Image.Transpose.FLIP_LEFT_RIGHT).save(
                photos / "B cámara.jpg", quality=94, subsampling=0
            )
    if name == "grande":
        large = data / "Grande"
        large.mkdir()
        for n in range(512):
            shutil.copyfile(RUST / "fixtures/images/ramp.tiff", large / f"{n:04}.tiff")
    (data / ".plan").write_text(json.dumps(PLANS[name], ensure_ascii=False), encoding="utf-8")
    return data


def derived(dest, data, work):
    result = {}
    files = dest / "Entregas"
    for path in sorted(files.glob("*.tiff")):
        proof = path.with_name(path.name + ".probraw.proof.json")
        raw = json.loads(proof.read_bytes())
        subject = raw["subject"]["source_raw"]
        source = Path(subject["path_auxiliary"]).resolve(strict=True)
        assert source.is_relative_to(data) and subject["sha256"] == qa.sha(source)
        cmd = [qa.CLI, "verify-proof", proof, "--tiff", path, "--raw", source]
        run = subprocess.run(
            cmd, env=dict(os.environ, PROBRAW_NATIVE_ONLY="1", PROBRAW_HOME=str(work / "verify")),
            cwd=work, capture_output=True, timeout=30, creationflags=subprocess.CREATE_NO_WINDOW,
        )
        checked = json.loads(run.stdout)
        assert run.returncode == 0 and checked["signature_valid"]
        assert checked["output_tiff"]["ok"] and checked["source_raw"]["ok"]
        matrix = tifffile.imread(path)
        result[path.name] = {
            "tiff": qa.sha(path), "proof": qa.sha(proof), "verified": True,
            "source": source.relative_to(data).as_posix(), "original": qa.sha(source),
            "detail": raw["process"]["render_settings"]["detail_adjustments"]["sharpen_amount"],
            "shape": matrix.shape, "dtype": str(matrix.dtype),
            "pixels": hashlib.sha256(matrix.tobytes()).hexdigest(),
        }
    assert len(list(files.glob("*.proof.json"))) == len(result)
    return result


def execute(dest, name, probe):
    data = prepare(dest, name)
    work = dest / "privado"
    work.mkdir()
    original = {p: qa.sha(p) for p in data.rglob("*") if p.is_file() and p.suffix in (".dng", ".tiff", ".png", ".jpg")}
    if probe:
        qa.PROBE = probe / qa.PROBE.name
        for sub in ("native", "c2pa"):
            if not (probe / sub).exists():
                shutil.copytree(qa.CLI.parent / sub, probe / sub)
        os.environ["PATH"] = str(qa.CLI.parent) + os.pathsep + os.environ["PATH"]
    qa.HERE = HERE
    side = "rust" if probe else "python"
    states = qa.launch(work, data, dest, side)
    assert states.keys() == {cmd["name"] for cmd in PLANS[name]}
    assert all(f.is_file() and qa.sha(f) == h for f, h in original.items())
    originals = {p.relative_to(data).as_posix(): h for p, h in sorted(original.items())}
    history = {}
    for p in data.rglob("*.dng.probraw.json"):
        rec = json.loads(p.read_bytes())
        source = p.relative_to(data).as_posix().removesuffix(".probraw.json")
        assert rec["source"]["sha256"] == originals[source]
        history[source] = {
            "outputs": [Path(x["tiff_path"]).name for x in rec.get("outputs", [])],
            "sharpen": rec.get("detail_adjustments", {}).get("sharpen"),
            "source": rec["source"]["sha256"], "sha256": qa.sha(p),
        }
    outputs = derived(dest, data, work)
    if side == "python":
        # A Python traceback can contain a user name and local absolute paths.
        for state in states.values():
            state["errors"] = [s.strip().splitlines()[-1] for s in state["errors"] if s.strip()]
    report = {
        "states": qa.clean(states, dest), "outputs": outputs, "history": history, "originals": originals,
        "side": side, "cli": qa.sha(qa.CLI),
        "screens": {p.name: visor.picture(p) for p in sorted(dest.glob("*.png"))},
    }
    if probe:
        report.update(probe=qa.sha(qa.PROBE), desktop=qa.sha(Path(os.environ["PROBRAW_NATIVE_GUI"])))
    (dest / "resultado.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    print(name, [(k, v["source"], v["detail"]) for k,v in outputs.items()], flush=True)


if __name__ == "__main__":
    if not __debug__ or os.name != "nt" or len(sys.argv) < 3:
        raise SystemExit("SALIDA SONDA [PRUEBAS] o SALIDA --beta")
    dest = Path(sys.argv[1]).resolve()
    probe = None if sys.argv[2] == "--beta" else Path(sys.argv[2]).resolve(strict=True)
    for name in (sys.argv[3:] or [k for k in PLANS if k != "beta"]) if probe else ["beta"]:
        execute(dest / name, name, probe)
