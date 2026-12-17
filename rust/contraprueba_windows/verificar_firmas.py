"""Cotejar verify-proof en Python y en el ZIP de Windows sobre copias de control."""

import hashlib
import json
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path.cwd().resolve()
sys.path.insert(0, str(ROOT / "rust"))
sys.path.insert(0, str(ROOT / "src"))
from aplicar.acciones import make_dng


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(file):
    return json.loads(file.read_bytes())


def execute(command, home, args):
    env = {
        **os.environ,
        "PYTHONPATH": str(ROOT / "src"),
        "PROBRAW_HOME": str(home / "probraw"),
        "PROBRAW_SETTINGS_DIR": str(home / "settings"),
        "QT_QPA_PLATFORM": "offscreen",
        "PYTHONUTF8": "1",
        "PYTHONDONTWRITEBYTECODE": "1",
    }
    if len(command) == 1:
        env["PROBRAW_NATIVE_ONLY"] = "1"
    else:
        for k in ("PROBRAW_NATIVE_ONLY", "PROBRAW_NATIVE_CLI", "PROBRAW_NATIVE_GUI"):
            env.pop(k, None)
    return subprocess.run(
        [*command, "verify-proof", *args], env=env, cwd=home, capture_output=True,
        creationflags=subprocess.CREATE_NO_WINDOW, timeout=60,
    )


def compare(work):
    case, key, actual, desc, exe, target, original = work
    document = actual.with_name(actual.name + ".probraw.proof.json")
    assert sha(actual) == desc["tiff"] and sha(document) == desc["proof"]
    records = []
    with tempfile.TemporaryDirectory(prefix="validación-ñ-", dir=target.parent) as tmp:
        base = Path(tmp).resolve()
        raw = base / "01_Muestra.dng"
        raw.write_bytes(original[0])
        other = base / "Otra foto.dng"
        other.write_bytes(original[1])
        tiff = base / actual.name
        tiff.write_bytes(actual.read_bytes())
        proof = base / document.name
        proof.write_bytes(document.read_bytes())
        tampered = base / "copia alterada.tiff"
        body = bytearray(tiff.read_bytes())
        body[-1] ^= 1
        tampered.write_bytes(body)
        doc = read(proof)
        changed = base / "firma alterada.json"
        sig = doc["signature"]["value"]
        doc["signature"]["value"] = ("A" if sig[0] != "A" else "B") + sig[1:]
        changed.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf8")
        assert read(changed)["signature"]["value"] != sig
        checks = {
            "valida": (proof, tiff, raw),
            "tiff": (proof, tampered, raw),
            "raw": (proof, tiff, other),
            "firma": (changed, tiff, raw),
        }
        for kind, (docu, img, source) in checks.items():
            args = [docu, "--tiff", img, "--raw", source]
            inputs = [sha(p) for p in (docu, img, source)]
            native = execute([exe], base, args)
            assert inputs == [sha(p) for p in (docu, img, source)]
            beta = execute([sys.executable, "-m", "probraw"], base, args)
            assert inputs == [sha(p) for p in (docu, img, source)]
            state = json.loads(native.stdout)
            assert native.returncode == (0 if kind == "valida" else 2)
            assert state["status"] == ("ok" if kind == "valida" else "failed")
            assert state["signature_valid"] == (kind != "firma")
            assert state["signature_error"] == ("invalid_signature" if kind == "firma" else None)
            assert state["source_raw"]["checked"] and state["output_tiff"]["checked"]
            assert state["source_raw"]["ok"] == (kind != "raw")
            assert state["output_tiff"]["ok"] == (kind != "tiff")

            def stamp(p):
                return {
                    "exit": p.returncode,
                    "stdout": hashlib.sha256(p.stdout).hexdigest(),
                    "stderr": hashlib.sha256(p.stderr).hexdigest(),
                }

            records.append({
                "case": case, "image": key, "check": kind, "inputs": inputs,
                "same": (native.returncode, native.stdout, native.stderr)
                        == (beta.returncode, beta.stdout, beta.stderr),
                "signature": state["signature_valid"], "raw": state["source_raw"]["ok"],
                "tiff": state["output_tiff"]["ok"], "rust": stamp(native), "beta": stamp(beta),
            })
        assert sha(actual) == desc["tiff"] and sha(document) == desc["proof"]
    return records


def check(src, exe, target):
    cases = ROOT / "rust/cache_visible/results/windows/casos"
    assert sha(exe) == read(cases.parent / "cache.json")["cli"]
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        raw = Path(tmp) / "01_Muestra.dng"
        other = Path(tmp) / "Otra foto.dng"
        make_dng(raw)
        make_dng(other, clipped=True)
        digest = sha(raw)
        original = (raw.read_bytes(), other.read_bytes())
        assert sha(other) != digest
    jobs = []
    for case in sorted(cases.iterdir()):
        rec = read(case / "resultado.json")
        assert rec["originals"]["01_ORG/01_Muestra.dng"] == digest
        for key, desc in rec["outputs"].items():
            actual = src / case.name / desc["file"]
            live = dict(desc, proof=sha(actual.with_name(actual.name + ".probraw.proof.json")))
            jobs.append((case.name, key, actual, live, exe, target, original))
    assert len(jobs) == 50 and not target.exists()
    runs = []
    with ThreadPoolExecutor(max_workers=4) as pool:
        for batch in pool.map(compare, jobs):
            runs.extend(batch)
            if len(runs) % 20 == 0:
                print(len(runs), sum(r["same"] for r in runs), flush=True)
    data = {"cli": sha(exe), "script": sha(Path(__file__)), "runs": runs}
    target.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf8", newline="\n")
    assert len(runs) == 200 and all(r["same"] for r in runs)


if __name__ == "__main__":
    if not __debug__ or sys.platform != "win32" or len(sys.argv) != 4:
        raise SystemExit("Uso en Windows sin -O. Indicar carpeta de ensayos, probraw.exe y JSON de salida.")
    check(*(Path(arg).resolve() for arg in sys.argv[1:]))
