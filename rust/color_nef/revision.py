"""Compare final pixels and scale, independently of how early a load was interrupted."""

from navegacion.revision import SOURCE, read, signals


def verify_actions(actions, target, controls):
    initial, detail = target["primera"], target["real"]
    for case, document in actions.items():
        rows = document["states"]
        assert document["originals"]["A.NEF"] == SOURCE
        for step in document["plan"]:
            label = step["label"]
            row = rows[label]
            expected = "B.tiff" if label == "cancelar" else "A.NEF"
            assert row["photo"] == row["marked"] == row["strip"] == expected
            assert row["tile"] == initial["tile"]
            assert row["enabled_end"] and row["idle"] and not row["promoting"]
            if label != "directa":
                assert row["disabled"] == 0
            if "provisional" in row:
                assert row["guarded_first"] and row["provisional"] == initial["provisional"]
            if label == "cancelar":
                assert row["loading"] and row["guarded"] and row["enabled"]
                assert row["selected"] == step["next"] == expected
                assert row["attempt"] >= step["delay"] == 260
                assert not row["overview"] and signals(row) == controls[expected]
                continue
            reduced = (
                label in {"exposicion", "directa", "reducida"}
                or label == "primera" and case not in {"cache", "precisa"}
            )
            assert row["overview"] == reduced
            ref = initial if reduced else detail
            assert row["image"] == ref["image"]
            if label == "real":
                assert row["scale"] == 1
            if label in {"primera", "directa"} and reduced:
                assert row["scale"] == initial["scale"]
            if case == "editar" and label in {"exposicion", "real", "rehacer"}:
                assert row["exposure"] == 0.25 and row["undo"] and not row["redo"]
                assert row["rgb"] != ref["rgb"] and row["srgb"] != ref["srgb"]
            else:
                assert row["exposure"] == 0 and signals(row) == signals(ref)

    edit = actions["editar"]["states"]
    assert edit["deshacer"]["redo"] and not edit["deshacer"]["undo"]
    assert signals(edit["real"]) == signals(edit["rehacer"])
    contrast = actions["comparar"]["states"]["comparar"]
    assert contrast["before_image"] == detail["image"]
    assert len(contrast["before"]) == 64
    sample = actions["muestra"]["states"]["muestra"]
    assert sample["sample_size"] == detail["image"] and sample["reading"] == "ok"
    cache = actions["cache"]["states"]
    assert all(r["cache"] and not r["overview"] for r in cache.values())
    assert not actions["precisa"]["states"]["primera"]["cache"]

    exports = []
    for scenario, signed in [("derivar", True), ("sin_sello", False)]:
        rows = actions[scenario]["states"]
        a, b = rows["reducida"], rows["completa"]
        for row in (a, b):
            assert row["tiff_size"] == [5520, 8288, 3] and row["depth"] == 16
            assert all(len(row[h]) == 64 for h in ("tiff", "pixels", "render"))
            assert row["proof"]["exit"] == 0
            if signed:
                assert row["status"] == "signed" and row["c2pa"]["exit"] == 0
            else:
                assert row["status"] == "local_c2pa_failed" and "c2pa" not in row
            exports.append((row["pixels"], row["render"]))
        assert (a["tiff"] != b["tiff"]) == signed
        assert a["tags"].keys() == b["tags"].keys()
        changed = {tag for tag, value in a["tags"].items() if b["tags"][tag] != value}
        assert changed <= ({"52545"} if signed else set())
    assert len(set(exports)) == 1


