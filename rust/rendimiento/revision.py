"""Recheck the saved comparisons without executing Python or native image pipelines."""

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def read(path):
    return json.loads(path.read_bytes())


def profiles(folder, run):
    report = read(folder / "ensayo.json")
    previous = read(
        HERE.parent / "muestras_panel/results" / folder.name / "diferencias.json"
    )
    assert report["cli"] == run["cli"] and report["previous"] == previous["cli"]
    assert report["cpus"] == 32
    cases = report["cases"]
    assert len(cases) == 39
    assert {n for n, v in cases.items() if v["previous"]["status"] == 125} == {
        "unicode",
        "bad-version",
        "bad-structure",
        "bad-field",
        "independent-python",
    }
    assert {n for n, v in cases.items() if v["python"]["status"] == 1} == {
        "bad-version",
        "bad-structure",
    }
    for name, pair in cases.items():
        assert pair["rust"]["status"] == (
            2 if name in ("bad-path", "bad-report", "write-before-error") else 0
        )
        assert pair["changes"] == [
            k for k, v in pair["checked"].items() if pair["beta_policy"].get(k) != v
        ]
        if pair["changes"]:
            assert pair["rust"] != pair["python"]
        for k in ("policy", "active_policy", "recommended_policy"):
            actual = pair["checked"].get(k)
            if actual:
                assert actual["hardware_signature"] == report["signature"]
                assert actual["usable_cpus"] == 32
                assert (
                    1
                    <= actual["batch_worker_cap"]
                    <= max(1, 32 // actual["batch_native_threads"])
                )
    default = 12 if folder.name == "windows" else 8
    for mode in ("conservative", "balanced", "aggressive"):
        expected = 6 if mode == "conservative" else default
        policy = cases[mode]["checked"]
        assert (
            policy["active_policy"]["mode"] == "balanced"
            and policy["active_policy"]["native_threads"] == default
        )
        assert policy["recommended_policy"]["native_threads"] == expected
        for suffix, initial in (("", default), ("-installed", 6)):
            saved = cases["save-" + mode + suffix]
            assert saved["previous_policy"] == saved["beta_policy"]
            assert saved["beta_policy"]["policy"]["native_threads"] == initial
            assert saved["checked"]["policy"] == policy["recommended_policy"]
            assert saved["checked"]["environment"]["OMP_NUM_THREADS"] == str(expected)
    assert cases["disabled-installed"]["checked"]["configured_policy_loaded"] is False
    assert cases["preview-installed"]["checked"]["active_policy"]["native_threads"] == 6
    assert cases["manual-0"]["checked"]["active_policy"]["batch_worker_cap"] == 2
    assert cases["manual-1"]["checked"]["active_policy"]["batch_worker_cap"] == 5
    assert sum(bool(pair["changes"]) for pair in cases.values()) == 17
    lines = read(folder / "checks.json")["comparador23"]
    assert lines[-1] == "23 cases, 11 output files, 7 differences"
    assert {line.split()[0] for line in lines if "unequal fields" in line} == {
        "aggressive",
        "conservative",
        "disabled",
        "installed",
        "forced",
        "alternate-system",
        "disabled-installed",
    }
    equal = sum(v["python"] == v["rust"] for v in cases.values())
    print(
        folder.name,
        f"· {equal}/39 comparaciones directas de rendimiento. 39 controles de política verificados.",
    )


def limits(folder, run):
    metrics = read(folder / "medidas.json")
    assert metrics["cli"] == run["cli"] != metrics["probe"]
    trials = metrics["measurements"]
    assert len(trials) == 10
    default = 12 if folder.name == "windows" else 8
    for name, op, blas, cv in [
        ("default", default, 4, default),
        ("chart", 5, 2, 2),
        ("batch", 3, 2, None),
        ("queue", 3, 2, None),
        ("raw", 5, 2, None),
        ("override", 4, 3, 2),
        ("forced", 6, 4, 6),
        ("saved", 6, 4, 6),
        ("automatic", 16, 4, None),
        ("disabled", 2, 3, None),
    ]:
        tr = trials[name]
        a = tr["active"]
        v = tr["observed"]
        assert v["scheduler"] == [a["usable_cpus"], a["batch_worker_cap"]]
        assert v["variables"][:2] == [str(op), str(blas)]
        assert v["openmp"] == op and v["blas"] == blas
        if cv is not None:
            assert v["opencv"] == cv
        assert tr["loaded"] == (name in {"saved", "override", "automatic", "forced"})
    assert trials["disabled"]["observed"]["variables"][2:] == [None, None]
    assert trials["queue"]["observed"] == trials["batch"]["observed"]
    assert trials["automatic"]["observed"]["scheduler"] == [32, 2]


def reloads(folder, run):
    trial = read(folder / "lote.json")
    assert trial["cli"] == run["cli"]
    cases = trial["cases"]
    automatic = 2 if folder.name == "windows" else 4
    rows = []
    for name, cap in {
        "conservative": 5,
        "override": 2,
        "forced": 5,
        "disabled": automatic,
        "balanced": automatic,
        "restore": 5,
    }.items():
        case = cases[name]
        assert case["loaded"] == (name != "disabled")
        if name in ("override", "forced", "disabled"):
            assert case["saved"] == cases["conservative"]["saved"]
        assert case["active"]["batch_worker_cap"] == cap and len(case["images"]) == 6
        for f in case["images"]:
            assert f["verified"] and f["threads"] == 32 // cap
            rows.append(f)
    assert len(cases) == 6 and len({f["signed"] for f in rows}) == 36
    assert len({(f["image"], f["linear"]) for f in rows}) == 1


def signed(folder, run):
    suite = read(folder / "lotes.json")
    assert suite["cli"] == run["cli"]
    rows = suite["cases"]
    assert len(rows) == 24
    direct = verified = images = 0
    for name, row in rows.items():
        rust, python = row["rust"], row["python"]
        assert row["control"] == rust
        assert rust["exit"] == python["exit"] == (2 if name.startswith("broken") else 0)
        assert rust["stderr"] == python["stderr"]
        assert rust["files"].keys() == python["files"].keys()
        assert (
            rust["tiff_workers"] == python["tiff_workers"]
            and list(rust["tiff_workers"]) == row["verified"]
        )
        verified += len(row["verified"])
        direct += int(rust == python)
        for file, digest in rust["files"].items():
            if file.endswith(".tiff"):
                assert python["files"][file] == digest
                images += 1
    assert (verified, images) == (64, 128)
    print(
        folder.name,
        f"· {direct}/24 lotes idénticos con relojes independientes. 24/24 al controlar las fechas. Coinciden los 128 TIFF.",
    )


def queue(folder, run):
    data = read(folder / "cola.json")
    assert (data["desktop"], data["cli"]) == (run["desktop"], run["cli"])
    assert data["probe"] != run["desktop"] and data["measured_cli"] != run["cli"]
    assert not data["original"]["reports"]
    report = data["probe_run"]["reports"]
    assert sum(item["queued"] for item in report) == 8
    assert all(item["openmp"] == (3 if item["queued"] else 5) for item in report)
    for n in range(8):
        base, checked = (data[k]["files"][str(n)] for k in ("original", "probe_run"))
        assert base["verified"] and checked["verified"]
        for key in ("samples", "icc", "tiff"):
            assert base[key] == checked[key]


def checks(folder, run):
    profiles(folder, run)
    limits(folder, run)
    reloads(folder, run)
    signed(folder, run)
    queue(folder, run)
    print(
        folder.name,
        "· Verificados los límites de las bibliotecas, 36 exportaciones firmadas y 8 filas de cola.",
    )
