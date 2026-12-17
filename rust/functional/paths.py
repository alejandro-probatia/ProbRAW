"""Differential product scenarios. Only project fixtures and temporary identities.

Compare real processes at the same paths. No ignored bytes or numeric tolerances.
Record exit 125 distinctly from the reference's own errors. No key material,
raw outputs, host paths or local identities are included in the public summary.
"""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from PIL import ImageCms
import tifffile

from battery import NEF, ROOT, RUST, identity, settings, sha
from probraw.provenance import probraw_proof


def snapshot(path):
    return {f.relative_to(path).as_posix(): sha(f) if f.is_file() else "dir"
            for f in sorted(path.rglob("*"))}


def prepare(folder):
    for part in ("charts", "targets"):
        (folder / part).mkdir()
    shutil.copyfile(ROOT / "testdata/charts/synthetic_colorchecker.tiff", folder/"charts/chart.tiff")
    shutil.copyfile(ROOT / "testdata/references/colorchecker24_colorchecker2005_d50.json", folder/"ref.json")
    shutil.copyfile(ROOT / "testdata/recipes/scientific_recipe.yml", folder/"base.yml")
    shutil.copyfile(RUST / "fixtures/images/ramp.tiff", folder/"targets/a.tiff")
    (folder / "standard.icc").write_bytes(ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes())
    probraw_proof.generate_ed25519_identity(private_key_path=folder/"key.pem", public_key_path=folder/"public.pem")
    recipes = {
        "r": {}, "ahd": {"demosaic_algorithm":"ahd"},
        "wb": {"white_balance_mode":"camera_metadata","profiling_mode":False},
        "srgb": {"output_space":"srgb","profiling_mode":False,"output_linear":False, "tone_curve":"srgb"},
        "curve": {"tone_curve":"gamma:2.2","profiling_mode":False,"output_linear":False},
        "bad": {"demosaic_algorithm":"invalid-mode"},
        "cache":{"use_cache":True},
    }
    for key, data in recipes.items():
        (folder/f"{key}.json").write_text(json.dumps(data), encoding="utf8")
    (folder/"roi.json").write_text(json.dumps({"path":"targets/a.tiff","display_dimensions":[48,32],
                                              "display_roi":[4,6,20,18],"padding":1}),encoding="utf8")
    (folder/"failure.tif").write_bytes(b"truncated")
    (folder/"kept.tiff").write_bytes(b"existing render")
    (folder/"kept_v002.tiff").write_bytes(b"another render")
    (folder/"kept-audit.tiff").write_bytes(b"existing audit")
    (folder/"qa1.json").write_text('{"status":"validado","checks":[]}',encoding="utf8")
    (folder/"qa2.json").write_text('{"status":"rechazado","checks":[]}',encoding="utf8")


