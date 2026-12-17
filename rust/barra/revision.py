"""Review geometry, real Qt input and task completion separately from pixel equality."""

from itertools import combinations
from math import isclose

from barra.comparar import RUST, read


def overlap(a, b):
    x, y, w, h = a["rect"]
    i, j, u, v = b["rect"]
    return x < i + u and i < x + w and y < j + v and j < y + h


def visible(item):
    return item["visible"] == item["rect"][2:] and item["hits"] == [True] * 9


def defects(states):
    return (
        sum(
            any(overlap(a, b) for a, b in combinations(state["tools"], 2))
            for state in states
        ),
        sum(not visible(state["zoom"]) for state in states),
        sum(not all(map(visible, state["tools"])) for state in states),
    )


def check_sizes(current, old):
    native, beta = current["rust"], current["python"]
    plan = {item["label"]: item for item in current["plan"]}
    assert len(plan) == len(current["plan"]) == 48
    assert set(plan) == native["states"].keys() == beta["states"].keys()
    assert len({item["width"] for item in plan.values()}) == 40
    assert len(old["plan"]) == 36 and all(
        plan[item["label"]] == item for item in old["plan"]
    )
    before = old["rust"]["states"]
    assert defects(before.values()) == (27, 27, 26)
    assert defects(beta["states"].values()) == (35, 36, 32)
    assert before["w602"]["bar"]["rect"][2:] == [626, 38]
    assert before["w602"]["tools"][0]["visible"] == [48, 21]
    a, b = beta["states"]["w602"]["tools"][:2]
    assert a["rect"][0] + a["rect"][2] - b["rect"][0] == 12
    assert not visible(beta["states"]["w602"]["zoom"])
    for label, step in plan.items():
        width = step["width"]
        reference = beta["states"][label]
        state = native["states"][label]
        assert reference["window"] == state["window"] == [1800, 1020]
        assert width == state["requested"] == state["width"] == reference["width"]
        assert reference["text"] == state["text"] == step["scale"]
        height = 73 if width < 600 else 40
        assert state["bar"]["rect"] == [0, 0, width, height]
        assert state["bar"]["visible"] == [width, height]
        controls = [*state["tools"], state["file"], state["zoom"]]
        baseline = [*reference["tools"], reference["file"], reference["zoom"]]
        assert len(controls) == len(baseline) == 16
        for index, (control, ref) in enumerate(zip(controls, baseline, strict=True)):
            x, y, w, h = control["rect"]
            assert visible(control) and control["enabled"] and h == 30
            assert (
                x >= 7
                and x + w <= width - 7
                and y == (38 if width < 600 and index >= 8 else 5)
            )
            if index < 14:
                for key in ("name", "checked", "icon"):
                    assert control[key] == ref[key]
                assert w >= (48 if index == 0 else 34)
            if width >= 677:
                assert control["rect"] == ref["rect"]
        assert not any(overlap(a, b) for a, b in combinations(controls, 2))
        assert state["zoom"]["rect"][2] >= 52 and state["file"]["rect"][2] >= 32
    for side in (native, beta):
        assert set(side["keyboard"]) == {"420", "602", "688"}
        for sequence in side["keyboard"].values():
            assert len(sequence) == 14 and all(item[0] for item in sequence)
            if side is native:
                assert all(item[1] == item[2:] for item in sequence)


