"""Check the five camera-ICC workflows without executing the application."""

import argparse
import json
import re
from pathlib import Path

if __package__:
    from .recoger import CAMERA, ICC, MODES, PROOF, RAW, SESSION, TIFF, digest
else:
    from recoger import CAMERA, ICC, MODES, PROOF, RAW, SESSION, TIFF, digest

HERE = Path(__file__).resolve().parent
PROPHOTO = {
    "windows": "48ce44050e9f3537042b1b902710ee104b9d017c8bd6ad62e38f2aab1486f82a",
    "linux": "45150dedf2140a39e86f134515849e7bffcac33f1b65729ff00aa2aba9519ddc",
}
CARD = "aaa8ac2934985ba5c71a000b8fb82b3b2909d771978c63a5d3ba258aa3367b5d"
LABEL = "Cámara de ensayo (validado)"
CAMERA_KEY = "scene_linear_camera_rgb"
SAVED = {
    SESSION: {".metadata.updated_at"},
    RAW: {".updated_at", ".outputs[0].rendered_at"},
    PROOF: {
        ".generated_at_utc",
        ".signature.signed_payload_sha256",
        ".signature.value",
    },
}


def title(mode):
    return "camara" if mode == "vinculado" else "camara_" + mode


def check_run(doc, mode, cli, system, *, busy=False, missing_time=False):
    assert doc["cli"] == cli and len(bytes.fromhex(doc["probe"])) == 32
    assert len(bytes.fromhex(doc["report_sha256"])) == 32
    activating = mode in {"activar", "vincular"}
    linked = mode in {"vinculado", "vincular"}
    generic = mode == "generico"
    labels = ["calibracion"]
    if activating:
        labels.append("activada")
    if generic:
        labels.append("estandar")
    sequence = [
        "abierta",
        *labels,
        "revelada",
        "nitidez",
        "cola",
        "reabrir",
        "recuperada",
    ]
    labels.append("recuperada")
    assert list(doc["stages"]) == list(doc["elapsed"]) == labels
    assert (
        list(doc["screens"]) == list(doc["views"]) == list(doc["aligned"]) == sequence
    )
    a, b, c = (doc[side] for side in ("python", "rust", "control"))
    for name in ("profile", "mtf", "results", "originals"):
        assert a[name] == b[name] == c[name], (mode, name)
    assert len(b["originals"]) == 7 and b["originals"][CAMERA] == CARD
    assert b["mtf"] == {"value": 17}
    assert b["profile"]["id"] == ("B" if linked else "")
    assert set(b["results"]) == {TIFF}
    photo = b["results"][TIFF]
    assert photo["shape"] == [540, 360, 3] and photo["verified"]
    assert photo["icc"] == (PROPHOTO[system] if generic else CARD)
    assert len(bytes.fromhex(photo["samples"])) == 32
    assert photo["tiff"] == b["files"]["02_DRV/" + TIFF]
    expected = {
        "02_DRV/01_Muestra.tiff",
        "02_DRV/" + TIFF,
        "02_DRV/" + PROOF,
        "01_ORG/" + RAW,
    }
    assert set(a["files"]) == set(b["files"]) == expected
    assert b["files"] == c["files"] and doc["same_times"] == {RAW: [], PROOF: []}
    assert set(doc["direct"]) == {RAW, PROOF}
    different = 0
    for name in expected:
        delta = a["files"][name] != b["files"][name]
        kind = Path(name).name
        if kind in (RAW, PROOF):
            assert (
                set(doc["direct"][kind]) <= SAVED[kind]
                and bool(doc["direct"][kind]) == delta
            )
            different += int(delta)
        else:
            assert not delta
    for label in labels:
        first = label == "calibracion"
        active = (not activating) if first else (not generic)
        view = doc["views"][label]["rust"]
        assert view["options"] == ["Sin perfil ICC elegido", LABEL]
        assert view["combo"] and view["existing"] == active
        assert view["standard"] != active and view["generic"] == "ProPhoto RGB"
        assert view["selected"] == view["options"][int(active)]
        entries = doc["stages"][label]
        assert set(entries) == {SESSION, RAW}
        for name, check in entries.items():
            assert check["rust"] == check["control"] and not check["same_times"]
            delta = check["python"]["sha256"] != check["rust"]["sha256"]
            assert set(check["direct"]) <= SAVED[name] and delta == bool(
                check["direct"]
            )
            different += int(delta)
        session = entries[SESSION]["rust"]
        raw = entries[RAW]["rust"]
        assert session["profiles"] == 1
        assert session["icc"] == ("" if first or generic else ICC)
        assert session["apply"] == (active and not first)
        assert session["development"] == ("A" if first else ("B" if linked else ""))
        assert (
            raw["geometry"]["crop_rect"] == [90, 60, 540, 360]
            and raw["geometry"]["rotation_degrees"] == 90
        )
        if not first:
            assert raw["icc"] == session["icc"]
            assert raw["role"] == (
                "generic_output_icc" if generic else "session_input_icc"
            )
            assert session["output"] == ("prophoto_rgb" if generic else CAMERA_KEY)
            # Assigning an unlinked ICC alone does not replace an existing
            # photo recipe until Ctrl+R develops the selected image.
            if mode == "activar" and label == "activada":
                assert raw["output"] == "prophoto_rgb" and raw["wb"] == "fixed"
            else:
                assert raw["output"] == session["output"]
        elapsed = doc["elapsed"][label]
        if busy and not first:
            assert system == "windows" and mode == "vincular"
            assert elapsed["control"] == elapsed["python"] == "Ultimo ajuste: -- ms"
            assert re.fullmatch(r"Ultimo ajuste: \d+ ms", elapsed["rust"])
        elif missing_time and not first:
            assert system == "windows" and mode == "vincular"
            assert elapsed["python"] == "Ultimo ajuste: -- ms"
            assert elapsed["control"] == elapsed["rust"]
            assert re.fullmatch(r"Ultimo ajuste: \d+ ms", elapsed["rust"])
        elif mode == "vincular" and not first:
            assert elapsed["control"] == elapsed["rust"]
            assert all(
                re.fullmatch(r"Ultimo ajuste: \d+ ms", t) for t in elapsed.values()
            )
        else:
            assert set(elapsed.values()) == {"Ultimo ajuste: -- ms"}
    assert set(doc["buffers"]) == {
        k + "-" + field for k in labels for field in ("screen", "srgb")
    }
    for table, dims in (("buffers", [720, 480]), ("aligned", [1440, 900])):
        for name, row in doc[table].items():
            assert row["dimensions"] == [dims, dims]
            if busy and table == "aligned" and name not in ("abierta", "calibracion"):
                live = doc["screens"][name]
                assert (
                    row["bounds"] == live["bounds"]
                    and row["pixels"] == live["pixels"] > 0
                )
                assert row["python"] == live["python"] and row["rust"] == live["rust"]
                continue
            assert (
                row["pixels"] == 0
                and row["bounds"] is None
                and row["rgb"][0] == row["rgb"][1]
            ), (mode, table, name)
    real = 0
    for index, name in enumerate(sequence):
        view = doc["views"][name]
        assert view["equal"] and view["python"] == view["rust"]
        assert set(view["delta"]) <= {".geometry.rotation_degrees"}
        assert view["rust"]["count"] == "2" and view["rust"]["active"] == (
            2 if name == "cola" else 1
        )
        assert len(bytes.fromhex(view["rust"]["report_hash"])) == 32
        row = doc["screens"][name]
        assert row["dimensions"] == [[1440, 900], [1440, 900]]
        assert row["rust"] == doc["aligned"][name]["rust"]
        if row["pixels"]:
            assert (
                mode == "vincular"
                and index >= 2
                and row["bounds"][0] >= 1176
                and row["bounds"][1] >= 876
            ), (mode, name)
            t = doc["elapsed"]["activada"]
            assert t["python"] != t["rust"]
            real += 1
        else:
            assert row["bounds"] is None
    return different, real