def plan(raw, extra=False):
    for command in ("check-tools","check-color-environment","check-display-profile","check-amaze",
                    "check-c2pa","tune-performance"):
        yield command, [command,"--out","report.json"], ""
    yield "qa", ["compare-qa-reports","qa1.json","qa2.json","--out","report.json"], ""
    yield "roi", ["mtf-roi-worker","roi.json","region.npz"], ""
    yield "metadata", ["metadata","targets/a.tiff","--out","meta.json","--no-c2pa"], ""
    manual = ["detect-chart","charts/chart.tiff","--out","detection.json",
              "--manual-corners","0,0","719,0","719,479","0,479"]
    yield "chart-manual", manual, ""
    yield "chart-auto", manual[:4], ""
    yield "sample", ["sample-chart","charts/chart.tiff","--detection","detection.json",
                     "--reference","ref.json","--out","samples.json"], "detection"
    yield "cgats", ["export-cgats","samples.json","--out","chart.ti3"], "samples"
    yield "calibrate", ["build-develop-profile","samples.json","--recipe","base.yml",
                        "--out","profile.json","--calibrated-recipe","cal.json"], "samples"
    yield "auto-batch", ["auto-profile-batch","--charts","charts","--targets","targets","--recipe","base.yml",
                         "--reference","ref.json","--profile-out","camera.icc","--profile-report","profile.json",
                         "--out","renders","--workdir","work","--allow-fallback-detection",
                         "--profile-workers","1","--workers","1"], ""
    if raw:
        # This image is real but is not a qualified chart capture. Check the
        # validation path, never try to turn a rejection into a usable ICC.
        yield "auto-nef", ["auto-profile-batch","--charts","charts","--targets","targets","--recipe","base.yml",
                           "--reference","ref.json","--profile-out","camera.icc","--profile-report","profile.json",
                           "--out","renders","--workdir","work","--profile-workers","1","--workers","1"], "raw"
    for name, source, recipe, output, audit in (
        ("linear","targets/a.tiff","r.json","result.tiff","audit.tiff"),
        ("tone","targets/a.tiff","curve.json","result.tiff","audit.tiff"),
        ("existing","targets/a.tiff","r.json","kept.tiff","kept-audit.tiff"),
        ("malformed","failure.tif","r.json","result.tiff","audit.tiff"),
        ("bad-algorithm","targets/a.tiff","bad.json","result.tiff","audit.tiff"),
        ("cache","targets/a.tiff","cache.json","result.tiff","audit.tiff"),
        ("nef-ahd","source.NEF","ahd.json","result.tiff","audit.tiff"),
        ("nef-camera","source.NEF","wb.json","result.tiff","audit.tiff"),
        ("nef-invalid","source.NEF","bad.json","result.tiff","audit.tiff"),
    ):
        if name == "nef-invalid" and not extra:
            continue
        nef=source.endswith("NEF")
        if nef and not raw:
            continue
        opts = ["--cache-dir","cache"] if name=="cache" else []
        yield name, ["develop",source,"--recipe",recipe,"--out",output,"--audit-linear",audit,*opts], "raw" if nef else ""
    for name, group, recipe, codec, threads, source in (
        ("generic","targets","srgb.json","none","1",""),
        ("jpeg","targets","r.json","jpeg","1",""),
        ("parallel","targets","r.json","none","2","two"),
        ("batch-nef","raw","r.json","none","1","raw"),
    ):
        if source=="raw" and not raw:
            continue
        profile = [] if name=="generic" else ["--profile","standard.icc"]
        yield name, ["batch-develop",group,"--out","render","--recipe",recipe,*profile,
                     "--proof-key","key.pem","--proof-public-key","public.pem","--no-c2pa",
                     "--workers",threads,"--tiff-compression",codec], source


