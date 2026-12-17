"""Replay checks over the unmodified hashes and Qt signals captured by lote.py."""

import json
from datetime import datetime

ORDER = [0, 2, 6, 1, 3, 4, 5, 7]
KEYS = {str(i) for i in ORDER}
IDS = ["A", "B", "A", "own", "C", "D", "A", ""]
STEPS = "procesar-progress"
SCREENS = ["inicio", "procesar", "reposo", "volver"]


def check_progress(states, workers):
    assert states["inicio"]["count"] == "8"
    for phase in SCREENS[1:]:
        assert states[phase]["count"] == "0"
        assert states[phase]["session"] == states[phase]["queue"] == []
    events = states[STEPS]
    assert len(events) == 40
    assert [v[:3] for v in events[:8]] == [[i, "queued", 0] for i in range(8)]
    active, completed = set(), []
    steps = [[] for _ in ORDER]
    peak = 0
    pending = iter(ORDER[3:])
    values = [0] * 8
    for row, status, percent, _, _, total, *_ in events[8:]:
        values[row] = percent
        assert total == round(sum(values) / 8)
        if percent == 5:
            assert row not in completed and row not in active
            if row not in ORDER[:3]:
                assert not active and len(completed) >= 3 and row == next(pending)
            active.add(row)
        assert row in active
        peak = max(peak, len(active))
        assert status == ("done" if percent == 100 else "processing")
        if percent == 100:
            completed.append(row)
            active.remove(row)
        steps[row].append(percent)
    assert not active and peak == workers
    assert steps == [[5, 35, 70, 100]] * 8
    if workers == 1:
        assert completed == ORDER
    else:
        assert sorted(completed[:3]) == [0, 2, 6] and completed[3:] == ORDER[3:]
    # Compare labels/messages for each individual image as well as recording
    # the complete ordered stream, including its global progress, below.
    return [[v[:5] + v[6:] for v in events if v[0] == i] for i in range(8)]


def check_artifacts(record, replay=False):
    assert len(record["files"]) == 24 and set(record["result"]) == KEYS
    assert len(record["originals"]) == 8 and len(set(record["originals"])) == 1
    assert set(record["issued"]) == KEYS
    for i in range(8):
        item = record["result"][str(i)]
        assert item["verified"] and item["profile"] == IDS[i]
        assert (
            item["space"]
            == [
                "srgb",
                "adobe_rgb",
                "srgb",
                "prophoto_rgb",
                "prophoto_rgb",
                "srgb",
                "srgb",
                "prophoto_rgb",
            ][i]
        )
        assert item["ev"] == [-0.5, -0.125, -0.5, -0.25, 0.125, 0.75, -0.5, 0.0][i]
        assert item["radius"] == [14, 10, 14, 16, 10, 10, 14, 10][i]
        assert item["brightness"] == [0.5, 0.0, 0.5, -0.25, 0.0, 0.0, 0.5, 0.0][i]
        assert item["mtf"] == {3: {"value": 17}, 6: {"value": 39}}.get(i)
        assert all(
            len(item[k]) == 64 for k in ("tiff", "samples", "icc", "proof", "sidecar")
        )
        assert record["files"][f"02_DRV/{i:02}.tiff"] == item["tiff"]
        assert (
            record["files"][f"02_DRV/{i:02}.tiff.probraw.proof.json"] == item["proof"]
        )
        assert record["files"][f"01_ORG/{i:02}.dng.probraw.json"] == item["sidecar"]
        if not replay:
            start, end = (datetime.fromisoformat(record[k]) for k in ("start", "stop"))
            assert all(
                start <= datetime.fromisoformat(instant) <= end
                for instant in record["issued"][str(i)]
            )


def compare(report, workers, cli):
    assert report["cli"] == cli and report["workers"] == workers
    assert report["cached"] == (workers == 2)
    a, b, c = [report[k] for k in ("python", "rust", "control")]
    assert a["originals"] == b["originals"] == c["originals"]
    check_artifacts(a)
    check_artifacts(b)
    check_artifacts(c, replay=True)
    assert (
        check_progress(a["states"], workers)
        == check_progress(b["states"], workers)
        == check_progress(c["states"], 1)
    )
    assert c["files"] == b["files"] and c["issued"] == b["issued"]
    assert c["result"] == b["result"]
    assert set(report["direct"]) == set(report["same_times"]) == KEYS
    assert list(report["screens"]) == SCREENS
    for k in SCREENS:
        window = report["screens"][k]
        assert window["pixels"] == 0 and window["bounds"] is None
        assert window["dimensions"] == [[1440, 900]] * 2
        assert a["states"][k] == b["states"][k] == c["states"][k]
    stream_diff = a["states"][STEPS] != b["states"][STEPS]
    if workers == 1:
        assert not stream_diff
    changed = [key for key, v in a["files"].items() if b["files"][key] != v]
    for i in KEYS:
        for field in ("samples", "icc", "tiff"):
            assert a["result"][i][field] == b["result"][i][field]
        proof, sidecar = report["direct"][i]
        assert proof == [
            ".generated_at_utc",
            ".signature.signed_payload_sha256",
            ".signature.value",
        ]
        assert sidecar == ([] if i == "3" else [".created_at"]) + [
            ".outputs[0].rendered_at",
            ".updated_at",
        ]
        assert report["same_times"][i] == [[], []]
    assert len(changed) == 16
    print(
        f"{workers} por grupo · 8/8 TIFF y 24/24 archivos con tiempos comunes. Relojes reales con {len(changed)} diferencias. Orden de avisos distinto {stream_diff}."
    )
    return len(changed) + int(stream_diff)


def check(folder, cli, win):
    def read(name):
        return json.loads((folder / (name + ".json")).read_bytes())

    for name, n in [("inicial_perfiles", 1), ("lectura_perfiles", 4), ("precision", 8)]:
        report = read(name)
        a, b = [report[k]["result"] for k in ("python", "rust")]
        assert set(a) == set(b) == KEYS
        assert sum(a[k]["tiff"] == b[k]["tiff"] for k in KEYS) == n
    first = read("primer_paralelo")
    assert len(first["rust"]["result"]) == 8
    if win:
        assert len(first["python"]["result"]) == 7
        errors = [v[4] for v in first["python"]["states"][STEPS] if v[1] == "error"]
        assert len(errors) == 1 and "WinError 32" in errors[0]
    else:
        assert len(first["python"]["result"]) == 8
    serial, parallel = read("perfiles"), read("paralelo")
    assert serial["probe"] == parallel["probe"]
    return int(win) + compare(serial, 1, cli) + compare(parallel, 2, cli)
