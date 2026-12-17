"""Measure the displayed image independently of the label, including both A/B panes."""

import json
import sys
from math import isclose
from pathlib import Path

RUST = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RUST))
from barra.revision import check_actions, check_sizes

DIMENSIONS = {
    "Patrón.tiff": [1440, 960],
    "Mini.tiff": [16, 12],
    "Carta.dng": [720, 480],
}
REDUCED = {"comparar_real", "comparar_ancha", "comparar_baja"}


def read(path):
    return json.loads(path.read_bytes())


def locked(record):
    actual = False
    for step in record["plan"]:
        button = step.get("button")
        if button in (2, 3, 4, 5):
            actual = button == 4
        if actual:
            yield step["label"]


def panels(state):
    assert state["dual"] == ("original" in state)
    yield state["result"]
    if state["dual"]:
        yield state["original"]


def exact_count(record, side):
    count = 0
    for label in locked(record):
        state = record[side][label]
        for image in panels(state):
            if image["image"] == DIMENSIONS[state["photo"]] and isclose(
                image["scale"], 1.0
            ):
                count += 1
    return count


def check_pixels(row, dual, turn):
    assert row["scale"] == 1.0
    w, h = row["image"]
    if turn:
        w, h = h, w
    assert row["draw"] == [w, h]
    # The screen sample excludes the decorative single-view outline only.
    border = 0 if dual else 1
    x, y = row["origin"]
    pw, ph = row["panel"]
    visible_width = min(pw - border, x + w) - max(border, x)
    visible_height = min(ph - border, y + h) - max(border, y)
    assert min(visible_width, visible_height) > 0
    assert row["different"] == 0
    assert row["pixels"] == visible_width * visible_height
    assert row["pixels"] == min(w, pw - 2 * border) * min(h, ph - 2 * border)
    return row["pixels"]


def check_steps(record):
    a, b = record["python"], record["rust"]
    plan = record["plan"]
    assert len(plan) == len(a) == len(b) == 40
    assert set(record["originals"]) == {"01_ORG/" + name for name in DIMENSIONS}
    assert {i["label"] for i in plan} == a.keys() == b.keys()
    assert exact_count(record, "python") == 8
    assert exact_count(record, "rust") == 33
    actual = set(locked(record))
    pixels = matched = 0
    photo = None
    dual = focus = turn = False
    for step in plan:
        label = step["label"]
        old, new = a[label], b[label]
        photo = step.get("photo", photo)
        if step.get("button") == 0:
            dual = not dual
        if step.get("button") == 1:
            focus = not focus
        if step.get("button") in (6, 7):
            turn = not turn
        assert old["photo"] == new["photo"] == photo
        assert old["window"] == new["window"]
        assert new["dual"] == old["dual"] == dual
        assert new["sides"] == old["sides"] == (not focus)
        if "width" in step:
            assert new["width"] == old["width"] == step["width"]
        if "size" in step:
            assert new["window"] == step["size"]
        image = new["result"]
        assert new["zoom"] == f"{round(100 * image['scale'])}%"
        for row in panels(new):
            assert row["image"] == DIMENSIONS[photo]
            if label in actual:
                pixels += check_pixels(row, dual, turn)
            else:
                assert not dual
                pw, ph = row["panel"]
                w, h = row["image"]
                fit = min(pw / w, ph / h)
                # Fit, manual zoom relative to the previous viewport, and
                # manual steps immediately following native size are distinct.
                if label == "ampliar":
                    expected = 1.25
                elif label == "manual":
                    prior = b["ampliar"]["result"]["panel"]
                    expected = fit * 1.25 / min(prior[0] / w, prior[1] / h)
                elif label == "mini_reducir":
                    expected = 0.8
                elif label == "mini_ampliar":
                    expected = 1.0
                else:
                    expected = fit
                assert isclose(row["scale"], expected, abs_tol=1e-10), (
                    label,
                    row["scale"],
                    expected,
                )
        if label in REDUCED:
            assert old["result"]["image"] == [560, 373]
            assert old["original"]["image"] == [1440, 960]
            assert old["result"]["rgb"] != image["rgb"] and old["srgb"] != new["srgb"]
        else:
            assert old["result"]["rgb"] == image["rgb"] and old["srgb"] == new["srgb"]
        matched += old["result"]["display"] == image["display"]
    assert (
        sum(s["zoom"] != f"{round(s['result']['scale'] * 100)}%" for s in a.values())
        == 22
    )
    for key in DIMENSIONS:
        shot = [v for v in b.values() if v["photo"] == key]
        assert (
            len({q["result"]["rgb"] for q in shot})
            == len({q["srgb"] for q in shot})
            == 1
        )
    assert matched == 17
    left, right = b["raw_par_real"]["original"], b["raw_par_real"]["result"]
    assert left["panel"][0] != right["panel"][0]
    assert a["raw_par_real"]["original"]["scale"] != 1
    return pixels


