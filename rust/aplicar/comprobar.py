"""Verify the complete, independent runs and the same-time replay separately."""

import hashlib
import json
from datetime import datetime

STATES = [
    "inicio",
    "vacia",
    "invalida",
    "sinimagenes",
    "derivados",
    "seleccion",
    "seleccionreposo",
    "atajo",
    "atajoreposo",
    "carpeta",
    "monitor",
    "volver",
]
TRIALS = [s for s in STATES if s not in {"derivados", "seleccionreposo", "atajoreposo"}]
PROOF = [".generated_at_utc", ".signature.signed_payload_sha256", ".signature.value"]
SIDECAR = [".outputs[0].rendered_at", ".outputs[1].rendered_at", ".updated_at"]
RAW = "01_Muestra.dng"
BLUE = "02_Azul.TIF"
TIFFS = {
    "01_Muestra_v002.tiff": RAW,
    "01_Muestra_v003.tiff": "01_Muestra.png",
    "01_Muestra_v004.tiff": RAW,
    "01_Muestra_v005.tiff": "01_Muestra.png",
    "02_Azul.tiff": BLUE,
    "02_Azul_v002.tiff": BLUE,
}


def load(folder, name):
    return json.loads((folder / (name + ".json")).read_bytes())


def check_states(states, manual):
    assert list(states) == STATES
    q = states["inicio"]
    assert len(q["session"]) == len(q["queue"]) == 2
    for row, source in zip(q["session"], [BLUE, RAW], strict=True):
        assert row["source"].endswith(source)
        assert row["development_profile_id"] == "B" and row["status"] == "pending"
        assert not row["output_tiff"]
    for key, s in states.items():
        assert (
            s["count"] == "2"
            and s["session"] == q["session"]
            and s["queue"] == q["queue"]
        )
        assert s["active"] == (2 if key in {"monitor", "volver"} else 1)
        if key in {"vacia", "invalida", "sinimagenes"}:
            assert len(s["prompts"]) == 1 and s["prompts"][0][0] == "Info"
        else:
            assert s["prompts"] == []
    assert (
        states["vacia"]["prompts"][0][1]
        == "Selecciona uno o más archivos para el lote."
    )
    assert states["invalida"]["prompts"][0][1].endswith("ausente")
    assert (
        states["sinimagenes"]["prompts"][0][1]
        == "No hay RAW/imagenes compatibles en el directorio."
    )
    assert set(states["seleccion"]["selection"]) == {RAW, "01_Muestra.png"}
    assert states["atajo"]["selection"] == [BLUE]
    hashes = set()
    files = []
    for label, inputs, ok in [("seleccion", 2, 2), ("atajo", 1, 1), ("carpeta", 4, 3)]:
        row = states[label]
        assert row["adjust"] == (label != "carpeta")
        hashes.add(row["report_hash"])
        if label != "carpeta":
            assert states[label + "reposo"]["report_hash"] == row["report_hash"]
        report = row["report"]
        assert report["input_files"] == inputs and len(report["outputs"]) == ok
        assert report["workers"] == 1 and report["tiff_maxworkers"] is None
        assert report["geometry_policy"] == (
            "single_file_only" if row["adjust"] else "not_applied"
        )
        expected = "" if manual else "A"
        assert report["development_profile"]["id"] == expected
        assert len(report["errors"]) == inputs - ok
        if inputs != ok:
            error = report["errors"][0]
            assert (
                error["source"].endswith("03_dañada.JPG")
                and "cannot identify image file" in error["error"]
            )
        for item in report["outputs"]:
            name = item["output"].replace("\\", "/").rsplit("/", 1)[1]
            assert item["source"].endswith(TIFFS[name])
            assert item["development_profile_id"] == expected
            assert item["proof"] == item["output"] + ".probraw.proof.json"
            assert ("requested_output" in item) == ("_v00" in name)
            assert ("raw_sidecar" in item) == (TIFFS[name] == RAW)
            files.append(name)
    assert len(hashes) == 3 and set(files) == set(TIFFS) and len(files) == 6


