"""Comparar Abrir imagen, selección, visor, PNG y TIFF bajo la misma configuración."""
import json
import os
from pathlib import Path
import shutil
import sys

from PIL import Image
import tifffile

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
sys.path.insert(0, str(RUST))
from cambio_foto import probar as base
from cambio_foto.contrastar import colors, sha

FILES = {"tiff": "Fotos/A normal.tiff", "png": "Fotos/B sin pérdidas.png",
         "jpg": "Fotos/C cámara.jpg", "rampa": "Fotos/D 16 bits.tiff", "dng": "Uno/B.dng"}


def open_image(label, path):
    return dict(name=label, mode="open", key=True, open=path, pixels=True)


def save(label, **kwargs):
    return dict(name=label, export=True, pixels=True, **kwargs)


def png(label, **kwargs):
    return dict(name=label, mode="png", pixels=True, **kwargs)


def paths(name):
    file = FILES[name]
    return [
        open_image("abrir", file),
        png("png_menu"),
        save("menu", shot=name == "tiff"),
        dict(name="tira", folder=file.split("/")[0], load=1 if name == "dng" else list(FILES).index(name), pixels=True),
        png("png_tira"),
        save("miniatura", shot=name == "tiff"),
        open_image("repetir", file),
        save("reabierta"),
    ]


PLANS = {name: paths(name) for name in FILES}
PLANS["receta"] = [
    dict(name="directa", direct=FILES["tiff"], recipe="lineal.yml", pixels=True),
    png("vista_lineal"),
    save("salida_lineal"),
    dict(name="con_ev", direct=FILES["tiff"], recipe="menos_uno.yml", pixels=True),
    png("vista_oscura"),
    save("salida_oscura"),
    dict(name="sin_receta", folder="Fotos", load=0, pixels=True),
    save("sin_ev"),
]
PLANS["historial"] = [
    save("base", folder="Fotos", load=0),
    png("claro", ev=1.0, shot=True),
    save("uno"),
    png("restaurar", undo=True),
    save("cero"),
    png("repetir", redo=True),
    save("otra_vez"),
    save("otra_foto", load=1),
]
PLANS["cambio"] = [
    open_image("abrir", "Tmp/A.tiff"),
    save("inicial", edit=70),
    save("cambiar", replace="Tmp/A.tiff", by="Tmp/B.tiff"),
    save("restaurada"),
    dict(name="abrir_tira", folder="Tmp", load=0, pixels=True),
    save("tira_cambio", replace="Tmp/A.tiff", by="Tmp/B.tiff"),
    save("tira_reparada"),
    open_image("comprobar_b", "Tmp/B.tiff"),
    dict(open_image("sustituta", "Tmp/A.tiff"), replace="Tmp/A.tiff", by="Tmp/B.tiff", shot=True),
    open_image("recuperar", "Tmp/A.tiff"),
    save("recuperada"),
]
PLANS["detalles"] = [
    save("antes", folder="Fotos", load=0),
    save("nitidez", edit=73),
    open_image("cambiar", FILES["jpg"]),
    save("limpia"),
    open_image("regreso", FILES["tiff"]),
    save("volver"),
    save("reinicio", folder="Fotos", load=0),
]

PLANS["curva"] = [
    open_image("inicio", FILES["tiff"]),
    save("ninguna"),
    png("vista_srgb", curve=1),
    save("srgb"),
    png("vista_ev", ev=-1),
    save("ev"),
    save("lineal", curve=0),
    save("miniatura", folder="Fotos", load=0),
    png("visor_curva", curve=1),
    save("curva_tira"),
    save("curva_tira_ev", ev=-1),
    save("lineal_tira", curve=0),
]
PLANS["perfil"] = [
    dict(name="foto", direct=FILES["tiff"], recipe="estandar.yml", pixels=True),
    png("vista"),
    save("estandar"),
    save("variante", ev=1),
    save("sin_cambio", undo=True),
    save("volver", redo=True),
    open_image("borrar", FILES["png"]),
    save("sin_receta"),
]

PLANS["importar"] = [
    save("inicial", folder="Fotos", load=0),
    save("importada", **{"import": "estandar.yml"}, shot=True),
    png("vista_importada"),
    save("antes", undo=True),
    save("despues", redo=True),
    save("otra", load=1),
]
PLANS["espacios"] = [
    save("inicial", folder="Fotos", load=0),
    save("srgb", space="sRGB", shot=True),
    save("adobe", space="Adobe RGB"),
    save("anterior", undo=True),
    save("avanzar", redo=True),
    save("prophoto", space="ProPhoto RGB"),
]

