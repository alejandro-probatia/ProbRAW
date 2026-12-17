"""Cartas DNG, resultados de perfilado y juegos de comparación QA."""

import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
sys.path.insert(0, str(RUST))
from monitor import ejecutar as launch

REAL = {"A": "held_out", "B": "validation_failure", "C": "inconclusive"}
CASES = {
    "tres": ["A", "B", "C"],
    "cancelar": [],
    "uno": ["A"],
    "inversa": ["B", "A"],
    "sin_media": ["C", "Vacío"],
    "empate": ["Éxito", "Segundo", "Sin serie"],
    "error_json": ["A", "Truncado"],
    "error_tipo": ["A", "Lista"],
    "error_capturas": ["B", "Número"],
    "vacío": ["B", "Blanco"],
    "métricas": ["A", "Texto", "C"],
    "repetir": ["A", "B", "C"],
}


def save(path, value):
    with path.open("x", encoding="utf8", newline="\n") as f:
        json.dump(value, f, indent=2, ensure_ascii=False)
        f.write("\n")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def setup(root, profiles):
    out = root / "Comparación"
    out.mkdir(parents=True)
    (root / ".qa-monitor").touch()
    (root / "Originales").mkdir()
    group = {}
    for key, folder in REAL.items():
        base = profiles / folder / "native"
        doc = base / "work/qa_session_report.json"
        copy = out / (key + ".json")
        shutil.copyfile(doc, copy)
        assert launch.sha(doc) == launch.sha(copy)
        data = json.loads(copy.read_bytes())
        group[key] = {
            "sha": launch.sha(doc),
            "icc": launch.sha(base / "camera.icc"),
            "source": launch.sha(base / "charts/chart.dng"),
            "validation": launch.sha(base / "charts/second.dng"),
            "status": data["status"],
            "thresholds": data["thresholds"],
            "metrics": data.get("validation_error_summary"),
            "failed": [c["id"] for c in data.get("checks", []) if c["passed"] is False],
        }
    save(out / "Vacío.json", {})
    save(out / "Lista.json", [])
    save(out / "Número.json", {"training_captures": 2})
    (out / "Truncado.json").write_bytes(b'{"bad": }')
    (out / "Blanco.json").write_bytes(b"")
    for name, kind, value in [
        ("Éxito", "validated", 1.125),
        ("Segundo", "validated", 1.125),
        ("Sin serie", "unknown", None),
        ("Texto", "rejected", "7.125"),
    ]:
        save(
            out / (name + ".json"),
            {"status": kind, "validation_error_summary": {"mean_delta_e2000": value}},
        )
    save(root / "casos.json", {k: [n + ".json" for n in v] for k, v in CASES.items()})
    return group


def command(base, profiles):
    base.mkdir(parents=True)
    root = base / "Ensayo"
    group = setup(root, profiles)
    folder = root / "Comparación"
    result = {"profiles": group, "cli": launch.sha(launch.CLI), "cases": {}}
    for name, keys in CASES.items():
        if not keys:
            continue
        result["cases"][name] = [str(folder / (k + ".json")) for k in keys]
    result["cases"]["ausente"] = [str(folder / "A.json"), str(folder / "Falta.json")]
    result["cases"]["directorio"] = [str(folder / "A.json"), str(folder)]
    save(base / "juegos.json", result)
    return root


def run(base, out):
    out.mkdir(parents=True)
    cases = json.loads((base / "juegos.json").read_bytes())
    program = launch.CLI
    env = dict(
        os.environ,
        PYTHONUTF8="1",
        PYTHONDONTWRITEBYTECODE="1",
        PYTHONPATH=str(RUST.parent / "src"),
    )
    records = {}
    for name, paths in cases["cases"].items():
        dst = out / name
        dst.mkdir()
        args = ["compare-qa-reports", *paths, "--out", "resultado.json"]
        info = {}
        for cmd, side in [
            ([sys.executable, "-m", "probraw"], "python"),
            ([program], "rust"),
        ]:
            state = dst / side
            state.mkdir()
            trace = state / "fallback"
            extra = (
                {}
                if side == "python"
                else {
                    "PROBRAW_NATIVE_ONLY": "1",
                    "RUST_ANYTHING_FALLBACK_LOG": str(trace),
                }
            )
            p = subprocess.run(
                [*cmd, *args],
                cwd=state,
                check=False,
                capture_output=True,
                timeout=60,
                env={**env, **extra},
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            assert not trace.exists() or trace.stat().st_size == 0
            (state / "stdout").write_bytes(p.stdout)
            (state / "stderr").write_bytes(p.stderr)
            info[side] = {
                "exit": p.returncode,
                **{
                    k: launch.sha(state / k) if (state / k).exists() else None
                    for k in ("stdout", "stderr", "resultado.json")
                },
            }
        print(
            name,
            info["python"]["exit"],
            info["rust"]["exit"],
            [k for k in info["rust"] if info["rust"][k] != info["python"][k]],
            flush=True,
        )
        records[name] = info
    save(out / "consola.json", {"cli": launch.sha(program), "cases": records})


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) not in (3, 4):
        raise SystemExit("DATOS SALIDA [PERFILES]")
    root, output = (Path(p).resolve() for p in sys.argv[1:3])
    if len(sys.argv) == 4:
        command(root, Path(sys.argv[3]).resolve())
    run(root, output)
