"""Get the exact CSV from the original pure formatter without starting Qt."""
import ast
import csv
import io
import json
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ORIGINAL = HERE.parents[1] / "src/probraw/ui/window/mtf.py"


def render():
    tree = ast.parse(ORIGINAL.read_text(encoding="utf-8"))
    fn, = [f for f in ast.walk(tree) if isinstance(f, ast.FunctionDef) and f.name == "_mtf_payload_to_csv"]
    env = {"csv": csv, "io": io, "json": json, "Any": Any}
    exec(compile(ast.Module(body=[fn], type_ignores=[]), str(ORIGINAL), "exec"), env)
    return env[fn.name](None, json.loads((HERE / "mtf.json").read_text(encoding="utf-8")))


if __name__ == "__main__":
    if render() != json.loads((HERE / "mtf.expected.json").read_text(encoding="utf-8")):
        raise SystemExit("El CSV MTF de referencia ha cambiado")
    print("CSV MTF de referencia verificado")
