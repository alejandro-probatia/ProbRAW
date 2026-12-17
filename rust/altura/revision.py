"""Audit the reachable controls separately from the equal-size comparisons."""

import json


def read(path):
    return json.loads(path.read_bytes())


def verify(folder, run, win):
    previous = read(folder / "base.json")
    reference = read(folder / "beta.json")
    probe = read(folder / "prueba.json")
    assert probe["desktop"] == run["desktop"] != probe["probe"]
    assert probe["cli"] == run["cli"]
    checks = {
        "sessionTop",
        "sessionBottom",
        "pathsTab",
        "edgeButton",
        "pitchTab",
        "pixelPitch",
        "lastTab",
        "lastAction",
        "firstAction",
        "picker",
        "clearSamples",
        "returnPicker",
    }
    assert len(probe["captures"]) == 21
    for width, height in ((1366, 768), (1280, 700), (1440, 900)):
        key = str(height)
        actual = [width, height]
        beta = reference[key]
        old = previous[key]
        expected = [width, max(height, 890 if win else 858)]
        assert (
            beta["window"][:2]
            == beta["final"]
            == old["window"][:2]
            == old["final"][:2]
            == expected
        )
        q = probe["screens"][key]
        assert q["window"][:2] == q["final"][:2] == actual
        assert q["window"][3] == (552 if win else 540)
        for name in checks:
            focused, hit, w, h, target_w, target_h = q[name]
            assert (
                focused and hit and (w, h) == (target_w, target_h) and w > 0 and h > 0
            ), name
        assert (q["pathsTabCount"], q["pitchTabCount"], q["lastTabCount"]) == (
            15,
            10,
            9,
        )
        assert q["graph"][1] == 320
        assert q["head"][0] == (370 if height == 900 else 356)
        assert beta["clearSamples"][:2] == [True, True]
        assert beta["clearSamples"][4] < beta["buttonHint"] <= q["clearSamples"][4]
        assert beta["picker"][4] < q["picker"][4]
    print(
        f"{folder.name} · 36 comprobaciones de foco y visibilidad, 102 pulsaciones de Tab. Las tres ventanas se ajustan a las alturas solicitadas."
    )


def geometry(folder, win):
    data = read(folder / "visual.json")
    low = 890 if win else 858
    assert set(data) == {"1800x1020", "1440x900", f"1366x{low}", f"1280x{low}"}
    for size, row in data.items():
        assert row["requested"] == size
        width, height = map(int, size.split("x"))
        assert len(row["windows"]) == 12 and all(
            v["size"] == [width, height] for v in row["windows"].values()
        )
        changed = {
            key for key, pair in row["windows"].items() if pair["different_pixels"]
        }
        assert changed == (
            {"6", "empty", "table", "cards"}
            if width != 1280
            else {"1", "3", "5", "6", "7", "ab", "curve", "empty", "table", "cards"}
        )
        lab = row["lab"]
        assert (
            lab["actions"]
            and lab["decode"]
            and not lab["differences"]
            and lab["after_reference_refresh"]
        )
        assert (
            lab["catalogue"]["saved"]
            and lab["catalogue"]["reopened"]
            and lab["catalogue"]["swatches"] == 24
        )
        assert (
            len(row["python"]) == len(row["native"]) == 25
            and row["python"].keys() == row["native"].keys()
        )
        diff = {
            k: [p, row["native"][k]]
            for k, p in row["python"].items()
            if row["native"][k] != p
        }
        assert diff == row["differences"]
        if width == 1280:
            y = 152 if win else 144
            assert diff.pop("viewer_toolbar") == [[295, y, 602, 40], [295, y, 626, 38]]
        assert set(diff) == {"slider_sharpen", "spin_mtf_pixel_pitch_um"}
        for (x, y, w, h), native in diff.values():
            assert native == [x, y + (40 if win else 80), w, h]
        assert set(row["rgb"]) == {"screen", "srgb"}
        assert all(
            c["different"] == 0
            and c["samples"] == 1036800
            and c["python_sha256"] == c["native_sha256"]
            for c in row["rgb"].values()
        )
        if height == low:
            small = row["compact"]
            requested = 768 if width == 1366 else 700
            assert (
                small["requested"] == f"{width}x{requested}"
                and small["reference"] == size
            )
            assert small["native"].keys() == row["native"].keys()
            assert set(small["images"]) == {"0", "1", "2", "3", "5", "6", "7"}
            assert small["signals"] == {
                name: plane["python_sha256"] for name, plane in row["rgb"].items()
            }
            assert small["native"]["mtf_graph_tabs"][2:] == [356, 320]
            assert small["native"]["main_tabs"][3] == requested - (148 if win else 142)
    print(
        f"{folder.name} · 26/48 ventanas completas idénticas a igual tamaño. Coinciden los planos RGB en los seis tamaños."
    )


def recheck_mtf(folder, run, win):
    from panel_mtf.revision import (
        check_buttons,
        check_csv,
        coordinates,
        destination,
        selection,
    )

    previous = folder.parents[2] / "panel_mtf/results" / folder.name
    probes = set()
    steps = 0
    controls = 0
    direct = {}
    for group in ("panel", "medida", "cambio", "mapeo", "destino"):
        path = group + ".json"
        older = read(previous / path)
        baseline = older["current"]
        current = read(folder / "mtf" / path)["current"]
        direct[group] = current
        assert current["plan"] == baseline["plan"]
        assert current["desktop"] == run["desktop"] and current["cli"] == run["cli"]
        probes.add(current["probe"])
        assert not current["rust"]["changed"]
        assert (
            current["rust"]["originals"]
            == current["python"]["originals"]
            == baseline["rust"]["originals"]
        )
        for step in current["plan"]:
            label = step["label"]
            steps += 1
            controls += int("button" in step)
            a, b = [current[k]["states"][label] for k in ("python", "rust")]
            old = baseline["rust"]["states"][label]
            assert a["hits"] == b["hits"] == int("button" in step)
            assert a["source"] == b["source"] == old["source"]
            assert a["dialogs"] == b["dialogs"]
            assert b["messages"] == old["messages"]
            assert b["metrics"] == old["metrics"]
            check_buttons(b, step.get("width", 370))
            if group == "medida":
                assert a["metrics"] == b["metrics"]
                assert a["graph"] == b["graph"]
        if group == "destino":
            destination({"current": current, "previous": older["previous"]}, win)
        if group == "cambio":
            selection({"current": current, "previous": older["previous"]})
    assert (
        steps == 57
        and controls == 28
        and len(probes) == 1
        and run["desktop"] not in probes
    )
    p, q = (direct["medida"][k]["states"] for k in ("python", "rust"))
    old = read(previous / "medida.json")["current"]["rust"]["states"]
    for label in ("copiar", "optima", "editar"):
        a, b = p[label]["clipboard"], q[label]["clipboard"]
        assert a["except_time"] == b["except_time"]
        assert a["fields"] == b["fields"] == old[label]["clipboard"]["fields"]
        assert a["curves"] == b["curves"] == old[label]["clipboard"]["curves"]
    for label, csv in (("copiar", "exportar"), ("editar", "datos")):
        result = q[csv]["written"]
        check_csv(p[csv]["written"], result, win)
        assert result["curves"] == q[label]["clipboard"]["curves"]
        assert result["fields"] == q[label]["clipboard"]["fields"]
    coordinates(direct["mapeo"], q["copiar"]["clipboard"])
    print(
        f"{folder.name} · 57 estados de Nitidez y 28 pulsaciones. Se conservan las mediciones, los CSV y los originales."
    )
