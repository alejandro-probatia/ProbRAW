"""Review rapid clicks against independent image hashes, with no timing tolerance."""

import hashlib
import json
from pathlib import Path

from seleccion.comprobar import check_outputs

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
SOURCE = "6fcf5d4079368f7a2ac1c4c9b7638b524bcfe83c8209a2a91d3afed5d12e8cc7"


def read(path):
    return json.loads(path.read_bytes())


def signals(row):
    return row["image"], row["rgb"], row["srgb"]


def navigation(folder, run):
    path = folder / "tiempos"
    baseline = RUST / "escala/results" / folder.name
    original = next(iter(read(baseline / "packages.json").values()))["run"]
    seen = set()

    def record(tag, side, scenario):
        f = path / tag / f"{side}-{scenario}.json"
        seen.add(f)
        data = read(f)
        assert data["side"] == side
        assert {r["label"] for r in data["plan"]} == data["states"].keys()
        if "A.NEF" in data["originals"]:
            assert data["originals"]["A.NEF"] == SOURCE
        if side == "rust":
            expected = original if tag == "base" else run
            assert (data["desktop"], data["cli"]) == (
                expected["desktop"],
                expected["cli"],
            )
            assert len(data["probe"]) == 64 and data["probe"] != expected["desktop"]
        return data

    cases = (
        "control",
        "otras",
        "antes",
        "durante",
        "tarde",
        "triple",
        "volver",
        "abrir",
    )
    beta = {
        n: record(
            "base" if n in {"control", "antes", "durante", "abrir"} else "ref",
            "python",
            n,
        )
        for n in cases
    }
    current = {n: record("actual", "rust", n) for n in cases}
    older = {
        n: record("base", "rust", n) for n in ("control", "antes", "durante", "abrir")
    }
    repeats = {n: record("repetir", "rust", n) for n in ("durante", "triple", "tarde")}
    assert seen == set(path.rglob("*.json"))
    assert len({d["probe"] for d in (*current.values(), *repeats.values())}) == 1
    assert len({d["probe"] for d in older.values()}) == 1
    assert current["abrir"]["probe"] != older["abrir"]["probe"]
    controls = {
        r["photo"]: signals(r)
        for n in ("control", "otras")
        for r in beta[n]["states"].values()
    }
    assert set(controls) == {"B.tiff", "C.tiff", "E.tiff"}
    assert len({rgb for _, rgb, _ in controls.values()}) == 3
    for records in (current, repeats, older, beta):
        for n, d in records.items():
            assert (
                d["originals"] == beta[n]["originals"] and d["plan"] == beta[n]["plan"]
            )
            for action in d["plan"]:
                label = action["label"]
                row = d["states"][label]
                old_failure = records is older and label == "durante"
                expected = action.get(
                    "last", action.get("next", action.get("photo", "A.NEF"))
                )
                if old_failure:
                    expected = "A.NEF"
                    assert row["disabled"] > 0
                assert row["photo"] == row["strip"] == expected and row["enabled_end"]
                if records is current or records is repeats:
                    assert (
                        row["idle"]
                        and row["marked"] == expected
                        and row["disabled"] == 0
                    )
                    if "next" in action:
                        assert row["first_file"] == expected
                        assert row["guarded"] == row["loading"]
                if expected in controls:
                    assert signals(row) == controls[expected]
                if "next" in action:
                    assert row["attempt"] >= action["delay"]
                    assert row["enabled"] == (not old_failure)
                    assert row["selected"] == (
                        "A.NEF" if old_failure else action["next"]
                    )
                    if "last" in action:
                        assert row["third_enabled"] and row["third"] == action["last"]
                    if records is not beta:
                        assert row["loading"] == (n != "antes")
                assert 0 < row["first"] <= row["ready"] and row["gap"] >= 0
                if n == "abrir":
                    assert (
                        row["samples"] > 0
                        and row["processes"] >= 1
                        and row["rss_peak"] > 0
                    )
    # A reduced preview is a distinct observation even when the underlying
    # full-size photo agrees after the user explicitly requests 1:1.
    b = beta["abrir"]["states"]
    c = current["abrir"]["states"]
    assert b["primera"]["image"] == [1800, 1199] and c["primera"]["image"] == [
        8288,
        5520,
    ]
    assert signals(c["primera"]) == signals(c["real"]) == signals(b["real"])
    assert c["real"]["scale"] == b["real"]["scale"] == 1
    assert all(
        signals(v) == signals(c["real"]) for v in older["abrir"]["states"].values()
    )
    assert signals(older["durante"]["states"]["durante"]) == signals(c["real"])
    print(
        folder.name,
        "· Última selección correcta en los cinco cambios y las tres repeticiones. Primera vista RAW aún distinta.",
    )


def exports(folder, run):
    total = reports = events = steps = 0
    changed = []
    probes = set()
    for i in range(8):
        data = read(folder / f"serie{i}.json")
        assert data["cli"] == run["cli"] and data["desktop"] == run["desktop"]
        probes.add(data["probe"])
        for key, part in (("controller", "dialog.inc"), ("reference", "referencia.py")):
            assert (
                data[key]
                == hashlib.sha256((RUST / "seleccion" / part).read_bytes()).hexdigest()
            )
        assert (
            data["steps"]
            == read(RUST / "seleccion/results" / folder.name / f"serie{i}.json")[
                "steps"
            ]
        )
        total += check_outputs(data, False)
        p, r, control = [data[s] for s in ("python", "rust", "control")]
        assert p["source"] == r["source"] == control["source"]
        for label, actions, _ in data["steps"]:
            a, b = p["states"][label], r["states"][label]
            reports += int("report" in a)
            events += len(actions)
            steps += 1
            assert len(a["events"]) == len(b["events"]) == len(actions)
            for key in ("size", "frame", "current", "selected", "values", "count"):
                assert a[key] == b[key], (folder.name, i, label, key)
            panel = data["panels"][label]
            assert panel["dimensions"] == (
                [[356, 154], [356, 114]]
                if folder.name == "windows"
                else [[356, 174], [356, 94]]
            )
            assert panel["unmatched"] == 356 * (40 if folder.name == "windows" else 80)
            assert panel["pixels"] == panel["overlap_different"] + panel["unmatched"]
            if data["photos"][label]["pixels"]:
                changed.append((i, label))
                assert a["size"] == [138, 102] and a["zoom"] == b["zoom"] == "100%"
            assert data["screens"][label]["pixels"] and data["aligned"][label]["pixels"]
    assert len(probes) == 1 and probes.isdisjoint({run["desktop"]})
    assert changed == [(1, "cambiar")]
    assert (total, reports, events, steps) == (26, 22, 117, 60)
    print(
        folder.name,
        "· Coinciden 26 TIFF, 22 informes, 60 imágenes internas y 59 vistas. Se conservan las diferencias de paneles.",
    )
