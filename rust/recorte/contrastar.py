"""Control independiente del visor, geometría en las pruebas firmadas y RGB de cada TIFF."""

import json
import math
from hashlib import sha256
from pathlib import Path

import cv2
import numpy as np
import tifffile
from PIL import Image

HERE = Path(__file__).resolve().parent
DATA = HERE / "results"
DNG = "4dc3af94d45547c0d287dec42ff7f3b8fad771b2edf0deededabd7a03a781832"
ROIS = {
    "interior": [492, 332, 152, 65],
    "frontera": [126, 123, 179, 133],
    "nivel": [110, 110, 300, 210],
    "vertical": [110, 110, 300, 210],
}
ANGLES = {
    "nivel": -math.degrees(math.atan2(30, 180)),
    "vertical": 90 - math.degrees(math.atan2(150, 30)),
}
PLANAR = {"interior", "frontera"}
ORDER = ["entera", "salida", "giro", "repetida", "media", "izquierda", "cero"]
TURNS = {"salida": 0, "giro": -1, "repetida": -1, "media": 2, "izquierda": 1, "cero": 0}
MAIN = [
    "interior100",
    *(f"frontera{x}" for x in (100, 125, 150, 175, 200)),
    "nivel150",
    "vertical125",
]
OLD = ["interior100", "frontera175", "nivel150", "vertical125"]
SPEC = {
    "nuevo": MAIN,
    "previo": OLD,
    "beta": OLD[:2],
    "cruce": OLD[:1],
    "control": OLD[:1],
}
OS = ["windows", "linux"]


def hash_bytes(b):
    return sha256(b).hexdigest()


def read(p):
    return json.loads(p.read_bytes())


def get(os, name):
    return read(DATA / os / "casos" / name / "resultado.json")


def array(record):
    file = DATA / "tiff" / (record["tiff"] + ".tiff")
    assert hash_bytes(file.read_bytes()) == record["tiff"]
    with tifffile.TiffFile(file) as tf:
        assert len(tf.pages) == 1
        frame = tf.pages[0]
        assert frame.photometric.name == "RGB" and frame.bitspersample == 16
        assert hash_bytes(frame.tags[34675].value) == record["icc"]
        pixels = frame.asarray()
    assert (
        pixels.dtype == np.uint16
        and pixels.shape[-1] == 3
        and list(pixels.shape) == record["shape"]
    )
    assert hash_bytes(pixels.tobytes()) == record["pixels"]
    return pixels


def angled(roi, turn, angle):
    # Interpolating a TIFF that was already rounded to uint16 is a separate
    # measurement. It does not replace the byte comparison after reopening.

    height, width = roi.shape[:2]
    top, left = turn.shape[:2]
    c, s = abs(math.cos(math.radians(angle))), abs(math.sin(math.radians(angle)))
    ow, oh = round(c * width + s * height), round(s * width + c * height)
    x, y = round((ow - left) / 2), round((oh - top) / 2)
    matrix = cv2.getRotationMatrix2D(((width - 1) / 2, (height - 1) / 2), -angle, 1.0)
    matrix[:, 2] += ((ow - width) / 2, (oh - height) / 2)
    predicted = cv2.warpAffine(
        roi.astype(np.float32), matrix, (ow, oh), flags=cv2.INTER_LINEAR
    )
    diff = np.abs(np.rint(predicted[y : y + top, x : x + left]) - turn)
    return (int(np.count_nonzero(np.any(diff, axis=2))), int(np.max(diff)))