def check_actions(current, interim):
    native = current["rust"]
    assert not native["alerts"] and len(current["originals"]) == 6
    clicks = native["clicks"]
    assert len(clicks) == 60 and {d["button"] for d in clicks} == set(range(14))
    assert all(
        d["ready"] and d["visible"] == d["size"] and d["fired"] == 1 for d in clicks
    )
    ref = current["python"]["clicks"]
    assert len(ref) == 33 and all(d["hit"] for d in ref)
    assert sum(d["text"] != f"{round(d['scale'] * 100)}%" for d in ref) == 12
    for j, width in enumerate((420, 602, 688)):
        row = clicks[j * 17 : j * 17 + 17]
        assert [d["button"] for d in row] == [
            0,
            0,
            1,
            1,
            5,
            2,
            3,
            4,
            5,
            6,
            7,
            8,
            8,
            9,
            9,
            10,
            11,
        ]
        assert [d["button"] for d in ref[j * 11 : j * 11 + 11]] == [
            d["button"] for d in row[:11]
        ]
        assert row[0]["dual"] and not row[1]["dual"]
        assert not row[2]["sides"] and row[2]["width_after"] > width
        assert row[3]["sides"] and row[3]["width_after"] == width
        assert [d["tool"] for d in row[11:]] == [8, 0, 9, 0, 10, 11]
        assert row[9]["rotation"] == -90 and row[10]["rotation"] == 0
        for index, d in enumerate(row):
            assert d["pixels"] == [480, 320]
            assert d["text"] == f"{round(100 * d['scale'])}%"
            width_px, height_px = d["pixels"] if index != 9 else d["pixels"][::-1]
            vw, vh = d["viewport"]
            fit = min(vw / width_px, vh / height_px)
            expected = {5: fit / 1.25, 7: 1}.get(index, fit)
            assert isclose(d["scale"], expected, abs_tol=1e-9)
    previous = interim["rust"]["clicks"][-6:]
    assert [d["button"] for d in previous] == [12, 13] * 3
    assert all(d["stalled"] and d["disabled"] and not d["polling"] for d in previous)
    tasks = clicks[51:]
    assert [d["button"] for d in tasks] == [12] + [12, 13] * 3 + [13, 13]
    assert all(
        d["pending"] and d["polling"] and "stalled" not in d and not d["timer_before"]
        for d in tasks
    )
    assert tasks[0]["status"] == "Seleccione fotografías RAW para preparar la caché 1:1"
    for task, counts in zip(
        tasks[1:], [(0, 1, 0), (0, 2, 0)] * 3 + [(1, 0, 1), (0, 1, 1)], strict=True
    ):
        created, reused, errors = counts
        assert (
            task["status"]
            == f"Caché 1:1 · {created} creadas · {reused} reutilizadas · {errors} errores"
        )


def audit(folder, run):
    old, interim, current = [
        read(folder / (name + ".json")) for name in ("anterior", "bloqueo", "ahora")
    ]
    previous = read(RUST / "altura/results" / folder.name / "packages.json")
    previous = next(iter(previous.values()))["run"]
    for field in ("cli", "desktop"):
        assert old[field] == previous[field]
        assert current[field] == run[field]
    assert len({s["probe"] for s in [old, interim, current]}) == 3
    check_sizes(current, old)
    check_actions(current, interim)
    pairs = read(folder / "pares.json")
    for case, proof in (("caso", current), ("base", old)):
        assert len(pairs[case]) == 8
        assert set(pairs[case]) == {
            step["label"] for step in proof["plan"] if step["capture"]
        }
        for label, row in pairs[case].items():
            assert row["sizes"] == [[1800, 1020]] * 2
            for side in ("rust", "python"):
                assert row[side] == proof["images"][side + "-" + label + ".png"]
    print(
        f"{folder.name} · 48 estados del visor, 6048 puntos, 42 focos y 60 pulsaciones. Comprobadas 9 tareas de caché."
    )


def geometry(folder, win):
    data = read(folder / "visual.json")
    areas = read(folder / "zonas.json")
    assert areas.keys() == data.keys()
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
            {"3", "5", "6", "7", "ab", "curve", "empty", "table", "cards"}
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
        assert row["native"]["viewer_toolbar"] == [
            295,
            152 if win else 144,
            width - 678,
            40,
        ]
        assert set(areas[size]) == row["windows"].keys()
        for page, measurement in areas[size].items():
            assert measurement["count"] == row["windows"][page]["different_pixels"]
            assert measurement["viewer"] == 0
            if page not in ("6", "empty", "table", "cards"):
                assert measurement["outside_bar"] == 0
                if width != 1280:
                    assert measurement["outside_zoom"] == 0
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
        f"{folder.name} · 11/48 ventanas idénticas. En 15 solo cambia el zoom. Sin cambios en la zona de imagen."
    )