for label, apply in [("con", True), ("sin", False)]:
    PLANS[label] = [
        save("base", session=True, folder="Fotos", load=0),
        save("editada", ev=-1),
        dict(name="lote", mode="batch", apply=apply, shot=True),
    ]

original_prepare = base.prepare


def prepare(dest, name):
    data = original_prepare(dest, name)
    if name in ("con", "sin"):
        (dest / "Lote/Entregas").mkdir(parents=True)
    fotos = data / "Fotos"
    fotos.mkdir()
    with Image.open(data / "Tomas" / "B ñ.tiff") as image:
        rgb = image.convert("RGB")
        rgb.save(data / FILES["tiff"])
        rgb.save(data / FILES["png"])
        rgb.save(data / FILES["jpg"], quality=95, subsampling=0)
        if name == "cambio":
            (data / "Tmp").mkdir()
            rgb.save(data / "Tmp/A.tiff")
            rgb.transpose(Image.Transpose.FLIP_LEFT_RIGHT).save(data / "Tmp/B.tiff")
    shutil.copyfile(RUST / "fixtures/images/ramp.tiff", data / FILES["rampa"])
    config = (RUST.parent / "testdata/recipes/scientific_recipe.yml").read_text("utf8")
    (data / "lineal.yml").write_text(config, encoding="utf8")
    standard = (config.replace("output_space: scene_linear_camera_rgb", "output_space: srgb")
                .replace("output_linear: true", "output_linear: false")
                .replace("profiling_mode: true", "profiling_mode: false")
                .replace("mode: linear", "mode: srgb"))
    (data / "estandar.yml").write_text(standard, encoding="utf8")
    (data / "menos_uno.yml").write_text(
        config.replace("exposure_compensation: 0.0", "exposure_compensation: -1.0"), encoding="utf8"
    )
    return data


def measurements(dest):
    path = dest / "resultado.json"
    d = json.loads(path.read_bytes())
    views, values = {}, {}
    for file in sorted((dest / "Entregas").glob("*.png")):
        views[file.stem] = {**base.visor.picture(file), "sha256": sha(file.read_bytes())}
    for name, result in d["outputs"].items():
        file = dest / "Entregas" / name
        proof = json.loads(file.with_name(name + ".probraw.proof.json").read_bytes())
        proc = proof["process"]
        opts = proc["recipe_parameters"]
        with tifffile.TiffFile(file) as t:
            profile = t.pages[0].tags[34675].value
            matrix = t.pages[0].asarray()
            assert sha(profile) == proc["icc_profile_sha256"] and sha(matrix.tobytes()) == result["pixels"]
        frame = dest / (file.stem + "-srgb.png")
        if not frame.is_file():
            frame = dest / (file.stem + "-visor.png")
        values[file.stem] = dict(
            ev=opts["exposure_compensation"], curve=opts["tone_curve"], space=opts["output_space"],
            icc=sha(profile), recipe=proc["recipe_sha256"], signed=proof["c2pa"]["embedded"],
            rgb=colors(file, dest / "Caso" / result["source"], matrix, profile, frame),
        )
    if (dest / "Lote").is_dir():
        d["batch"] = base.derived(dest / "Lote", dest / "Caso", dest / "privado")
        for key, batch in d["batch"].items():
            record = json.loads((dest / "Lote/Entregas" / (key + ".probraw.proof.json")).read_bytes())
            controls = record["process"]["recipe_parameters"]
            batch.update(ev=controls["exposure_compensation"], curve=controls["tone_curve"],
                         space=controls["output_space"], icc=record["process"]["icc_profile_sha256"])
        print("COLA", [(k, v["pixels"][:10], v["ev"]) for k, v in d["batch"].items()])
    d.update(png=views, metrics=values)
    path.write_text(json.dumps(d, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    for n, result in values.items():
        rgb = result["rgb"]
        print(n, result["ev"], result["curve"], rgb["high_byte"]["mean"],
              rgb.get("decoded", {}).get("maximum"), flush=True)


if __name__ == "__main__":
    if not __debug__ or os.name != "nt" or len(sys.argv) < 3:
        raise SystemExit("SALIDA SONDA [PRUEBAS]")
    base.HERE, base.PLANS, base.prepare = HERE, PLANS, prepare
    destination = Path(sys.argv[1]).resolve()
    probe = None if sys.argv[2] == "--beta" else Path(sys.argv[2]).resolve(strict=True)
    if not probe:
        # The beta offers strip selection and PNG. Call its original single
        # develop handler as in the previous tests, without simulating a menu it lacks.
        base.PLANS = {key: paths(key)[3:6] for key in FILES}
    for scenario in sys.argv[3:] or base.PLANS:
        base.execute(destination / scenario, scenario, probe)
        measurements(destination / scenario)