def navigation(folder, run):
    raw = read(folder / "camera.json")
    assert raw["cli"] == run["cli"]
    assert raw["source"] == raw["hashes"]["bare"] == raw["hashes"]["accent"] == SOURCE
    native = read(folder.parent / "linux/camera.json")
    win = folder.name == "windows"
    for kind, size in [
        ("strip", [220, 146] if win else [220, 147]),
        ("provisional", [1620, 1080] if win else [2600, 1733]),
    ]:
        values = raw[kind]
        assert values["beta"] == values["bare"] == values["accent"]
        assert values["bare"][:2] == size
        assert values["native"] == native[kind]["beta"]
        assert values["dng"] is values["truncated"] is values["missing"] is None

    path = folder / "tiempos"
    cases = {"control", "otras", "antes", "durante", "tarde", "triple", "volver", "abrir"}
    observers = set()
    seen = set()

    def evidence(group, side, case):
        file = path / group / f"{side}-{case}.json"
        seen.add(file)
        doc = read(file)
        assert doc["side"] == side
        assert {step["label"] for step in doc["plan"]} == doc["states"].keys()
        if "A.NEF" in doc["originals"]:
            assert doc["originals"]["A.NEF"] == SOURCE
        if side == "rust":
            assert (doc["desktop"], doc["cli"]) == (run["desktop"], run["cli"])
            observers.add(doc["probe"])
        return doc

    beta = {c: evidence("beta", "python", c) for c in cases}
    current = {c: evidence("actual", "rust", c) for c in cases}
    first = {c: evidence("repetir", "rust", c) for c in ("abrir", "durante", "triple", "volver")}
    actions = {
        c: evidence(group, "rust", c)
        for group, scenarios in (
            ("detalle", ["comparar", "nitidez", "muestra", "cancelar"]),
            ("acciones", ["directa", "precisa", "cache", "editar"]),
            ("firmas", ["derivar", "sin_sello"]),
        )
        for c in scenarios
    }
    timed = {s: evidence("aislada", s, "abrir") for s in ("python", "rust")}
    late = evidence("aislada", "rust", "tarde")
    assert len(observers) == 1 and run["desktop"] not in observers
    assert set(path.rglob("*.json")) == seen
    target = beta["abrir"]["states"]
    prior = folder.parents[2] / "reducida/results" / folder.name
    legacy = read(prior / "tiempos/beta/python-abrir.json")["states"]
    provisional = legacy["primera"]
    assert (
        target["primera"]["tile"] == read(folder.parent / "linux/tiempos/beta/python-abrir.json")["states"]["primera"]["tile"]
    )
    assert target["primera"]["provisional"] == native["provisional"]["beta"][-1]
    for k in ("primera", "real"):
        assert (signals(legacy[k]) != signals(target[k])) == win
        assert legacy[k]["scale"] == target[k]["scale"]
        assert current["abrir"]["states"][k]["srgb"] == read(
            folder.parent / "linux/tiempos/actual/rust-abrir.json"
        )["states"][k]["srgb"]
    assert provisional["image"] == [1800, 1199]
    assert provisional["tile_image"] == [132, 88] and len(provisional["tile"]) == 64
    assert provisional["preview_image"] == raw["provisional"]["bare"][:2]
    assert (target["real"]["image"], target["real"]["scale"]) == ([8288, 5520], 1)
    controls = {
        item["photo"]: signals(item)
        for case in ("otras", "control")
        for item in beta[case]["states"].values()
    }
    assert set(controls) == {"B.tiff", "C.tiff", "E.tiff"}
    assert len({v[1] for v in controls.values()}) == 3
    for phase in (current, first, {"tarde": late}):
        for case, data in phase.items():
            reference = beta[case]
            assert reference["originals"] == data["originals"]
            assert reference["plan"] == data["plan"]
            for step in data["plan"]:
                label = step["label"]
                row = data["states"][label]
                old = reference["states"][label]
                expected = step.get("last", step.get("next", step.get("photo", "A.NEF")))
                assert old["photo"] == old["strip"] == expected and old["enabled_end"]
                assert row["idle"] and row["disabled"] == 0 and row["enabled_end"]
                assert row["strip"] == row["photo"] == row["marked"] == expected
                assert 0 < row["first"] <= row["ready"]
                if "A.NEF" in data["originals"]:
                    assert row["tile_image"] == provisional["tile_image"]
                    assert row["tile"] == provisional["tile"]
                if "provisional" in row:
                    assert row["first_file"] == "A.NEF" and row["guarded_first"]
                    assert row["provisional"] == provisional["provisional"]
                    assert row["preview_image"] == provisional["preview_image"]
                    if "next" in step:
                        assert row["first"] <= row["attempt"]
                else:
                    assert row["first_file"] == expected
                assert row["scale"] == old["scale"]
                if expected in controls:
                    assert not row["overview"]
                    assert signals(row) == signals(old) == controls[expected]
                if "next" in step:
                    assert row["enabled"] and row["selected"] == step["next"]
                    assert row["attempt"] >= step["delay"]
                    assert row["loading"] == row["guarded"] == (case != "antes")
                    if "last" in step:
                        assert row["third_enabled"] and row["third"] == step["last"]
                if case == "abrir":
                    assert signals(row) == signals(target[label])
                    assert row["overview"] == (label == "primera")
                    assert not row["promoting"] and not row["cache"]
                    assert row["rgb"] != provisional["provisional"]
                    assert row["samples"] and row["processes"] and row["rss_peak"]
                    if label == "primera":
                        assert row["first"] < row["ready"] and row["guarded_first"]
                    else:
                        assert row["scale"] == 1 and "provisional" not in row
    assert all("provisional" in d["abrir"]["states"]["primera"] for d in (current, first))
    assert "provisional" in late["states"]["tarde"]
    reference = {
        **target,
        "primera": {
            **target["primera"],
            "tile": provisional["tile"],
            "provisional": provisional["provisional"],
        },
    }
    verify_actions(actions, reference, controls)
    compare_color(folder, run)
    for side, evidence_set in timed.items():
        for key in ["primera", "real"]:
            step = evidence_set["states"][key]
            assert step["photo"] == step["strip"] == "A.NEF"
            assert signals(step) == signals(target[key])
            source = provisional if side == "rust" else target["primera"]
            assert step["tile"] == source["tile"]
            assert step["scale"] == target[key]["scale"]
            assert 0 < step["first"] <= step["ready"] and step["rss_peak"] > 0
            if side == "rust":
                assert not step["promoting"] and step["overview"] == (key == "primera")
        assert evidence_set["states"]["primera"]["provisional"] == source["provisional"]
    earlier = read(folder.parents[2] / "incrustada/results" / folder.name / "tiempos/actual/rust-abrir.json")
    assert signals(earlier["states"]["primera"]) == signals(legacy["real"])
    assert all(
        r["states"]["primera"]["rss_peak"] < earlier["states"]["primera"]["rss_peak"]
        for r in (current["abrir"], first["abrir"], timed["rust"])
    )
    print(
        folder.name,
        "· Ocho recorridos a la misma escala. Vista reducida y 1:1 exactos con la referencia 0.22.2.",
        "Los TIFF con Proof coinciden antes y después de ampliar.",
        "Los firmados con C2PA difieren en bytes, con verificación de ambas firmas.",
    )

