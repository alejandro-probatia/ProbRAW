"""Verificación local del control independiente de LibRaw y de los TIFF ya archivados."""

import json
from hashlib import sha256
from pathlib import Path

import numpy as np
import tifffile

HERE = Path(__file__).resolve().parent
DATA = HERE / "results"
ORIGINAL = HERE.parent / "recorte/results"
SYSTEMS = ("windows", "linux", "referencia")
CASES = {
    "igual": "cruceinterior100",
    "perfil": "nuevointerior100",
    "limites": "nuevofrontera175",
    "nivel": "nuevonivel150",
    "vertical": "nuevovertical125",
}


def read(path):
    return json.loads(path.read_bytes())


def file_sha(path):
    return sha256(path.read_bytes()).hexdigest()


def validate():
    assert (
        file_sha(HERE.parent / "recorte/SHA256SUMS")
        == "dbbb6c88437f8e44aaa6aab2d032ac935d6a110fc1d02698fa8ee8e00bce3f5f"
    )
    checks = {p: read(DATA / p / "control.json") for p in SYSTEMS}
    native = {p: read(DATA / p / "cli.json") for p in SYSTEMS}
    assert len({v["recipe"] for v in native.values()}) == 1
    assert checks["windows"]["libraw"] == [0, 18, 7]
    assert checks["linux"]["libraw"] == checks["referencia"]["libraw"] == [0, 22, 2]
    with np.load(DATA / "valores.npz", allow_pickle=False) as arrays:
        for name in SYSTEMS:
            raw = checks[name]
            case = native[name]
            assert (
                raw["dng"]
                == case["input"]
                == "4dc3af94d45547c0d287dec42ff7f3b8fad771b2edf0deededabd7a03a781832"
            )
            assert case["exit"] == 0
            if name != "referencia":
                packages = read(ORIGINAL / name / "packages.json")
                assert next(iter(packages.values()))["run"]["cli"] == case["cli"]
            for field in ("mosaic", "sensor", "prophoto", "rounded"):
                a = arrays[name + "_" + field]
                assert raw["hashes"][field] == sha256(a.tobytes()).hexdigest()
                if field in ("sensor", "prophoto"):
                    assert raw["hashes"][field] == case[field]["rgb"]
                if field == "rounded":
                    os = "windows" if name == "windows" else "linux"
                    meta = read(
                        ORIGINAL / os / "casos/nuevointerior100/resultado.json"
                    )["outputs"]["entera"]
                    assert meta["pixels"] == raw["hashes"][field]
                    assert np.array_equal(
                        a, tifffile.imread(ORIGINAL / "tiff" / (meta["tiff"] + ".tiff"))
                    )
                assert np.array_equal(a, arrays["linux_" + field]) == (
                    name != "windows" or field in ("mosaic", "sensor")
                )
        for field, n, peak in (
            ("sensor", 0, 0),
            ("prophoto", 43168, 1),
            ("rounded", 29238, 3),
        ):
            delta = np.abs(
                arrays["windows_" + field].astype(np.int32) - arrays["linux_" + field]
            )
            assert (
                int(np.any(delta != 0, axis=2).sum()) == n and int(delta.max()) == peak
            )
            print(field, n, peak)
    assert (
        native["windows"]["sensor"]
        == native["linux"]["sensor"]
        == native["referencia"]["sensor"]
    )
    assert native["linux"]["prophoto"] == native["referencia"]["prophoto"]
    assert native["windows"]["prophoto"] != native["linux"]["prophoto"]
    count = 0
    for name, link in CASES.items():
        study = read(DATA / "ensayo" / (name + ".json"))
        other = read(ORIGINAL / "linux/casos" / link / "resultado.json")
        current = read(
            ORIGINAL
            / "windows/casos"
            / ("nuevointerior100" if name == "igual" else link)
            / "resultado.json"
        )
        assert study["cli"] == native["referencia"]["cli"] != current["cli"]
        assert (
            study["desktop"] == current["desktop"]
            and study["probe"] == current["probe"]
        )
        assert study["case"] == other["case"] and study["scale"] == other["scale"]
        assert study["outputs"].keys() == other["outputs"].keys()
        assert study["originals"]["01_ORG/01_Muestra.dng"] == checks["windows"]["dng"]
        for key, o in study["outputs"].items():
            ref = other["outputs"][key]
            assert o["exit"] == 0 and len(o["proof"]) == 64
            for field in ("file", "pixels", "tiff", "icc", "shape"):
                assert o[field] == ref[field]
            assert file_sha(ORIGINAL / "tiff" / (o["tiff"] + ".tiff")) == o["tiff"]
            count += 1
    assert count == 29
    print(
        "29 TIFF de la sonda de Windows idénticos a los de Ubuntu con DCB y el mismo ICC."
    )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O.")
    validate()
