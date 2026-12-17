"""Verifica el ciclo de generación de perfiles, comparación, avisos y lectura."""

import hashlib
import json
import tempfile
from pathlib import Path

from informes_qa import corpus

EMPTY = hashlib.sha256(b"").hexdigest()


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def recordings():
    hashes = []
    for system in ("windows", "linux"):
        expected = corpus.manifest(system)
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "tests"
            corpus.unpack(folder, system)
            assert {
                f.relative_to(folder).as_posix(): digest(f)
                for f in folder.rglob("*")
                if f.is_file()
            } == expected
            assert len(list(folder.glob("*.toml"))) == 40
        hashes.append(expected)
    a, b = hashes
    assert a.keys() == b.keys() and sum(a[k] != b[k] for k in a) == 51


def profile_cases(folder, cli):
    auto = read(folder / "perfiles.json")
    assert auto["cli_sha256"] == cli
    inputs = read(folder / "entradas.json")
    assert inputs.keys() == {"A", "B", "C"}
    expected = {
        "held_out": ("A", 0, "validated"),
        "validation_failure": ("B", 2, "rejected"),
        "inconclusive": ("C", 0, "not_validated"),
        "training_rejection": (None, 2, None),
    }
    assert auto["cases"].keys() == expected.keys()
    for name, (letter, exit_code, validation) in expected.items():
        row = auto["cases"][name]
        assert (
            row["originals_unchanged"]
            and row["expected_outcome"]
            and row["delegations"] == 0
        )
        assert row["proof_count"] == int(exit_code == 0)
        assert not row["controlled_differences"]
        assert (
            row["native"]["exit"]
            == row["direct"]["exit"]
            == row["controlled"]["exit"]
            == exit_code
        )
        assert row.get("validation") == validation
        assert set(row["direct_differences"]) <= {
            "camera.profile.json",
            "profile.json",
            "stdout",
            "renders/a.tiff.probraw.proof.json",
            "renders/batch_manifest.json",
        }
        for file in ("camera.icc", "work/qa_session_report.json"):
            native = row["native"]["outputs"].get(file)
            assert (
                native
                == row["direct"]["outputs"].get(file)
                == row["controlled"]["outputs"].get(file)
            )
        if letter is None:
            assert "work/qa_session_report.json" not in row["native"]["outputs"]
            continue
        info = inputs[letter]
        assert info["status"] == validation
        assert info["sha"] == row["native"]["outputs"]["work/qa_session_report.json"]
        assert info["icc"] == row["native"]["outputs"]["camera.icc"]
        assert info["thresholds"] == {
            "mean_delta_e2000_max": 5.0,
            "max_delta_e2000_max": 10.0,
        }
        if letter == "C":
            assert not info["metrics"] and info["failed"] == [
                "validation_samples_available"
            ]
        else:
            assert (info["metrics"]["mean_delta_e2000"] <= 5) == (letter == "A")
            assert (info["metrics"]["max_delta_e2000"] <= 10) == (letter == "A")
    assert len({v["source"] for v in inputs.values()}) == 1
    assert len({v["validation"] for v in inputs.values()}) == 3
    return inputs


ERRORS = {
    "uno": "Se necesitan al menos dos reportes QA para comparar sesiones.",
    "error_json": "Expecting value: line 1 column 9 (char 8)",
    "error_tipo": "'list' object has no attribute 'get'",
    "error_capturas": "object of type 'int' has no len()",
    "vacío": "Expecting value: line 1 column 1 (char 0)",
}

ORDER = {
    "tres": ["A", "B", "C"],
    "inversa": ["B", "A"],
    "sin_media": ["C", "Vacío"],
    "empate": ["Éxito", "Segundo", "Sin serie"],
    "métricas": ["A", "Texto", "C"],
    "repetir": ["A", "B", "C"],
}