def check_run(data, cli, probe, manual, *, order_trial=False):
    assert data["cli"] == cli and data["probe"] == probe and data["manual"] == manual
    a, b, c = (data[s] for s in ["python", "rust", "control"])
    assert a["states"] == b["states"]
    check_states(a["states"], manual)
    assert list(data["screens"]) == STATES
    for key, shot in data["screens"].items():
        assert shot["dimensions"] == [[1440, 900]] * 2
        if order_trial and key == "inicio":
            assert shot["pixels"] == 6782 and shot["bounds"] == [58, 282, 270, 314]
        else:
            assert shot["pixels"] == 0 and shot["bounds"] is None
    assert (
        a["originals"] == b["originals"] == c["originals"] and len(a["originals"]) == 6
    )
    assert a["results"] == b["results"] == c["results"] and set(a["results"]) == set(
        TIFFS
    )
    for name, row in a["results"].items():
        assert row["source"] == TIFFS[name] and row["verified"]
        assert row["tiff"] == a["files"]["02_DRV/" + name]
        assert all(len(bytes.fromhex(row[k])) == 32 for k in ("tiff", "samples", "icc"))
    for run in (a, b, c):
        assert run["profile"]["id"] == ("" if manual else "A") and run["mtf"] == {
            "value": 17
        }
        assert (
            run["files"]["02_DRV/01_Muestra.tiff"]
            == hashlib.sha256(b"preserve").hexdigest()
        )
        assert len(run["files"]) == 14 and len(run["rendered"]) == 2
        assert set(run["issued"]) == set(TIFFS)
    for run in (a, b):
        for stamp in [*run["issued"].values(), *run["rendered"]]:
            assert (
                datetime.fromisoformat(run["start"])
                <= datetime.fromisoformat(stamp)
                <= datetime.fromisoformat(run["stop"])
            )
    assert b["issued"] == c["issued"] and b["rendered"] == c["rendered"]
    assert b["files"] == c["files"] and set(a["files"]) == set(b["files"])
    changes = {k.split("/")[-1] for k, h in a["files"].items() if b["files"][k] != h}
    assert (
        changes
        == set(data["direct"])
        == set(data["same_times"])
        == {RAW + ".probraw.json", *(n + ".probraw.proof.json" for n in TIFFS)}
    )
    for name in changes:
        assert data["direct"][name] == (
            PROOF if name.endswith(".proof.json") else SIDECAR
        )
        assert data["same_times"][name] == []
    return len(changes)


def check(folder, cli):
    old = load(folder, "acciones_antes")
    mid = load(folder, "acciones_intermedio")
    for run, expected, slots, diffs in [(old, 3, "1", 9), (mid, 6, "2", 7)]:
        a, b = run["python"], run["rust"]
        assert (
            sum(b["results"].get(k) == v for k, v in a["results"].items()) == expected
        )
        assert b["states"]["volver"]["count"] == slots
        assert (
            list(run["screens"]) == TRIALS
            and sum(s["pixels"] > 0 for s in run["screens"].values()) == diffs
        )
    probe = load(folder, "perfiles")["probe"]
    assert len({old["probe"], mid["probe"], probe}) == 3
    count = sum(
        check_run(load(folder, name), cli, probe, manual)
        for name, manual in [("acciones", False), ("manual", True)]
    )
    print(
        "Aplicar a selección, Ctrl+R y carpeta con perfil y con ajustes actuales. 12 TIFF, 6 informes y 24 vistas exactas. Con relojes independientes difieren 12 Proof y 2 mochilas."
    )
    if folder.name == "windows":
        order = load(folder, "acciones_orden")
        earlier = load(folder, "acciones_ajustes")
        assert earlier["cli"] != cli and earlier["probe"] != probe
        assert (
            order["rust"]["results"]
            == earlier["rust"]["results"]
            == load(folder, "acciones")["rust"]["results"]
        )
        count += (
            check_run(order, earlier["cli"], earlier["probe"], False, order_trial=True)
            + 1
        )
        print(
            "Repetición adicional de Windows con perfil. Las carpetas aparecen en distinto orden al inicio. Coinciden las 11 vistas siguientes."
        )
    return count
