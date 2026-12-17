"""Build the same profiles in both cache directions, comparing every output byte."""

from contextlib import chdir, redirect_stderr, redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"src"))
from probraw.cli import main
from probraw.core.external import external_tool_path
from probraw.profile import builder

CLI = Path(os.getenv("PROBRAW_NATIVE_CLI", ROOT / "rust/app/target/debug" /
                     ("probraw-local.exe" if os.name=="nt" else "probraw-local"))).resolve()
FILES = ["camera.icc","camera.profile.json","report.json"]
ARGS = ["build-profile","samples.json","--recipe","r.json","--out",FILES[0],
        "--report",FILES[2],"--camera","Cámara de prueba","--lens=50 mm f/2.8"]


def samples(count=24):
    path=ROOT / "testdata/references/colorchecker24_colorchecker2005_d50.json"
    chart=json.loads(path.read_text(encoding="utf8"))
    rows=[]
    for i,p in enumerate(chart["patches"][:count]):
        lab=p["reference_lab"]
        xyz=builder.colour.Lab_to_XYZ(np.array(lab),illuminant=builder.D50_XY)
        rgb=builder.colour.XYZ_to_sRGB(xyz, illuminant=builder.D50_XY,apply_cctf_encoding=False)
        rows.append(dict(patch_id=p["patch_id"],reference_lab=lab,reference_rgb=None,
                         measured_rgb=np.clip(rgb,0.,1.).tolist(),
                         excluded_pixel_ratio=0.,saturated_pixel_ratio=0.))
    return dict(chart_name=chart["chart_name"],chart_version=chart["chart_version"],
                illuminant="D50",samples=rows)


def call(native,args=ARGS):
    if native:
        env=dict(os.environ,PROBRAW_NATIVE_ONLY="1",RUST_ANYTHING_FALLBACK_LOG="fallback.log")
        env["PATH"]=os.pathsep.join(d for d in env["PATH"].split(os.pathsep)
                                     if d and not shutil.which("python",path=d))
        result=subprocess.run([CLI,*args],capture_output=True,env=env,timeout=120,
                              creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        assert not Path("fallback.log").read_bytes()
        code,stdout,stderr=result.returncode,result.stdout,result.stderr
    else:
        with redirect_stdout(StringIO()) as out,redirect_stderr(StringIO()) as err:
            code=main(args)
        stdout,stderr=(f.getvalue().replace("\n",os.linesep).encode() for f in (out,err))
    outputs={}
    for name in FILES:
        p=Path(name)
        if p.exists():
            outputs[name]=p.read_bytes()
            p.unlink()
    cached={p.name:p.read_bytes() for p in Path("cache").glob("colprof/*.icc")}
    return dict(code=code,stdout=stdout,stderr=stderr,**outputs,cache=cached)


def details(a,b):
    if isinstance(a,bytes) and isinstance(b,bytes):
        i=next((i for i,(x,y) in enumerate(zip(a,b)) if x!=y),min(len(a),len(b)))
        return (i,len(a),len(b),a[max(0,i-50):i+60],b[max(0,i-50):i+60])
    if isinstance(a,dict) and isinstance(b,dict):
        return list(a),list(b)
    return type(a),type(b)


def compare(label,recipe=None,native_first=False,empty=False,code=0,env=None,args=ARGS):
    with TemporaryDirectory() as tmp,chdir(tmp),patch.dict(os.environ,{
        "PROBRAW_ARGYLL_CACHE_DIR":str(Path(tmp)/"cache"),"PROBRAW_ARGYLL_COLPROF_CACHE":"yes",
        "ICC_ARGYLL_COLPROF_ARGS":"","LC_ALL":"C","LANG":"C",**(env or {})}):
        Path("samples.json").write_text(json.dumps(samples(0 if empty else 24)),encoding="utf8")
        Path("r.json").write_text(json.dumps(recipe or {}),encoding="utf8")
        first=call(native_first,args)
        second=call(not native_first,args)
        print(label,first["code"],second["code"],len(first.get(FILES[0],b"")),"ICC bytes")
        if first["code"]!=code or second["code"]!=code:
            raise AssertionError((label,first["stderr"][:270],second["stderr"][:270]))
        if first!=second:
            for key in first.keys()|second.keys():
                if first.get(key)!=second.get(key):
                    print(key,details(first.get(key),second.get(key)))
            raise AssertionError(label)
        if code==0:
            assert len(first["cache"])==1 and list(first["cache"].values())==[first[FILES[0]]]
            assert first[FILES[2]]==first["stdout"][:-len(os.linesep)]
        else:
            assert not first["cache"] and not any(k in first for k in FILES)


def verify():
    assert external_tool_path("colprof")
    assert external_tool_path("xicclu") or external_tool_path("icclu")
    compare("missing-samples",code=2,args=[a if a!="samples.json" else "missing.json" for a in ARGS])
    compare("missing-recipe",code=2,args=[a if a!="r.json" else "absent.json" for a in ARGS])
    compare("no-Lab",code=2,empty=True)
    compare("unsupported-engine",recipe={"profile_engine":"test"},code=2)
    compare("missing-colprof",env={"PATH":"","PROBRAW_TOOL_DIR":""},code=2)
    for native_first in (False,True):
        order="Rust-first" if native_first else "Python-first"
        compare(order+"-matrix",{"argyll_colprof_args":["-ql","-as"]},native_first)
        compare(order+"-default",native_first=native_first)
        compare(order+"-env",native_first=native_first,env={"ICC_ARGYLL_COLPROF_ARGS":"-ql -ag"})


if __name__=="__main__":
    verify()

