"""Verify profile commands, queue isolation and per-step disk snapshots."""

import hashlib
from datetime import datetime

from aplicar.comprobar import PROOF, load
from monitor.comparador import PANEL_LABELS

A = "01_Muestra.dng"
B = "01_Otra.dng"
OUT = {"01_Muestra_v002.tiff": A, "01_Otra.tiff": B}
TAGS = {
    "luz": ("color_contrast", "luz-y-color", "Luz y color"),
    "radio": ("detail", "óptica-85", "Óptica 85"),
    "raw": ("raw_export", "raw-de-sesión", "RAW de sesión"),
}


def verify_commands(states):
    assert set(states) == set(PANEL_LABELS)
    start = states["origen"]
    assert start["options"] == [["", "Ajustes actuales"]]
    assert len(start["queue"]) == len(start["session"]) == 2
    assert start["title"] == "Color y contraste"
    for item, source in zip(start["session"], ["02_Azul.TIF", A], strict=True):
        assert item["source"].endswith(source)
        assert item["status"] == "pending" and item["development_profile_id"] == "B"
        assert not item["output_tiff"]
    for i, key in enumerate(PANEL_LABELS):
        row = states[key]
        assert row["queue"] == start["queue"] and row["session"] == start["session"]
        assert row["current"] == (A if i < 7 else B)
        assert row["count"] == "2" and not row["prompts"]
        assert row["exposure"] == (50 if key == "destino" else -25)
        assert row["radius"] == (9 if key in {"destino", "pegar-luz"} else 16)
        assert row["suppress"] == int(
            key not in {"destino", "pegar-luz", "pegar-radio"}
        )
        tag = key.split("-")[-1]
        if tag in TAGS:
            _, profile, title = TAGS[tag]
            assert row["options"] == [["", "Ajustes actuales"], [profile, title]]
            assert row["title"] == title
            assert row["selected"] == ("" if key.startswith("pegar-") else profile)
        if key in {"origen", "destino"}:
            assert not row["selected"]
        if key not in {"exportar", "cola"}:
            assert row["report"] == ""
            assert row["report_hash"] == hashlib.sha256(b"").hexdigest()
    report = states["exportar"]["report"]
    assert states["cola"]["report_hash"] == states["exportar"]["report_hash"]
    assert len(bytes.fromhex(states["cola"]["report_hash"])) == 32
    assert report == states["cola"]["report"]
    assert (
        report["input_files"] == 2 and report["workers"] == 1 and not report["errors"]
    )
    assert report["task"] == "Lote desde selección" and len(report["outputs"]) == 2
    for row, (name, raw) in zip(report["outputs"], OUT.items(), strict=True):
        assert row["output"].endswith(name) and row["source"].endswith(raw)
        assert row["proof"].endswith(name + ".probraw.proof.json")
        assert row["raw_sidecar"].endswith(raw + ".probraw.json")
        assert row["development_profile_id"] == ""
    assert report["outputs"][0]["requested_output"].endswith("01_Muestra.tiff")


def expected_differences():
    expected = {}
    project = [".metadata.updated_at"]
    for kind, slug, _ in TAGS.values():
        manifest = f"00_configuraciones/adjustment_profiles/{kind}/{slug}/profile.json"
        expected[manifest] = [".created_at"]
        project.extend(
            f".state.{kind}_profiles[0].{key}" for key in ["created_at", "updated_at"]
        )
    expected["00_configuraciones/session.json"] = project
    for name, raw in OUT.items():
        expected[f"01_ORG/{raw}.probraw.json"] = [
            ".outputs[0].rendered_at",
            ".updated_at",
        ]
        expected[f"02_DRV/{name}.probraw.proof.json"] = PROOF
    return expected


def check(folder, cli):
    win = folder.name == "windows"
    initial = load(folder, "paneles_antes")
    trial = load(folder, "paneles_intermedio")
    data = load(folder, "paneles")
    assert len({initial["probe"], trial["probe"], data["probe"]}) == 3
    assert sum(i["pixels"] > 0 for i in initial["screens"].values()) == (
        23 if win else 19
    )
    for name in OUT:
        assert (
            initial["python"]["results"][name]["tiff"]
            != initial["rust"]["results"][name]["tiff"]
        ) == win
    assert (
        len(
            [
                r
                for group in trial["replay_stages"].values()
                for r in group.values()
                if r["python"] != r["rust"]
            ]
        )
        == 22
    )
    repeat = load(folder, "paneles_cierre")
    assert data["rust"]["issued"] != repeat["rust"]["issued"]
    assert data["rust"]["results"] == repeat["rust"]["results"]
    probe = load(folder, "acciones")["probe"]
    return sum(
        check_run(folder, record, cli, probe, label)
        for record, label in [
            (data, "Perfiles de ajuste"),
            (repeat, "Repetición con cierre de la ventana"),
        ]
    )


def check_run(folder, data, cli, probe, label_run):
    assert data["cli"] == cli and data["probe"] == probe
    assert list(data["screens"]) == list(PANEL_LABELS)
    for pair in data["screens"].values():
        assert (
            pair["dimensions"] == [[1440, 900]] * 2
            and not pair["pixels"]
            and pair["bounds"] is None
        )
    a, b, c = (data[k] for k in ["python", "rust", "control"])
    assert a["states"] == b["states"] and not data["states_diff"]
    verify_commands(b["states"])
    assert len(a["originals"]) == 7 and a["originals"] == b["originals"]
    assert a["originals"][A] != a["originals"][B]
    assert set(b["results"]) == set(OUT) and a["results"] == b["results"]
    for name, raw in OUT.items():
        result = b["results"][name]
        assert (
            result["source"] == raw
            and result["shape"] == [480, 720, 3]
            and result["verified"]
        )
        assert all(
            len(bytes.fromhex(result[k])) == 32 for k in ("tiff", "samples", "icc")
        )
        assert b["files"]["02_DRV/" + name] == result["tiff"]
        for run in (a, b):
            for stamp in (run["issued"][name], run["rendered"][raw]):
                assert datetime.fromisoformat(stamp).utcoffset().total_seconds() == 0
    assert len(b["files"]) == 12 and set(b["files"]) == set(a["files"])
    assert (
        b["files"]["02_DRV/01_Muestra.tiff"] == hashlib.sha256(b"preserve").hexdigest()
    )
    expected = expected_differences()
    assert data["direct"] == expected
    assert {k for k, v in a["files"].items() if v != b["files"][k]} == set(expected)
    assert c == b and not data["same_times"]
    assert list(data["replay_stages"]) == list(data["stages"]) == list(PANEL_LABELS)
    for label, group in data["replay_stages"].items():
        assert set(group) == {"session.json", A + ".probraw.json", B + ".probraw.json"}
        for file, row in group.items():
            first = data["stages"][label][file]
            assert row["rust"] == first["rust"]
            assert len(bytes.fromhex(row["rust"])) == 32
            assert row["rust"] == row["python"] and not row["diff"], (label, file, row)
            key = (
                "00_configuraciones/session.json"
                if file == "session.json"
                else "01_ORG/" + file
            )
            assert set(first["diff"]) <= set(expected[key])
            if label == "cola":
                assert (
                    row["rust"] == b["files"][key]
                    and first["python"] == a["files"][key]
                )
    print(
        f"{folder.name}. {label_run} con 23 pantallas iguales, 2 TIFF idénticos y {len(expected)} archivos distintos con hora independiente."
    )
    return len(expected)