def check_paths(folder, original, current):
    # In the beta, a JPEG preview can look plausible even after RAW decoding
    # failed. Account for this exception before doing any cross-view comparison.
    win = folder.name == "windows"
    probe = read(folder / "rutas.json")
    assert probe["source"] == original["source"] == current["source"]
    assert original["plan"] == current["plan"]
    assert probe["rawpy"] == ("0.10.1" if win else "0.28.0")
    size = [8288, 5520]
    assert probe["folders"] == {
        "Sesion": {"path": size, "buffer": size},
        "Sesión": {
            "path": "LibRawFatalError: Input/output error" if win else size,
            "buffer": size,
        },
    }
    if not win:
        return original
    beta = read(folder / "camara-python-ascii.json")
    other = read(folder / "camara-rust-ascii.json")
    assert beta["control"] == other.pop("control") == "Sesion"
    assert current == other
    assert original["states"].keys() == current["states"].keys()
    for label, before in original["states"].items():
        after = current["states"][label]
        for key in ("photo", "window", "dual", "sides"):
            assert before[key] == after[key]
        assert before["result"]["image"] == [1620, 1080]
        assert before["result"]["rgb"] != after["result"]["rgb"]
        assert before["srgb"] != after["srgb"]
        if before["dual"]:
            assert before["original"] == {
                "available": False,
                "wait_seconds": 65,
                "linear": False,
            }
            assert beta["states"][label]["original"]["image"] == size
    print(
        "windows · En la ruta con tilde la beta queda sin original. Rust conserva ambos paneles y los nueve estados del control ASCII."
    )
    return beta


def check_camera(folder, run):
    reference = read(folder / "camara-python.json")
    current = read(folder / "camara-rust.json")
    reference = check_paths(folder, reference, current)
    assert (
        reference["source"]
        == current["source"]
        == "6fcf5d4079368f7a2ac1c4c9b7638b524bcfe83c8209a2a91d3afed5d12e8cc7"
    )
    assert reference["plan"] == current["plan"]
    assert len(reference["plan"]) == 9 and len(current["probe"]) == 64
    assert current["desktop"] == run["desktop"] and current["cli"] == run["cli"]
    a, b = reference["states"], current["states"]
    assert a.keys() == b.keys() == {step["label"] for step in current["plan"]}
    assert a["abrir"]["result"]["image"] == [1800, 1199]
    assert a["abrir"]["result"]["rgb"] != b["abrir"]["result"]["rgb"]
    assert len({p["result"]["rgb"] for p in b.values()}) == 1
    assert len({p["srgb"] for p in b.values()}) == 1
    actual = set(locked(current))
    assert actual == {
        "real",
        "estrecha",
        "amplia",
        "restaurar",
        "doble",
        "doble_real",
        "volver",
    }
    pixels = count = 0
    for label, state in b.items():
        prior = a[label]
        assert state["photo"] == prior["photo"] == "Camara.NEF"
        assert state["window"] == prior["window"] == [1800, 1020]
        assert state["dual"] == prior["dual"] == (label in {"doble", "doble_real"})
        assert state["sides"] == prior["sides"] == (label != "amplia")
        if label != "abrir":
            assert prior["result"]["rgb"] == state["result"]["rgb"]
            assert prior["srgb"] == state["srgb"]
        scaled = state["result"]
        assert state["zoom"] == f"{round(scaled['scale'] * 100)}%"
        for image in panels(state):
            assert image["image"] == [8288, 5520]
            if label in actual:
                count += 1
                pixels += check_pixels(image, state["dual"], False)
            else:
                w, h = image["panel"]
                assert isclose(image["scale"], min(w / 8288, h / 5520))
    assert count == 9 and pixels == (3401482 if folder.name == "windows" else 3451142)
    assert {
        key
        for key, y in a.items()
        if y["result"]["display"] == b[key]["result"]["display"]
    } == {"real", "amplia", "doble_real", "encaje"}
    print(
        f"{folder.name} · NEF de 8288 × 5520. {pixels} píxeles visibles a escala 1:1. Vistas iniciales distintas."
    )


def verify(folder, run):
    check_camera(folder, run)
    old, between, now, bar = [
        read(folder / f"visor-{name}.json")
        for name in ("anterior", "intermedio", "actual", "barra")
    ]
    previous = RUST / "barra/results" / folder.name
    prior = next(iter(read(previous / "packages.json").values()))["run"]
    for field in ("desktop", "cli"):
        assert prior[field] == old[field]
        assert run[field] == now[field] == bar[field]
    for field in ("originals", "plan", "python"):
        assert old[field] == between[field] == now[field]
    assert len({i["probe"] for i in (old, between, now, bar)}) == 4
    assert exact_count(old, "rust") == 8
    assert exact_count(between, "rust") == 33
    assert between["rust"]["mini_real"]["result"]["scale"] == 1.0
    assert between["rust"]["mini_reducir"]["result"]["scale"] > 2.4
    assert all(
        old["rust"][k]["result"]["rgb"] == v["result"]["rgb"]
        and old["rust"][k]["srgb"] == v["srgb"]
        for k, v in now["rust"].items()
    )
    pixels = check_steps(now)
    assert pixels == (8683773 if folder.name == "windows" else 8791073)
    pairs = read(folder / "pares.json")
    for key, record in (
        ("anterior", old),
        ("intermedio", between),
        ("actual", now),
        ("barra", bar),
    ):
        assert len(pairs[key]) == (8 if key == "barra" else 10)
        for label, row in pairs[key].items():
            assert row["sizes"] == [[1800, 1020]] * 2
            for side in ("rust", "python"):
                assert row[side] == record["images"][side + "-" + label + ".png"]
    check_sizes(bar, read(previous / "anterior.json"))
    check_actions(bar, read(previous / "bloqueo.json"))
    print(
        f"{folder.name} · 33/33 mediciones a 1:1. {pixels} píxeles cotejados. La barra supera las 60 pulsaciones."
    )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O")
    print(check_steps(read(Path(sys.argv[1]))), "píxeles verificados en 1:1")