def commands(folder, current):
    cli = read(folder / "consola.json")
    assert cli["cli"] == current["cli"]
    cases = cli["cases"]
    assert cases.keys() == ORDER.keys() | ERRORS.keys() | {"ausente", "directorio"}
    for name, record in cases.items():
        result = record["rust"]
        assert result == record["python"]
        if name in ORDER:
            assert result["exit"] == 0 and result["resultado.json"] not in (None, EMPTY)
            assert result["stdout"] != EMPTY and result["stderr"] == EMPTY
        else:
            assert result["exit"] == 2 and result["resultado.json"] is None
            assert result["stdout"] == EMPTY and result["stderr"] != EMPTY
    return cases


def screens(folder, record):
    assert record == {p.name: digest(p) for p in folder.glob("*.png")}


def x11(folder, old, current, inputs, payload):
    q = read(folder / "qa/registros.json")
    assert q["desktop"] == current["desktop"] and q["copies"] == 3 and q["warning"]
    assert q["originals"] == {k + ".json": v["sha"] for k, v in inputs.items()}
    assert q["length"] == 8973 and len(bytes.fromhex(q["clipboard"])) == 32
    assert set(q["screens"]) == {
        k + ".png" for k in ("entradas", "tres", "cancelar", "uno", "conservado")
    }
    screens(folder / "qa", q["screens"])
    for name, file, key in [
        ("teclas", "lista.json", "screens"),
        ("raw", "x11.json", "frames"),
    ]:
        record = read(folder / name / file)
        history = read(old / name / file)
        assert record["desktop"] == current["desktop"]
        assert record["icc"] == payload["tools/argyll/ref/ProPhoto.icm"]
        assert record[key].keys() == history[key].keys()
        assert {**history, "desktop": current["desktop"], key: record[key]} == record
        screens(folder / name, record[key])
    mtf = read(folder / "x11/huella.json")
    trace = read(folder / "x11/x11.json")
    assert mtf["desktop"] == current["desktop"]
    assert mtf["original"] == mtf["recorded"] == trace["original"]
    assert mtf["sidecar"] == trace["sidecar"][-1]


def summary_pixels(folder):
    from PIL import Image, ImageChops

    for key in ("tres", "sin_media", "repetir"):
        name = "resumen-" + key + ".png"
        with (
            Image.open(folder / "beta" / name) as reference,
            Image.open(folder / "actual" / name) as current,
        ):
            a = reference.convert("RGB")
            b = current.convert("RGB")
            assert a.width == (520 if folder.name == "windows" else 597)
            assert b.width == 324 and a.height == b.height
            assert (
                ImageChops.difference(a.crop((0, 0, b.width, b.height)), b).getbbox()
                is None
            )
            assert (
                a.crop((b.width, 0, a.width, a.height)).getextrema() == ((31, 31),) * 3
            )