def check_case(os, tag, spec, desktop, cli, profile):
    name = tag + spec
    root = DATA / os / "casos" / name
    d = get(os, name)
    case, scale = d["case"], d["scale"]
    assert case + str(scale) == spec
    beta = tag in ("beta", "control")
    current = tag in ("nuevo", "cruce")
    planar = case in PLANAR
    assert d["side"] == ("python" if beta else "rust")
    assert d["cli"] == cli and d["originals"]["01_ORG/01_Muestra.dng"] == DNG
    if tag in ("cruce", "control"):
        assert d["specified_icc"] == profile
    else:
        assert "specified_icc" not in d
    if not beta:
        assert d["desktop"] == desktop and len(d["probe"]) == 64
    s, o = d["states"], d["outputs"]
    assert list(o) == ORDER[: 3 if beta else 7 if planar else 4]
    requested = ROIS[case]
    actual = [125, 122, 180, 134] if not current and case == "frontera" else requested
    x, y, w, h = actual
    assert s["segundo"]["geometry"]["crop_rect"] == requested
    assert s["deshacer"]["geometry"] == s["primero"]["geometry"]
    assert s["rehacer"]["geometry"] == s["segundo"]["geometry"]
    angle = 90 if planar else ANGLES[case] * (1 if current else -1)
    files = []
    proofs = set()
    frames = {}
    expected = None
    for index, (label, item) in enumerate(o.items(), 2):
        f = f"01_Muestra_v{index:03}.tiff"
        assert item["file"] == f and item["exit"] == 0 and len(item["proof"]) == 64
        files.append(f)
        proofs.add(item["proof"])
        report = s[label]["report"]
        assert (
            report["input_files"] == 1
            and report["errors"] == []
            and len(report["outputs"]) == 1
        )
        line = report["outputs"][0]
        assert line["source"].replace("\\", "/").endswith("/01_ORG/01_Muestra.dng")
        assert line["output"].replace("\\", "/").endswith("/02_DRV/" + f)
        assert (
            line["proof"]
            .replace("\\", "/")
            .endswith("/02_DRV/" + f + ".probraw.proof.json")
        )
        assert item["icc"] == profile
        img = frames[label] = array(item)
        geom = item["geometry"]
        if label == "entera":
            assert geom["crop_rect"] is None and img.shape == (480, 720, 3)
            expected = img[y : y + h, x : x + w]
            continue
        assert geom["crop_rect"] == actual
        degrees = angle if label in ("giro", "repetida") else -90 * TURNS[label]
        assert math.isclose(
            geom["rotation_degrees"] % 360, degrees % 360, abs_tol=1e-10
        )
        if label == "salida" or (planar and current):
            prediction = np.rot90(expected, TURNS[label])
            assert np.array_equal(prediction, img)
            if current:
                assert (
                    item["different"] == 0
                    and item["expected"] == item["pixels"]
                    and not any(item["black_borders"])
                )
        elif planar and label == "giro":
            assert not np.any(img[0]) and np.array_equal(
                np.rot90(expected)[:-1], img[1:]
            )
            assert item["different"] == (9469 if case == "interior" else None)
    assert len(proofs) == len(o)
    assert len(d["edits"]) == (1 if beta else 2)
    for n, edit in enumerate(d["edits"]):
        assert (
            edit["files"] == (files if n else files[:3])
            and edit["status"] == "rendered"
        )
        assert len(edit["sha"]) == 64
        if current:
            assert edit["geometry"] == o[list(o)[-1] if n else "giro"]["geometry"]
    if not beta:
        assert o["repetida"]["tiff"] == o["giro"]["tiff"]
        if planar:
            assert o["cero"]["tiff"] == o["salida"]["tiff"]
        assert s["control"]["geometry"] is None
        assert s["tiff"]["geometry"] is None and s["tiff"]["file"] == files[3]
        assert s["tiff"]["image"] == o["repetida"]["shape"][1::-1]
        assert s["segundo"]["scene"] == actual
        assert all(
            st["device"] == scale / 100 and not st["messages"] for st in s.values()
        )
        for key in ("encaje", "retorno", "nueva", "real"):
            st = s[key]
            assert math.isclose(st["geometry"]["rotation_degrees"], angle)
            real_angle = math.degrees(math.atan2(st["matrix"][1], st["matrix"][0]))
            if current:
                assert math.isclose(real_angle, angle, abs_tol=1e-10)
            elif key == "encaje":
                assert real_angle == 0
        for key in ["segundo", "derecha", "real"] if planar else ["segundo"]:

            def pixels(suffix, key=key):
                with Image.open(root / (key + suffix + ".png")) as image:
                    return np.asarray(image.convert("RGB"))

            original = pixels("-source")
            view = pixels("-viewer")
            a, b, c, e = requested
            goal = np.rot90(
                original[b : b + e, a : a + c], 0 if key == "segundo" else -1
            )
            assert s[key]["view"] == {
                "pixels": hash_bytes(view.tobytes()),
                "reference": hash_bytes(goal.tobytes()),
                "size": list(view.shape[:2]),
            }
            assert np.array_equal(view, goal) == (current or case != "frontera")
            if current:
                assert math.isclose(s[key]["physical"], 1)
    if not planar and current:
        turn = frames["giro"]
        assert turn.shape[:2] == ((164, 274) if case == "nivel" else (157, 272))
        assert not any(
            not np.any(x) for x in (turn[0], turn[-1], turn[:, 0], turn[:, -1])
        )
        delta = angled(frames["salida"], turn, angle)
        assert delta == (
            {
                "windows": {"nivel": 1275, "vertical": 1054},
                "linux": {"nivel": 1277, "vertical": 1061},
            }[os][case],
            1,
        )
    return {k: v["tiff"] for k, v in o.items()}


