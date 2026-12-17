"""Repetición independiente sin reescribir la comparación inicial de metadatos."""

import hashlib
import json
import os
import shutil
import sys
from pathlib import Path

from diagnostico import fields

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from recorridos.material import autonomous, call, environment


def sha(data):
    return hashlib.sha256(data).hexdigest()


def compare_repeats(out, result):
    # Extra diagnostic only. Keep and verify each original hash.
    for key, rows in result["cases"].items():
        for i, row in enumerate(rows):
            for side in ("python", "rust"):
                raw = (out / f"{key}-{i}-{side}.json").read_bytes()
                assert sha(raw) == row[side]["file"]
                data = json.loads(raw)
                row[side]["values"] = sha(json.dumps(data, sort_keys=True).encode())
                row[side]["in_order"] = sha(json.dumps(data).encode())


def run(cli, source, out):
    out.mkdir(parents=True)
    work = out / "work"
    shutil.copytree(source / "project/data", work / "data")
    shutil.copyfile(work / "data/rampa.tiff", work / "foto.tiff")
    env = environment(out, cli)
    result = {"cli": sha(cli.read_bytes()), "cases": {}}
    for key, args in [
        ("meta-igual", ["foto.tiff", "--no-c2pa", "--out=-reporte.json"]),
        ("meta-espacio", ["foto.tiff", "--no-c2pa", "--out", "- informe ñ.json"]),
        ("ext-meta-signed", ["data/renders/chart.tiff", "--out", "meta.json"]),
    ]:
        original = work / args[0]
        fingerprint = sha(original.read_bytes())
        dest = work / args[-1].split("=", 1)[-1]
        rows = result["cases"][key] = []
        for i in range(4):
            data = {}
            row = {}
            for name in ("python", "rust") if i % 2 == 0 else ("rust", "python"):
                assert not dest.exists()
                # Reuse one inode and set the access time AFTER hashing the inputs.
                # On Unix changing it again would change FileInodeChangeDate.
                if os.name == "nt" or not rows and not data:
                    os.utime(original, (2100000000, 1700000000))
                cmd = [cli] if name == "rust" else [sys.executable, "-m", "probraw"]
                p = call(
                    [*cmd, "metadata", *args],
                    work,
                    autonomous(env) if name == "rust" else env,
                )
                assert p.returncode == 0 and not p.stderr and dest.is_file()
                file = dest.read_bytes()
                data[name] = json.loads(file)
                row[name] = {
                    "stdout": sha(p.stdout),
                    "file": sha(file),
                    "exit": p.returncode,
                    "stderr": sha(p.stderr),
                }
                assert json.loads(p.stdout) == data[name]
                dest.rename(out / f"{key}-{i}-{name}.json")
            row["fields"] = list(fields(data["python"], data["rust"]))
            rows.append(row)
        assert fingerprint == sha(original.read_bytes())
        print(
            key,
            sum(r["python"] == r["rust"] for r in rows),
            [len(r["fields"]) for r in rows],
            flush=True,
        )
    compare_repeats(out, result)
    (out / "repeticion.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf8", newline="\n"
    )


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 4:
        raise SystemExit("CONSOLA MATERIAL SALIDA")
    run(*(Path(x).resolve() for x in sys.argv[1:]))
