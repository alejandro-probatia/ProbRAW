"""Independent readings and tests of selection identity across table rebuilds."""

import hashlib
import json
import math


def read(path):
    return json.loads(path.read_bytes())


def during_refresh(folder, current):
    trial = read(folder / "ocupado.json")
    assert trial["side"] == "rust" and trial["probe"] != current["probe"]
    for k in ("desktop", "cli", "originals"):
        assert trial[k] == current[k]
    checks = trial["states"]
    steps = ("clearBusy", "groupBusy", "renameBusy", "deleteBusy")
    assert set(checks) == {
        "selection",
        *steps,
        "updated",
        "deleted",
        "repeated",
        "cleared",
        "saved",
    }
    starting = checks["selection"]
    assert starting["selected"] == [1, 3] and len(starting["labs"]) == 5
    for field in ("labs", "table", "summary", "cards", "reference"):
        assert starting[field] == current["states"]["initial"][field]
    for step in steps:
        screen = checks[step]
        assert screen["running"] and screen["notice"] == "Color Lab: calculando..."
        for field in (
            "labs",
            "table",
            "summary",
            "cards",
            "reference",
            "marker",
            "selected",
        ):
            assert screen[field] == starting[field]
    result = checks["updated"]
    assert result["table"][2][2] == "Renombrada"
    assert result["reference"] == "Grises y color" and result["selected"] == [1, 3]
    assert result["summary"] == current["states"]["reference"]["summary"]
    assert result["labs"] == starting["labs"]
    kept = [result["labs"][i] for i in (0, 2, 4)]
    for phase in ("deleted", "repeated"):
        assert checks[phase]["labs"] == kept and not checks[phase]["selected"]
        assert checks[phase]["table"][1][2] == "Renombrada"
    for phase in ("cleared", "saved"):
        assert (
            checks[phase]["labs"] == checks[phase]["table"] == []
            and not checks[phase]["overlay"]
        )


