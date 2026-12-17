"""Expose the pure parts of builder.py, with an injected environment and tool fingerprint."""

import ast
import json
from pathlib import Path
import random

here = Path(__file__).resolve().parent
source = (here.parents[1] / "src/probraw/profile/builder.py").read_text(encoding="utf-8")
nodes = ast.parse(source).body
functions = ["_argyll_profile_model", "_read_env_bool", "_colprof_cache_key"]
bodies = [ast.get_source_segment(source,n) for n in nodes if isinstance(n, ast.FunctionDef) and n.name in functions]
assert len(bodies)==len(functions)
constants=[ast.get_source_segment(source,n) for n in nodes if isinstance(n, ast.Assign)
           and n.targets[0].id in {"_ARGYLL_MODEL_FLAGS","_COLPROF_CACHE_SCHEMA"}]
assert len(constants)==2
prelude = '''"""Generated from probraw.profile.builder by builder_source.py."""
from __future__ import annotations
import hashlib
import inspect
import json
from types import SimpleNamespace
import numpy as np
from probraw.profile import builder

''' + "\n".join(constants) + '''


def profile_model(args: list[str], environment: str) -> list[str]:
    _inputs["ICC_ARGYLL_COLPROF_ARGS"] = environment
    name, flag = _argyll_profile_model(args)
    return [name, flag or ""]


def cache_enabled(value: str) -> bool:
    _inputs["PROBRAW_ARGYLL_COLPROF_CACHE"] = value
    return _read_env_bool("PROBRAW_ARGYLL_COLPROF_CACHE",default=True)


def cache_key(fingerprint: str, args: list[str], measured: list[float],
              lab: list[float], ids: list[str], description: str) -> str:
    return _colprof_cache_key(
        colprof=fingerprint, args=args,
        measured_rgb=np.asarray(measured,dtype=np.float64).reshape(-1,3),
        reference_lab=np.asarray(lab,dtype=np.float64).reshape(-1,3),
        patch_ids=ids, description=description,
    )


# Both external inputs are explicit parameters. Do not change the real process.
_inputs = {}
os = SimpleNamespace(environ=_inputs)
_colprof_binary_fingerprint = lambda fingerprint: fingerprint


'''
check = '''


assert _ARGYLL_MODEL_FLAGS == builder._ARGYLL_MODEL_FLAGS
assert _COLPROF_CACHE_SCHEMA == builder._COLPROF_CACHE_SCHEMA
for _fn in (_argyll_profile_model, _read_env_bool, _colprof_cache_key):
    if inspect.getsource(_fn) != inspect.getsource(getattr(builder,_fn.__name__)):
        raise RuntimeError("Regenerate with builder_source.py")
'''
(here / "builder_reference.py").write_text(prelude + "\n\n\n".join(bodies) + check,
                                          encoding="utf8",newline="\n")
rng=random.Random(20261214)
cases=[]
flags=["-as","-ag","-am","-al","-ax","-qm","-u","-R"]
for flag in flags:
    for env in ("", " -ag ", "-qm\t-ax", " -u ", "\x1c-as\x1f"):
        for args in ([], [flag], ["-v",flag,"-ax"]):
            cases.append(("profile_model",[args,env]))
for val in ("", "0", "off","YeS", "no", "FALSE", "  True ", "1","si","on","  \x1dOFF\x1c",""):
    cases.append(("cache_enabled",[val]))
for n in [0,1,2,3,4,6]*80+[24,64,120]:
    measured = [rng.random() for _ in range(n*3)]
    lab = [rng.uniform(-150,150) for _ in range(n*3)]
    ids = [f"P{i+1:02}" for i in range(n)]
    desc=rng.choice(['ProbRAW 24','Cámara 📷', 'A"B\\C\tD','\x00\x1f\x7f'])
    cases.append(("cache_key",["C:\\tools\\colprof.exe|1133|32",["colprof","-v","-D",desc,rng.choice(flags)], measured,lab,ids,desc]))
(here / "builder_inputs.jsonl").write_text(
    "".join(json.dumps({"fn":fn,"args":args})+"\n" for fn,args in cases),
    encoding="utf8", newline="\n")

