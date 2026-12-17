"""Verify application to a loaded RAW, including independent and replayed clocks."""

import hashlib
from datetime import datetime

from aplicar.comprobar import BLUE, PROOF, RAW, load

TIFF = "01_Muestra_v002.tiff"
GEOMETRY = {
    "crop_rect": [90, 60, 540, 360],
    "crop_normalized": [0.125, 0.125, 0.75, 0.75],
    "rotation_degrees": 90.0,
}
STATES = ["abierta", "revelada", "nitidez", "cola", "reabrir"]


def check_state(states, manual):
    assert list(states) == STATES
    start = states["abierta"]
    assert (
        start["report"] == ""
        and start["report_hash"] == hashlib.sha256(b"").hexdigest()
    )
    assert len(start["session"]) == len(start["queue"]) == 2
    for item, name in zip(start["session"], [BLUE, RAW], strict=True):
        assert item["source"].endswith(name) and item["status"] == "pending"
        assert item["development_profile_id"] == "B" and not item["output_tiff"]
    for key, row in states.items():
        assert row["active"] == (2 if key == "cola" else 1)
        assert row["current"] == RAW and row["geometry"] == GEOMETRY
        assert row["count"] == "2" and not row["prompts"]
        assert row["queue"] == start["queue"] and row["session"] == start["session"]
        expected = (
            ("prophoto_rgb", -0.25, -0.25, 16)
            if manual or key == "abierta"
            else ("adobe_rgb", 0.13, 0.5, 14)
        )
        assert (
            row["space"],
            row["exposure"],
            row["brightness"],
            row["radius"],
        ) == expected
        if key == "abierta":
            continue
        assert row["report_hash"] == states["revelada"]["report_hash"]
        assert len(bytes.fromhex(row["report_hash"])) == 32
        report = row["report"]
        assert report["task"] == "Lote desde selección" and not report["errors"]
        assert report["input_files"] == report["workers"] == len(report["outputs"]) == 1
        assert report["geometry_policy"] == "single_file_only"
        output = report["outputs"][0]
        assert output["source"].endswith(RAW) and output["output"].endswith(TIFF)
        assert output["requested_output"].endswith("01_Muestra.tiff")
        assert output["proof"] == output["output"] + ".probraw.proof.json"
        assert output["raw_sidecar"] == output["source"] + ".probraw.json"
        assert (
            output["development_profile_id"]
            == report["development_profile"]["id"]
            == ("" if manual else "B")
        )
        assert (
            "Vista sincronizada con el TIFF renderizado por lote: " + TIFF in row["log"]
        )
        assert ("Vista previa cargada desde caché: " + RAW in row["log"]) == manual
        assert row["log"].count(
            "Precarga de vistas previas: 01_Muestra.png, 02_Azul.TIF"
        ) == (1 if manual else 2)


def check_run(data, cli, probe, manual):
    assert data["manual"] is manual and data["cli"] == cli and data["probe"] == probe
    a, b, c = (data[key] for key in ["python", "rust", "control"])
    assert a["states"] == b["states"] == c["states"]
    check_state(a["states"], manual)
    assert list(data["screens"]) == STATES
    for shot in data["screens"].values():
        assert shot["dimensions"] == [[1440, 900]] * 2 and shot["pixels"] == 0
        assert shot["bounds"] is None
    assert (
        a["originals"] == b["originals"] == c["originals"] and len(a["originals"]) == 6
    )
    assert a["results"] == b["results"] == c["results"] and list(a["results"]) == [TIFF]
    row = b["results"][TIFF]
    assert row["source"] == RAW and row["verified"] and row["shape"] == [540, 360, 3]
    assert all(len(bytes.fromhex(row[k])) == 32 for k in ("tiff", "samples", "icc"))
    for run in (a, b, c):
        assert run["profile"]["id"] == ("" if manual else "B") and run["mtf"] == {
            "value": 17
        }
        assert (
            run["files"]["02_DRV/01_Muestra.tiff"]
            == hashlib.sha256(b"preserve").hexdigest()
        )
        assert len(run["files"]) == 4 and run["files"]["02_DRV/" + TIFF] == row["tiff"]
        assert list(run["issued"]) == [TIFF] and len(run["rendered"]) == 1
    for run in (a, b):
        for stamp in [*run["issued"].values(), *run["rendered"]]:
            assert (
                datetime.fromisoformat(run["start"])
                <= datetime.fromisoformat(stamp)
                <= datetime.fromisoformat(run["stop"])
            )
    assert c["issued"] == b["issued"] and c["rendered"] == b["rendered"]
    assert set(a["files"]) == set(b["files"]) and c["files"] == b["files"]
    changed = {k.split("/")[-1] for k, h in a["files"].items() if b["files"][k] != h}
    assert changed == {TIFF + ".probraw.proof.json", RAW + ".probraw.json"}
    assert data["direct"] == {
        TIFF + ".probraw.proof.json": PROOF,
        RAW + ".probraw.json": [".outputs[0].rendered_at", ".updated_at"],
    }
    assert data["same_times"] == {k: [] for k in changed}
    return len(changed)


def check(folder, cli):
    check_bytes(folder)
    probe = load(folder, "acciones")["probe"]
    count = 0
    for old, new, manual in [
        ("visor_antes", "visor", False),
        ("manual_antes", "propios", True),
    ]:
        first = load(folder, old)
        assert first["manual"] is manual and first["probe"] != probe
        assert list(first["screens"]) == STATES
        assert all(r["pixels"] > 0 for r in first["screens"].values())
        assert (
            first["python"]["results"][TIFF]["tiff"]
            != first["rust"]["results"][TIFF]["tiff"]
        )
        assert (
            first["rust"]["states"]["revelada"]["report"]["development_profile"]["id"]
            == "A"
        )
        current = load(folder, new)
        assert current["python"]["results"] == first["python"]["results"]
        count += check_run(current, cli, probe, manual)
    print(
        "Visor con RAW abierto. Dos TIFF, dos informes y diez vistas exactas. Difieren dos Proof y dos mochilas con horas independientes."
    )
    return count


def check_bytes(folder):
    for previous, name in [(True, "orden_antes"), (False, "orden")]:
        result = load(folder, name)
        for scenario in ("visor", "propios"):
            info = result[scenario]
            control, native = info["control"], info["rust"]
            assert control["length"] == native["length"] > 1000
            assert control["fields"] == [
                "crop_rect",
                "crop_normalized",
                "rotation_degrees",
            ]
            assert control["angle"] == native["angle"] == 90.0
            assert type(control["angle"]) is type(native["angle"]) is float
            current = load(folder, scenario)
            if previous:
                assert info["probe"] != current["probe"]
                assert control["sha256"] != native["sha256"]
                assert native["fields"] == [
                    "crop_normalized",
                    "crop_rect",
                    "rotation_degrees",
                ]
                assert 0 < info["first_difference"] < native["length"]
            else:
                assert info["probe"] == current["probe"]
                assert control == native and info["first_difference"] is None
                for role in ["control", "rust"]:
                    assert (
                        info[role]["sha256"]
                        == current[role]["files"]["01_ORG/" + RAW + ".probraw.json"]
                    )