def profile_of(os):
    return next(
        row.split()[0]
        for row in (DATA / os / "payload.sha256").read_text("utf8").splitlines()
        if row.endswith("  tools/argyll/ref/ProPhoto.icm")
    )


def system(os, previous, current):
    hashes = {}
    for tag, scenarios in SPEC.items():
        for kind in scenarios:
            revision = previous if tag == "previo" else current
            profile = profile_of(
                OS[1 - OS.index(os)] if tag in ("cruce", "control") else os
            )
            hashes[tag + kind] = check_case(
                os, tag, kind, revision["desktop"], revision["cli"], profile
            )
    assert set(hashes) == {p.name for p in (DATA / os / "casos").iterdir()}
    for kind in OLD[:2]:
        for label in ORDER[:3]:
            assert hashes["beta" + kind][label] == hashes["previo" + kind][label]
    for key in MAIN[1:6]:
        assert hashes["nuevo" + key] == hashes["nuevofrontera175"]
    assert [
        sum(len(v) for k, v in hashes.items() if k.startswith(t)) for t in SPEC
    ] == [50, 22, 6, 7, 3]
    print(
        os,
        "· 50 TIFF de la serie principal, 7 con perfil cruzado y 31 de control. Coinciden 36 recortes y giros ortogonales en RGB de 16 bits.",
    )
    return {h for record in hashes.values() for h in record.values()}


def compare():
    used = set()
    for os in OS:

        def run(folder, os=os):
            return next(
                iter(
                    read(
                        HERE.parent / folder / "results" / os / "packages.json"
                    ).values()
                )
            )["run"]

        used.update(system(os, run("pixel_real"), run("recorte")))
    assert len(used) == 54 and used == {p.stem for p in (DATA / "tiff").glob("*.tiff")}

    def pixels(os, name, label="entera"):
        return array(get(os, name + "interior100")["outputs"][label])

    assert profile_of("windows") != profile_of("linux")
    for os in OS:
        for tag, other, keys in [
            ("nuevo", "cruce", ORDER),
            ("beta", "control", ORDER[:3]),
            ("beta", "nuevo", ORDER[:2]),
            ("control", "cruce", ORDER[:2]),
        ]:
            for key in keys:
                assert np.array_equal(pixels(os, tag, key), pixels(os, other, key))
    for win, linux in [
        ("nuevo", "nuevo"),
        ("cruce", "nuevo"),
        ("nuevo", "cruce"),
        ("beta", "beta"),
    ]:
        delta = np.abs(pixels("windows", win).astype(np.int32) - pixels("linux", linux))
        assert np.count_nonzero(np.any(delta, axis=2)) == 29238 and delta.max() == 3
    print(
        "Mismo DNG, diferencia entre sistemas en 29.238 de 345.600 píxeles sin recorte. Máximo de 3 sobre 65.535 aun con el mismo ICC."
    )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O.")
    compare()