def compare_color(folder, run):
    original = read(folder / "tiempos/firmas/rust-sin_sello.json")
    controlled = read(folder / "cruce.json")
    for key in ("side", "probe", "desktop", "cli", "originals", "plan"):
        assert controlled[key] == original[key]
    win = folder.name == "windows"
    opposite = folder.parent / ("linux" if win else "windows")

    def profile(directory):
        return next(
            line.split()[0] for line in (directory / "payload.sha256").read_text(encoding="utf8").splitlines()
            if line.endswith("  tools/argyll/ref/ProPhoto.icm")
        )

    assert profile(folder) != profile(opposite)
    for label in ("reducida", "completa"):
        a, b = (case["states"][label] for case in (original, controlled))
        assert a["tags"]["34675"] == profile(folder) and b["tags"]["34675"] == profile(opposite)
        assert a["pixels"] == b["pixels"] and a["tiff"] != b["tiff"]
        assert b["status"] == "local_c2pa_failed" and b["proof"]["exit"] == 0
        assert b["overview"] == (label == "reducida")
    assert controlled["states"]["reducida"]["tiff"] == controlled["states"]["completa"]["tiff"]
    other = read(opposite / "tiempos/firmas/rust-sin_sello.json")["states"]["reducida"]
    assert other["pixels"] == controlled["states"]["reducida"]["pixels"] == a["pixels"]
    assert other["tiff"] == controlled["states"]["reducida"]["tiff"] != a["tiff"]
    trace, control = read(folder / "lineal.json"), read(opposite / "lineal.json")
    assert trace["cli"] == run["cli"] and trace["source"] == SOURCE
    assert trace["libraw"] == [0, 22, 2] and trace["rawpy"] == "0.28.0"
    assert trace["rank"] == 3 and not trace["empty"]
    prior = folder.parents[2] / "reducida/results" / folder.name
    before = read(prior / "lineal.json")
    for key in ("source", "spec", "recipe", "mosaic", "camera"):
        assert trace[key] == before[key]
    for key in ("source", "spec", "mosaic", "camera", "prophoto"):
        assert trace[key] == control[key]
    assert trace["mosaic"][0] == [5520, 8288]
    for key in ("camera", "prophoto"):
        entry = trace[key]
        assert entry["python"] == entry["rust"] and entry["rgb"][0] == [5520, 8288, 3]
    assert trace["prophoto"]["rgb"] != trace["camera"]["rgb"]
    assert (trace["prophoto"] != before["prophoto"]) == win
    if win:
        assert before["empty"] and before["prophoto"] == before["camera"]
        guard = read(folder / "integridad.json")
        assert guard["source"] == SOURCE and guard["cli"] == trace["cli"]
        assert guard["ok"] == {"exit": 0, "tiff": trace["prophoto"]["rust"]}
        assert guard["missing"] == {"exit": 125, "tiff": None}
        test = read(folder / "cache.json")
        assert test["old"] == before["cli"] and test["cli"] == run["cli"]
        assert test["source"] == SOURCE and test["cache"] == [2, 3, 3]
        assert test["old_color"] == before["prophoto"]["rust"]
        assert test["warm"] == test["corrected"] == trace["prophoto"]["rust"]
        for key in ("srgb", "adobe_rgb"):
            assert test[key] == test["ref_" + key]
        assert test["amaze_camera"] == test["amaze_previous"]
        assert len({test[k] for k in (
            "corrected", "amaze_camera", "amaze_prophoto", "srgb", "adobe_rgb", "old_color"
        )}) == 6
    print(folder.name, "· RGB de cámara conservado y ProPhoto lineal idéntico en ambos sistemas.")