def summary(work, cmd, env, initial):
    proc = subprocess.run(cmd, cwd=work, env=env, capture_output=True, timeout=420,
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    after=snapshot(work)
    # No PEM, source image or environment profile is ever copied out of the sandbox.
    result={"exit":proc.returncode, "stdout": hashlib.sha256(proc.stdout).hexdigest(),
            "stderr":hashlib.sha256(proc.stderr).hexdigest(),
            "changed_inputs":[name for name,v in initial.items() if after.get(name)!=v],
            "outputs":{k:v for k,v in after.items() if k not in initial and not k.endswith(".pem")}}
    if proc.returncode == 0:
        tiffs={}
        for name in result["outputs"]:
            if name.lower().endswith((".tif",".tiff")):
                with tifffile.TiffFile(work/name) as container:
                    page=container.pages[0]
                    tiffs[name]={"bits":page.bitspersample, "icc":34675 in page.tags,
                                 "dimensions":[page.imagewidth,page.imagelength]}
        if tiffs:
            result["tiff"]=tiffs
    return result, proc.stderr


def changed_fields(a,b,prefix=""):
    if isinstance(a,dict) and isinstance(b,dict):
        return [field for key in sorted(a.keys()|b.keys())
                for field in changed_fields(a.get(key),b.get(key),prefix+"."+key)]
    if isinstance(a,list) and isinstance(b,list) and len(a)==len(b):
        return [field for i,(left,right) in enumerate(zip(a,b)) for field in
                changed_fields(left,right,f"{prefix}[{i}]")]
    return [prefix] if a!=b else []


def hybrid_fields(case, pair):
    # Report paths to differing fields only. Never export their values.
    left, right = (pair[v]["outputs"] for v in ("python", "hybrid"))
    result = {}
    for name in sorted(left.keys() & right.keys()):
        if name.endswith(".json") and left[name] != right[name]:
            values = [json.loads((case/v/name).read_bytes()) for v in ("python", "hybrid")]
            result[name] = changed_fields(*values)
    return result


def explain(case, name):
    files={"metadata":"meta.json","tune-performance":"report.json","cgats":"chart.ti3"}
    if name not in files:
        return []
    targets=[case/k/files[name] for k in ("python","rust")]
    if not all(p.exists() for p in targets):
        return []
    if name=="cgats":
        a,b=[p.read_bytes().splitlines(keepends=True) for p in targets]
        return ["CREATED" if x.startswith(b"CREATED ") and y.startswith(b"CREATED ") else str(i)
                for i,(x,y) in enumerate(zip(a,b),1) if x!=y]+(["length"] if len(a)!=len(b) else [])
    return changed_fields(*(json.loads(p.read_bytes()) for p in targets))


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("private", type=Path)
    ap.add_argument("--nef",action="store_true")
    ap.add_argument("--recheck",action="store_true",
                    help="Repeat blocked paths with fallback enabled and test invalid NEF recipe")
    ap.add_argument("--only",nargs="+")
    opt=ap.parse_args()
    out=opt.private.resolve()
    out.mkdir(exist_ok=True,parents=True)
    cli, _, report=identity()
    result_file=out/("hybrid.json" if opt.recheck else "paths.json")
    if opt.only and result_file.exists():
        old=json.loads(result_file.read_bytes())
        assert all(old[k]==v for k,v in report.items())
        report=old
    results=report.setdefault("tests",{})
    seed={}
    with tempfile.TemporaryDirectory(prefix="probraw-paths-",dir=out) as tmp:
        base=Path(tmp)/"input"
        base.mkdir()
        prepare(base)
        for name,args,source in plan(opt.nef, opt.recheck):
            if opt.only and name not in opt.only and name not in {"chart-manual","sample"}:
                continue
            case=Path(tmp)/name
            work=case/"run"
            pair={}
            variants=["python","rust"]
            if name in {"chart-auto","malformed"}:
                variants.append("hybrid")
            for variant in variants:
                shutil.copytree(base,work)
                if source=="raw":
                    (work/"raw").mkdir()
                    target={"batch-nef":"raw/source.NEF","auto-nef":"charts/source.NEF"}.get(name,"source.NEF")
                    shutil.copyfile(NEF, work/target)
                if source=="two":
                    shutil.copyfile(work/"targets/a.tiff",work/"targets/b.tiff")
                if source in {"detection","samples"}:
                    (work/f"{source}.json").write_bytes(seed[source])
                env=settings(case/"sandbox")
                env["COLUMNS"]="80"
                before=snapshot(work)
                if variant=="python":
                    reference=before
                    cmd=[sys.executable,"-m","probraw",*args]
                elif variant=="rust":
                    assert reference==before
                    env.update(PROBRAW_NATIVE_ONLY="1", RUST_ANYTHING_FALLBACK_LOG=str(case/"fallback.log"))
                    cmd=[cli,*args]
                else:
                    assert reference==before
                    env.update(RUST_ANYTHING_FALLBACK_LOG=str(case/"hybrid.log"),
                               RUST_ANYTHING_FALLBACK_JOURNAL=str(case/"private.jsonl"))
                    cmd=[cli,*args]
                result,errors=summary(work,cmd,env,before)
                if variant=="rust":
                    assert (case/"fallback.log").read_bytes()==b""
                    if opt.recheck and result["exit"]==125 and "hybrid" not in variants:
                        variants.append("hybrid")
                if errors:
                    (out/f"{name}-{variant}.stderr").write_bytes(errors)
                if variant=="python" and name in {"chart-manual","sample"}:
                    key="detection" if name=="chart-manual" else "samples"
                    seed[key]=(work/f"{key}.json").read_bytes()
                pair[variant]=result
                work.rename(case/variant)
                if (case/"sandbox").is_dir():
                    (case/"sandbox").rename(case/(variant+"-settings"))
            py,rs=pair["python"],pair["rust"]
            delta=[k for k in sorted(set(py)|set(rs)) if py.get(k)!=rs.get(k)]
            status=("blocked" if rs["exit"]==125 else "different" if delta else
                    "matched_error" if py["exit"] else "matched")
            results[name]=dict(args=args, status=status, differences=delta, fields=explain(case,name), **pair)
            if "hybrid" in pair:
                results[name].update(fallback=(case/"hybrid.log").read_text().splitlines(),
                                     hybrid_identical=pair["hybrid"]==py)
                if opt.recheck:
                    results[name]["hybrid_fields"]=hybrid_fields(case,pair)
            result_file.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
            print(name,status,py["exit"],rs["exit"],delta,flush=True)
    print(Counter(row["status"] for row in results.values()))


if __name__=="__main__":
    main()