def verify(folder, old, previous, current, payload):
    summary_pixels(folder)
    inputs = profile_cases(folder, current["cli"])
    cli = commands(folder, current)
    comparisons = read(folder / "comparado.json")
    assert comparisons.keys() == ORDER.keys()
    beta, prior, now = (
        read(folder / (f + ".json")) for f in ("beta", "anterior", "actual")
    )
    assert beta["originals"] == prior["originals"] == now["originals"]
    for name, row in inputs.items():
        assert now["originals"][name + ".json"] == row["sha"]
    for meta, package in ((prior, previous), (now, current)):
        assert meta["desktop"] == package["desktop"] and meta["cli"] == current["cli"]
        assert (
            meta["probe"] != package["desktop"]
            and len(bytes.fromhex(meta["probe"])) == 32
        )
    for sub, meta in [("beta", beta), ("anterior", prior), ("actual", now)]:
        assert meta["cases"].keys() == ERRORS.keys() | ORDER.keys() | {"cancelar"}
        for key in ("tres", "sin_media", "repetir"):
            f = "resumen-" + key + ".png"
            assert digest(folder / sub / f) == meta["images"][f]
    assert prior["probe"] != now["probe"]
    for name, entry in now["cases"].items():
        reference = beta["cases"][name]
        before = prior["cases"][name]
        assert entry["folder"] and entry["current"] and entry["tabs"] == [1, 0]
        assert entry["title"] == "Comparar reportes QA de sesion"
        assert entry["filters"] == ["Reportes JSON (*.json)", "Todos (*)"]
        assert entry["read_only"] and entry["enabled"] and not entry["generate"]
        assert not reference["enabled"] and not before["enabled"]
        assert before["output"] == EMPTY and before["summary"] == "Sin ICC generado"
        assert "modal" not in entry and "detail" not in entry
        improvement = {
            "enabled",
            "reached",
            "selected",
            "focus",
            "selection",
            "generate",
        }
        assert {k: v for k, v in entry.items() if k not in improvement} == {
            k: v for k, v in reference.items() if k not in improvement
        }
        if name in ("tres", "sin_media", "repetir"):
            for k in ("focus", "selected", "selection"):
                assert entry[k] and not reference[k] and not before[k]
            assert entry["reached"]
        if name == "tres":
            assert not reference["reached"]
        if name in ORDER:
            assert entry["status"] == f"Comparados {len(ORDER[name])} reportes QA"
            record = comparisons[name]
            assert record["before"] == before["detail"]
            assert (
                record["current"]
                == entry["output"]
                == record["reference"]
                == reference["output"]
            )
            assert record["order"] == ["Comparación/" + key for key in ORDER[name]]
            assert record["baseline"] == ORDER[name][0] + ".json"
            assert (before["detail"] == entry["output"]) == (folder.name == "linux")
            assert all(
                k.endswith("report_path") or k == "baseline_report"
                for k in record["before_differences"]
            )
            assert {**record["cli"], "exit": 0} == cli[name]["rust"]
            title = "Estados: " + ", ".join(
                f"{k}={n}" for k, n in sorted(record["counts"].items())
            )
            assert entry["summary"].splitlines()[:2] == [
                f"Reportes QA comparados: {len(ORDER[name])}",
                title,
            ]
        else:
            if name == "cancelar":
                assert "warning" not in entry
            else:
                assert entry["warning"] == ["Comparacion QA", ERRORS[name]]
            prior_valid = now["cases"][
                "tres" if name in ("cancelar", "uno") else "empate"
            ]
            for field in ("summary", "output", "status"):
                assert entry[field] == prior_valid[field]
    assert sum(len(v["before_differences"]) for v in comparisons.values()) == (
        42 if folder.name == "windows" else 0
    )
    assert comparisons["tres"] == comparisons["repetir"]
    assert (
        comparisons["tres"]["best"] == "Comparación/A"
        and comparisons["tres"]["worst"] == "Comparación/B"
    )
    diff = (
        inputs["B"]["metrics"]["mean_delta_e2000"]
        - inputs["A"]["metrics"]["mean_delta_e2000"]
    )
    failures = sorted(inputs["B"]["failed"])
    assert comparisons["tres"]["deltas"] == [
        [True, failures, [], diff],
        [True, ["validation_samples_available"], [], None],
    ]
    assert comparisons["inversa"]["deltas"] == [[True, [], failures, -diff]]
    assert (
        comparisons["sin_media"]["best"] is None
        and comparisons["sin_media"]["worst"] is None
    )
    assert len(now["cases"]["sin_media"]["summary"].splitlines()) == 2
    assert now["cases"]["empate"]["summary"].endswith(
        "Mejor validación: Comparación/Éxito media 1.12\nPeor validación: Comparación/Segundo media 1.12"
    )
    large = now["diagnostico"]
    assert large["read_only"] and large["panel"] == large["text"] != EMPTY
    assert large["summary"] == now["cases"]["inversa"]["summary"]
    if folder.name == "linux":
        x11(folder, old, current, inputs, payload)
    print(
        folder.name,
        "· 13 casos de consola, 12 de menú, 3 informes de cartas DNG y una vista ampliada. Se conserva la mejora de acceso al informe.",
    )
    return int(now["cases"]["tres"]["enabled"] != beta["cases"]["tres"]["enabled"])
