"""Comprobar el alcance de las pruebas de verificación de Proof en Windows."""

from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = HERE.parent / "cache_visible/results/windows"
EMPTY = sha256(b"").hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def check():
    from actualizar_panel import render

    assert render() == (HERE / "analisis.html").read_text("utf8")
    assert read(HERE / "panel.json") == [
        {"width": w, "groups": 34, "images": 6, "overflow": 0, "actual": 8}
        for w in (1440, 390)
    ]
    clean = read(HERE / "reconstruccion.json")
    assert clean["platform"] == "windows" and clean["cases"] == 40
    assert clean["figures"] == 8 and clean["sessions"] == 6 and clean["nef_missing"] == 2
    assert clean["zip"] == "ee2dd0512880d5ceedead01a1398b61ccb0524b0aa21f2ecce162bd749a5e49e"
    assert "DNG reference TIFF matched: " + clean["tiff"] in read(BASE / "autonomia.json")
    for line in (HERE / "SHA256SUMS").read_text("utf8").splitlines():
        digest, name = line.split("  ", 1)
        assert Path(name).name == name and sha256((HERE / name).read_bytes()).hexdigest() == digest
    data = read(HERE / "firmas200.json")
    assert data["cli"] == read(BASE / "packages.json")["zip"]["run"]["cli"]
    assert data["script"] == sha256((HERE / "verificar_firmas.py").read_bytes()).hexdigest()
    reference = {}
    for case in (BASE / "casos").iterdir():
        records = read(case / "resultado.json")
        raw = records["originals"]["01_ORG/01_Muestra.dng"]
        for key, desc in records["outputs"].items():
            reference[case.name, key] = [desc["proof"], desc["tiff"], raw]
    assert len(reference) == 50
    seen = defaultdict(set)
    totals = Counter()
    for row in data["runs"]:
        tag = row["case"], row["image"]
        kind = row["check"]
        assert kind not in seen[tag] and kind in ("valida", "tiff", "raw", "firma")
        seen[tag].add(kind)
        inputs = row["inputs"]
        assert len(inputs) == 3 and all(len(bytes.fromhex(h)) == 32 for h in inputs)
        assert [x != y for x, y in zip(inputs, reference[tag], strict=True)] == [
            kind == "firma", kind == "tiff", kind == "raw"
        ]
        assert (row["signature"], row["tiff"], row["raw"]) == (
            kind != "firma", kind != "tiff", kind != "raw"
        )
        rust, beta = row["rust"], row["beta"]
        assert row["same"] is True and rust == beta
        assert rust["exit"] == (0 if kind == "valida" else 2)
        assert len(bytes.fromhex(rust["stdout"])) == 32
        assert rust["stdout"] != EMPTY and rust["stderr"] == EMPTY
        totals[kind] += 1
    assert len(seen) == 50 and all(len(v) == 4 for v in seen.values())
    assert len(data["runs"]) == 200 and set(totals.values()) == {50}
    print("Windows · 50 válidos y 150 rechazos. Coinciden los 200 códigos y ambas salidas.")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O.")
    check()