def readings(folder, proof):
    oracle = read(folder / "calculo.json")
    assert oracle["version"] == 2120 and oracle["library"] == "liblcms2.so.2"
    assert set(oracle["runs"]) == {"beta", "antes", "lecturas"}
    runs = {}
    for name, entry in oracle["runs"].items():
        path = folder / (name + ".json")
        assert hashlib.sha256(path.read_bytes()).hexdigest() == entry["sha256"]
        report = read(path)
        assert report["side"] == ("python" if name == "beta" else "rust")
        states = report["states"]
        runs[name] = report
        assert len(states) == 22 and states.keys() == entry["states"].keys()
        n = cells = cards = groups = 0
        different = []
        for event, screen in states.items():
            rows = screen["table"]
            assert (
                screen["overlay"]
                == len(screen["labs"])
                == len(rows)
                == len(screen["cards"])
            )
            target = entry["states"][event]
            for actual, expected in zip(
                screen["summary"], target["groups"], strict=True
            ):
                groups += 1
                assert len(actual) == len(expected) == 15
                for j, (left, right) in enumerate(zip(actual, expected, strict=True)):
                    if left != right:
                        different.append((event, j, left, right))
            group = [
                p
                for r, p in zip(rows, screen["labs"], strict=True)
                if r[1] == screen["reference"]
            ]
            mean = (
                [math.fsum(channel) / len(group) for channel in zip(*group)]
                if group
                else None
            )
            assert mean == target["target"]
            for i, (line, lab, expected) in enumerate(
                zip(rows, screen["labs"], target["expected"], strict=True)
            ):
                assert len(line) == 15 and int(line[0]) == i + 1
                if mean is None:
                    assert expected == ["--"] * 3
                else:
                    assert expected[0] == f"{math.dist(lab, mean):.2f}"
                    assert (
                        expected[2]
                        == f"{math.hypot(*lab[1:]) - math.hypot(*mean[1:]):+.2f}"
                    )
                wanted = f"DE76 ref {expected[0]} | DE00 ref {expected[1]} | DC* ref {expected[2]}"
                n += 1
                cells += sum(a != b for a, b in zip(expected, line[12:], strict=True))
                cards += wanted != screen["cards"][i]
                if (
                    name == "lecturas"
                    and i == len(rows) - 1
                    and screen["caption"].startswith("Muestra ")
                ):
                    assert screen["caption"].startswith(f"Muestra {i + 1}: ")
                    if mean is None:
                        assert "DE76 ref" not in screen["caption"]
                    else:
                        assert wanted.replace(" | ", "; ") in screen["caption"]
            if name == "lecturas":
                if rows:
                    assert screen["reference"] in screen["description"]
                    assert screen["description"] in screen["header"]
                else:
                    assert (
                        screen["caption"] == "Color Lab: sin muestra"
                        and not screen["description"]
                    )
                assert screen["marker"] == (
                    screen["cursor"] if screen["selected"] else -1
                )
                if screen["selected"]:
                    assert screen["marker"] in screen["selected"]
        assert groups == 49
        assert different == (
            [("empty", 14, "+74.50", "--"), ("empty", 14, "+71.31", "--")]
            if name == "beta"
            else []
        )
        assert (n, cells, cards) == (
            (86, 0, 0) if name == "lecturas" else (81, 75, 10)
        ), (name, n, cells, cards)
    during_refresh(folder, runs["lecturas"])
    previous = next(
        iter(
            read(
                folder.parents[3]
                / "motor_raw/results"
                / folder.parent.name
                / "packages.json"
            ).values()
        )
    )["run"]
    for key in ("desktop", "cli"):
        assert runs["antes"][key] == previous[key]
        assert runs["lecturas"][key] == proof[key]
    assert runs["antes"]["probe"] != runs["lecturas"]["probe"]
    assert (
        runs["antes"]["originals"]
        == runs["lecturas"]["originals"]
        == runs["beta"]["originals"]
    )
    beta, old, current = (runs[k]["states"] for k in ("beta", "antes", "lecturas"))
    for name, rows in beta.items():
        assert rows["labs"] == old[name]["labs"]
        for key in ("table", "cards", "caption", "selected", "marker", "reference"):
            assert rows[key] == old[name][key], (name, key)
    common = {
        "initial",
        "reference",
        "regroup",
        "empty",
        "return",
        "keyboard",
        "append",
        "delete",
        "removeRange",
        "only",
        "other",
        "clear",
        "last",
        "apart",
        "restoreApart",
    }
    assert common == {k for k in beta if beta[k]["labs"] == current[k]["labs"]}
    assert (
        beta["empty"]["summary"][0][14] == "+74.50"
        and current["empty"]["summary"][0][14] == "--"
    )
    assert (
        beta["empty"]["summary"][1][14] == "+71.31"
        and current["empty"]["summary"][1][14] == "--"
    )
    for side in (old, beta):
        assert side["reference"]["table"][0][12:] == side["initial"]["table"][0][12:]
        assert side["empty"]["table"][0][12] == "47.29"
        assert side["last"]["caption"].startswith("Muestra 1:")
        assert side["delete"]["selected"] == [1] and len(side["repeat"]["table"]) == 4
        assert len(side["removeApart"]["table"]) == 3
    assert current["initial"]["table"][0][12:] == ["47.29", "25.14", "+0.51"]
    assert current["reference"]["table"][0][12:] == ["88.79", "58.62", "+28.22"]
    assert current["regroup"]["table"][0][12:] == ["138.53", "69.84", "-1.61"]
    assert current["keyboard"]["selected"] == current["append"]["selected"] == [1]
    assert current["keyboard"]["focus"] and current["append"]["focus"]
    assert current["range"]["selected"] == [0, 1] and current["apart"]["selected"] == [
        0,
        2,
    ]
    for start, after, restored in (
        ("append", "delete", "undo"),
        ("range", "removeRange", "restoreRange"),
        ("apart", "removeApart", "restoreApart"),
    ):
        before = current[start]
        indices = before["selected"]
        assert not current[after]["selected"]
        expected = [row for i, row in enumerate(before["labs"]) if i not in indices]
        assert current[after]["labs"] == expected
        for key in ("table", "summary", "labs", "cards", "reference"):
            assert current[restored][key] == before[key], (start, key)
    for key in ("table", "summary", "labs", "cards", "reference"):
        for step in ("repeat", "redo", "reopen"):
            assert current["delete"][key] == current[step][key], (step, key)
    for step in ("last", "clear", "other"):
        assert current[step]["table"] == []
    print(
        folder.parent.name,
        "· 22 estados de Muestras con 258 celdas, 86 fichas y 49 resúmenes comprobados. Cuatro acciones bloqueadas durante el recálculo y realizadas después. Tres eliminaciones deshechas y una repetición sin pérdida.",
    )
