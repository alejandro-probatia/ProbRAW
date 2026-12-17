"""Checks for camera previews, replacement, measurements and real-size viewing."""

from navegacion.revision import SOURCE, read, signals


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
    first = {c: evidence("primera", "rust", c) for c in ("abrir", "durante", "triple", "volver")}
    assert len(observers) == 1 and run["desktop"] not in observers
    assert set(path.rglob("*.json")) == seen
    target = beta["abrir"]["states"]
    provisional = target["primera"]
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
    for phase in (current, first):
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
                if expected in controls:
                    assert signals(row) == signals(old) == controls[expected]
                if "next" in step:
                    assert row["enabled"] and row["selected"] == step["next"]
                    assert row["attempt"] >= step["delay"]
                    assert row["loading"] == row["guarded"] == (case != "antes")
                    if "last" in step:
                        assert row["third_enabled"] and row["third"] == step["last"]
                if case == "abrir":
                    assert signals(row) == signals(target["real"])
                    assert row["rgb"] != provisional["provisional"]
                    assert row["samples"] and row["processes"] and row["rss_peak"]
                    if label == "primera":
                        assert row["first"] < row["ready"] and row["guarded_first"]
                    else:
                        assert row["scale"] == 1 and "provisional" not in row
    assert "provisional" in current["tarde"]["states"]["tarde"]
    if win:
        previous = read(folder.parents[2] / "navegacion/results/windows/tiempos/actual/rust-abrir.json")
        probes = {True: set(), False: set()}
        for i in range(1, 5):
            prior = i in {1, 4}
            pair = read(folder / "control" / f"{i}.json")
            observed = pair["states"]
            expected = previous if prior else current["abrir"]
            assert all(
                pair[key] == expected[key]
                for key in ("cli", "desktop", "side", "plan", "originals")
            )
            probes[prior].add(pair["probe"])
            for image in observed.values():
                assert signals(image) == signals(target["real"])
                assert image["strip"] == image["photo"] == image["marked"] == "A.NEF"
                assert image["idle"] and image["enabled_end"] and not image["disabled"]
            p = observed["primera"]
            if prior:
                assert "provisional" not in p and 0 < p["first"] <= p["ready"]
            else:
                assert p["first"] < p["ready"] and p["guarded_first"]
                assert p["tile"] == provisional["tile"]
                assert p["provisional"] == provisional["provisional"]
        assert len(probes[True]) == 1 and probes[False] == observers
        assert probes[True].isdisjoint(observers)
    print(folder.name, "· Miniatura y provisional exactas. 1:1 exacto. Última selección correcta. Sigue pendiente la etapa intermedia a 1800 píxeles.")