def check(folder, cli):
    assert digest((HERE / "carta.icc").read_bytes()) == CARD
    files = timed = 0
    probes = set()
    for mode in MODES:
        record = json.loads((folder / (title(mode) + ".json")).read_bytes())
        changed, elapsed = check_run(record, mode, cli, folder.name)
        probes.add(record["probe"])
        files += changed
        timed += elapsed
    assert len(probes) == 1
    print(
        f"{folder.name} · ICC de cámara. 5 TIFF, 26 imágenes RGB y 38 estados de controles exactos. "
        f"{38 - timed}/38 vistas y {36 - files}/36 documentos con tiempo real. "
        "38/38 vistas y 36/36 documentos con tiempos comunes."
    )
    if folder.name == "windows":
        latest = json.loads((folder / "camara_intermitente.json").read_bytes())
        assert latest["probe"] in probes
        extra, timer = check_run(
            latest, "vincular", cli, folder.name, missing_time=True
        )
        assert timer == 6
        trial = json.loads((folder / "camara_carga.json").read_bytes())
        previous = json.loads((folder / "edicion_camara.json").read_bytes())
        assert (
            digest((folder / "camara_carga.json").read_bytes())
            == previous["evidence"]["camara_carga"]
        )
        assert trial["probe"] == previous["probe"] and trial["probe"] not in probes
        delta, real = check_run(
            trial, "vincular", previous["cli"], folder.name, busy=True
        )
        assert real == 6
        print(
            "Windows · El tiempo quedó sin indicar en 6 de 8 vistas bajo carga. La repetición actual coincide con tiempos comunes. Se conserva el ensayo anterior con 6 diferencias en ambas pasadas."
        )
        return files + timed + delta + real + extra + timer
    return files + timed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    pending = 0
    for system in ("windows", "linux"):
        directory = HERE.parent / "monitor" / "results" / system
        packages = json.loads((directory / "packages.json").read_bytes())
        cli = next(iter(packages.values()))["run"]["cli"]
        pending += check(directory, cli)
    return int(args.strict and pending > 0)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O")
    raise SystemExit(main())
