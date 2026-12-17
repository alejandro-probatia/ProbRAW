"""Evidence for the decoder, calibration and signed-output checks."""

import json

SOURCE = "6fcf5d4079368f7a2ac1c4c9b7638b524bcfe83c8209a2a91d3afed5d12e8cc7"


def read(path):
    return json.loads(path.read_bytes())


def expected(method, cached, audit=None):
    version = {"dcb": "0.22.2", "amaze": "0.18.7"}[method]
    trace = {
        "reason": "missing_camera_matrix",
        "color_conversion": version,
        "demosaic": version,
        "camera_coefficients": "0.22.2",
        "from_cache": cached,
    }
    if audit is not None:
        trace["linear_audit"] = {"demosaic": "0.18.7", "from_cache": audit}
    return trace


def matrix(folder, report):
    reference = read(folder / "camara-beta.json")
    before = read(folder / "previa.json")
    after = read(folder / "conversion.json")
    old = read(folder / "cache.json")
    assert reference == {
        "source": SOURCE,
        "rawpy": "0.10.1",
        "libraw": [0, 18, 7],
        "camera": old["amaze_camera"],
        "python": old["amaze_camera"],
        "size": 274498784,
    }
    assert before["cli"] == report["previous"] and after["cli"] == report["cli"]
    assert before["method"] == after["method"] == "amaze"
    assert before["source"] == after["source"] == SOURCE
    assert before["shape"] == after["shape"] == [5520, 8288, 3]
    assert before["camera"] == after["camera"] == reference["python"]
    assert before["rgb_cam"] == after["rgb_cam"] and len(after["rgb_cam"]) == 3
    assert report["amaze"]["before"]["audit"] == after["camera"]
    assert (
        report["amaze"]["before"]["tiff"]
        == after["prophoto_rgb"]["tiff"]
        == old["amaze_prophoto"]
    )
    for space in ("prophoto_rgb", "srgb", "adobe_rgb"):
        a, b = before[space], after[space]
        assert a["trace"] is None
        assert b["trace"] == expected(
            "amaze", False, False if space == "prophoto_rgb" else None
        )
        assert {**a, "trace": b["trace"]} == b
        assert b["different"] == b["max"] == 0 and b["samples"] == 137249280
        assert b["expected"] == b["actual"] and len(b["expected"]) == 64
    assert (
        len({after[key]["tiff"] for key in ("prophoto_rgb", "srgb", "adobe_rgb")}) == 3
    )
    print(
        "Windows · AMaZE conserva la auditoría de la beta y coincide con el cálculo independiente en los tres espacios lineales."
    )


def tracks(folder, run, previous):
    win = folder.name == "windows"
    report = read(folder / "recorridos.json")
    assert report["cli"] == run["cli"] != report["previous"] == previous["cli"]
    assert report["source"] == SOURCE
    raw = read(folder / "lineal.json")
    assert report["dcb"]["before"]["audit"] == raw["camera"]["rust"]
    assert report["dcb"]["before"]["tiff"] == raw["prophoto"]["rust"]
    methods = ["dcb", "amaze"] if win else ["dcb"]
    assert set(report) == {"cli", "previous", "source", *methods}
    histories = {"camara": [], "control": []}
    for method in methods:
        steps = report[method]
        before, new, repeat = [steps[k] for k in ("before", "upgrade", "repeat")]
        assert before["trace"] is None
        for key in ("tiff", "audit"):
            assert before[key] == new[key] == repeat[key] and len(before[key]) == 64
        assert before["cache"] and set(before["cache"]) <= set(new["cache"])
        assert len(before["cache"]) == (2 if method == "dcb" else 7)
        assert len(new["cache"]) == len(before["cache"]) + int(win)
        assert new["cache"] == repeat["cache"]
        assert new["trace"] == (expected(method, False, True) if win else None)
        assert repeat["trace"] == (expected(method, True, True) if win else None)
        assert steps["camara"]["audit"] == new["audit"]
        for name, history in histories.items():
            batch = steps[name]
            assert batch["trace"] == (repeat["trace"] if name == "camara" else None)
            assert (
                len(batch["proof"]) == len(batch["tiff"]) == len(batch["audit"]) == 64
            )
            assert (
                batch["verified"] == 0
                and batch["altered"] == 2
                and batch["status"] == "failed"
            )
            history.append(batch["trace"])
            assert batch["history"] == history
    if win:
        matrix(folder, report)
    other = read(folder / "tiempos/firmas/rust-derivar.json")
    gui = read(folder / "gui.json")
    assert gui["cli"] == run["cli"] and gui["desktop"] == run["desktop"]
    assert gui["probe"] == other["probe"] and gui["plan"] == other["plan"]
    assert (
        gui["originals"] == other["originals"] and SOURCE in gui["originals"].values()
    )
    for name in ("reducida", "completa"):
        item = gui["states"][name]
        assert item["history"] == 2 and item["entrypoint"] == "gui_single_develop"
        assert (
            item["embedded_execution"]
            == item["execution"]
            == (expected("dcb", False) if win else None)
        )
        assert (
            item["proof_settings"] == item["embedded_settings"]
            and len(item["proof_settings"]) == 64
        )
        assert (
            item["status"] == "signed"
            and item["proof"]["exit"] == item["c2pa"]["exit"] == 0
        )
        assert item["pixels"] == other["states"][name]["pixels"]
        assert item["tiff_size"] == [5520, 8288, 3] and item["depth"] == 16
    print(
        f"{folder.name} · Comprobados el cambio de caché, el historial, las firmas y el rechazo de {2 * len(methods)} informes modificados."
    )
