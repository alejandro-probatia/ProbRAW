"""Independent constraints for the ICC form, with the complete beta comparison."""

from itertools import combinations
from pathlib import Path

from muestras_panel.comparar import read

PREVIOUS = Path(__file__).resolve().parents[1] / "rendimiento/results"
TAB = [
    5,
    26,
    6,
    7,
    8,
    9,
    10,
    11,
    27,
    12,
    28,
    13,
    14,
    15,
    16,
    17,
    18,
    19,
    20,
    -1,
    21,
    22,
    23,
    24,
    25,
]
ACTIONS = [7, 8, 9, 10, 20, 21, 22, 23, 24]


def full_tab(row):
    return sum(
        visible and h == 0 for name in ("tab", "reverse") for _, visible, h in row[name]
    )


def form(folder, run, win):
    data = read(folder / "icc.json")
    old = read(folder / "anterior.json")
    beta = read(folder / "referencia.json")
    previous = read(PREVIOUS / folder.name / "packages.json")
    release = next(iter(previous.values()))["run"]
    assert old["desktop"] == release["desktop"] != run["desktop"] == data["desktop"]
    assert old["cli"] == data["cli"] == run["cli"] == release["cli"]
    assert len({old["probe"], data["probe"], release["desktop"], run["desktop"]}) == 4
    assert beta.keys() == old["screens"].keys() == data["screens"].keys()
    assert len(beta) == 11
    assert len(data["captures"]) == len(old["captures"]) == 66
    for name, ref in beta.items():
        before, now = old["screens"][name], data["screens"][name]
        for state in ("generic", "profile"):
            w, h, side, vp, content, _, horizontal, vertical = now[state]
            assert before[state][:4] == [w, h, side, vp]
            assert ref[state][:4] == [w, max(h, 890 if win else 858), side, vp]
            assert vp == content == side - 14 and horizontal == 0 and vertical > 0
            assert ref[state][4] == before[state][4] == max(vp, 552 if win else 629)
            assert ref[state][6] == before[state][6] == ref[state][4] - vp
        assert now["long"][2:5] == [side, vp, vp] and now["long"][6] == 0
        assert before["long"][6] > 0 and now["names"]
        a, b, c, d = now["longLabels"]
        assert a >= b > 0 and c >= d > 0
        if side == 280:
            assert min(a, c) >= 120
        assert before["pathActions"] == [
            "Abrir carpeta",
            "Abrir carpeta",
            "Guardar archivo",
        ]
        assert now["pathActions"] == [
            "Seleccionar directorio",
            "Seleccionar archivo",
            "Elegir ruta de salida",
        ]
        for stage in (before, now):
            assert stage["clickMode"] and stage["reset"]
            assert stage["recommended"] == [True, "-al", "m", "-u -R"]
            for key, order in (("tab", TAB), ("reverse", TAB[::-1])):
                assert [item[0] for item in stage[key]] == order
                assert [
                    stage["items"][i][0] if i >= 0 else "QToolButton" for i in order
                ] == [t[0] for t in ref[key]]
        assert full_tab(now) == 50
        assert [r[0] for r in now["focus"]] == [0, *range(5, 29)]
        assert all(focused and fits and x == 0 for _, focused, fits, x in now["focus"])
        items = now["items"]
        assert len(items) == 52
        assert {items[i][1] for i in ACTIONS} == set(ref["buttons"]) and len(
            ref["buttons"]
        ) == 9
        for i, (
            kind,
            caption,
            x,
            y,
            width,
            height,
            hint,
            need,
            shown,
            enabled,
        ) in enumerate(items):
            assert (
                shown
                and 0 <= x < x + width <= vp
                and 0 <= y < y + height <= now["profile"][5]
            ), (name, i)
            if i in ACTIONS:
                assert enabled and width >= hint
            if kind == "QLabel":
                assert height >= need
        for a, b in combinations(items, 2):
            x, y, w, h = a[2:6]
            u, v, p, q = b[2:6]
            assert x + w <= u or u + p <= x or y + h <= v or v + q <= y, (name, a, b)
        if side == 820:
            for i in range(5, 29):
                assert items[i][2:6] == before["items"][i][2:6], (
                    name,
                    i,
                    items[i],
                    before["items"][i],
                )
    bad = sum(bool(s["profile"][6]) for s in beta.values())
    assert bad == (9 if win else 10)
    totals = [
        sum(map(full_tab, states.values()))
        for states in (beta, old["screens"], data["screens"])
    ]
    expected = 137 if win else 92
    assert totals == [expected, expected, 550]
    print(
        f"{folder.name} · El panel ICC desborda en {bad}/11 tamaños de la beta y 0/11 de Rust. Pasos visibles sin desplazamiento horizontal de 550 en beta, versión previa y actual {totals}."
    )


def compare_regions(folder):
    data = read(folder / "cambios.json")
    before = read(PREVIOUS / folder.name / "visual.json")
    after = read(folder / "visual.json")
    assert before.keys() == after.keys() == data.keys()
    for size, pages in data.items():
        assert (
            pages.keys()
            == before[size]["windows"].keys()
            == after[size]["windows"].keys()
        )
        for key, info in pages.items():
            a, b = [row[size]["windows"][key] for row in (before, after)]
            assert (info["previous"], info["current"]) == (
                a["rust_sha256"],
                b["rust_sha256"],
            )
            assert info["same_reference"] == (a["python_sha256"] == b["python_sha256"])
            assert 0 <= info["outside_right"] <= info["pixels"]
            assert (info["pixels"] == 0) == (info["previous"] == info["current"])
            old, new = info["beta_previous"], info["beta_current"]
            assert (
                old["total"] == a["different_pixels"]
                and new["total"] == b["different_pixels"]
            )
            assert (
                old["signature"] == new["signature"]
                and old["outside"] == new["outside"]
            )
            if key in ("1", "3", "ab", "empty", "table", "cards"):
                assert old["total"] == old["outside"] < new["total"]
            else:
                assert old == new
    print(
        folder.name,
        "· Se conservan posiciones y valores RGB de las discrepancias fuera del editor derecho en las 48 ventanas.",
    )
