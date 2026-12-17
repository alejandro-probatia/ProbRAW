"""Assert the previous failure and the result after real focus and mouse events."""

import json

SCENES = {
    "1280-0": (1280, 700),
    "1366-0": (1366, 768),
    "1440-0": (1440, 900),
    **{f"1800-{size}": (1800, 1020) for size in (0, 270, 280, 390, 630)},
}


def read(path):
    return json.loads(path.read_bytes())


def panel(folder, run):
    previous = read(folder / "anterior.json")
    current = read(folder / "panel.json")
    assert previous["cli"] == current["cli"] == run["cli"]
    previous_run = next(
        iter(
            read(
                folder.parents[2] / "color_nef/results" / folder.name / "packages.json"
            ).values()
        )
    )["run"]
    assert (
        previous["desktop"]
        == previous_run["desktop"]
        != run["desktop"]
        == current["desktop"]
    )
    assert len({v[k] for v in (previous, current) for k in ("desktop", "probe")}) == 4
    assert previous["screens"].keys() == current["screens"].keys() == SCENES.keys()
    assert (
        previous["captures"].keys()
        == current["captures"].keys()
        == {f"rust-{name}-{state}.png" for name in SCENES for state in ("top", "end")}
    )
    original = previous["screens"].values()
    assert sum(all(v["atTop"][:7]) for v in original) == 1
    assert (
        max(v["scroll"][0] for v in original),
        max(v["cards"][0] for v in original),
    ) == ((213, 399) if folder.name == "windows" else (248, 486))
    expected = [item for n in range(1, 6) for item in (str(n), "Ver", "Color")]
    for name, dims in SCENES.items():
        old = previous["screens"][name]
        now = current["screens"][name]
        assert old["width"][:3] == now["width"][:3] and tuple(now["width"][:2]) == dims
        requested = int(name.split("-")[1])
        if requested:
            assert now["width"][2] == requested
        assert old["data"] == now["data"] == [5, 15, 3, 15, True, True]
        assert (old["scroll"][0] > 0) == (requested != 630)
        assert old["cards"][0] > 0 and old["steps"] == 240
        assert old["backward"] == [False, False] and len(old["tab"]) == 7
        assert now["scroll"][0] == now["cards"][0] == 0
        assert now["groupHelp"] and now["legend"] and now["text"] == [21, 0]
        assert now["atTop"][:7] == [True] * 7 and now["access"] == [True] * 10
        assert now["cardTabs"] == [15, 15]
        assert [button[0] for button in now["actions"]] == expected
        assert all(ok and width >= minimum for _, ok, width, minimum in now["actions"])
        assert (
            now["fifth"][:2] == [True, True]
            and now["lastCard"]
            and now["selection"] == 4
        )
        assert now["steps"] == 130 and [b[0] for b in now["tab"]] == list(range(10))
        assert all(ok and w >= minimum for _, ok, w, minimum in now["tab"])
        assert now["backward"] == [True, True] and now["return"]
        assert now["graph"][0] >= 145 and now["graph"][1] >= 170
    print(folder.name, "· 8 tamaños, 80 controles y 120 botones de fichas accesibles.")
