"""Compare candidate selection, scores, halos and measurements on the GUI test edge."""
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import warnings
import cv2
import numpy as np
from types import SimpleNamespace

warnings.filterwarnings("ignore",message='.*"Matplotlib".*')
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT / "src"))
os.environ["QT_QPA_PLATFORM"]="offscreen"
from probraw.ui.window.mtf import MTFAnalysisMixin


def sample(size):
    yy, xx = np.mgrid[:size, :size].astype(np.float32)
    d = (xx - size / 2.) + (yy - size / 2.) * .12
    edge = cv2.GaussianBlur((d > 0.).astype(np.float32), (0, 0), sigmaX=2.4, sigmaY=2.4)
    return np.repeat((.18 + .64 * edge)[..., None], 3, axis=2)


def evaluate(image, params):
    owner = MTFAnalysisMixin()
    def slider(low, high, value):
        return SimpleNamespace(value=lambda: value, minimum=lambda: low, maximum=lambda: high)
    owner.slider_sharpen = slider(0, 300, params["amount"])
    owner.slider_radius = slider(1, 80, params["radius"])
    owner._mtf_auto_candidate_cache_get = lambda key: None
    owner._mtf_auto_candidate_cache_put = lambda *args: None
    owner._mtf_cache_token = lambda data: ""
    x, y, w, h = params["roi"]
    x0, y0 = max(0, x-128), max(0, y-128)
    prepared = {"image": np.ascontiguousarray(image[y0:y+h+128,x0:x+w+128]),
                "relative_roi": (x-x0,y-y0,w,h), "analysis_roi": tuple(params["roi"])}
    records = []
    for amount, radius in owner._mtf_auto_sharpen_candidates():
        result = owner._mtf_auto_sharpen_candidate_result(prepared, amount_slider=amount, radius_slider=radius)
        score = owner._mtf_auto_sharpen_score(result,amount=amount/100.,radius=radius/10.)
        qa = owner._mtf_auto_sharpen_quality_metrics(result)
        row = dict(amount_slider=amount,radius_slider=radius,score=score,
                   effective_mtf50=qa["effective_mtf50"], mtf50_gap=qa["mtf50_gap"],
                   mtf_peak_boost=qa["mtf_peak_boost"], **owner._mtf_auto_sharpen_halo_metrics(result))
        row.update({name:getattr(result,name) for name in ("mtf50","mtf50p","mtf30","mtf10","acutance")})
        row.update(angle=result.edge_angle_degrees, overshoot=result.overshoot, undershoot=result.undershoot,
                   post_nyquist=owner._mtf_post_nyquist_metrics(result))
        records.append(row)
    best = owner._mtf_auto_sharpen_select_best(records)
    return dict(candidates=records, best={k:best[k] for k in list(best)[:9]})


def run(folder, binary, params):
    folder.mkdir(parents=True,exist_ok=False)
    image = sample(params["size"][0])
    image.astype("<f4").tofile(folder / "linear.f32")
    (folder / "input.json").write_text(json.dumps(params), encoding="utf-8")
    subprocess.run([binary,folder],check=True,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    expected = evaluate(image,params)
    ref = json.dumps(expected,indent=2,ensure_ascii=False,allow_nan=False).encode()
    (folder / "python.json").write_bytes(ref)
    actual = (folder / "native.json").read_bytes()
    native = json.loads(actual)
    diff = [(a["amount_slider"],a["radius_slider"],[k for k in a if a[k]!=b[k]])
            for a,b in zip(expected["candidates"],native["candidates"],strict=True) if a!=b]
    print("Candidatos",len(expected["candidates"]),"diferencias",len(diff),diff[:2])
    for key in ("amount_slider","radius_slider","halo","score"):
        print(key,expected["best"][key],native["best"][key])
    return {"params":params,"total":len(expected["candidates"]),"differences":diff,
            "best":expected["best"], "native":native["best"],
            "sha256":[sha256(b).hexdigest() for b in (ref,actual)]}


if __name__=="__main__":
    directory = Path(sys.argv[1])
    exe = ROOT / "rust/mtf/target/release/examples" / ("auto.exe" if os.name=="nt" else "auto")
    report = dict(platform=sys.platform, binary=sha256(exe.read_bytes()).hexdigest(),cases=[])
    for name,p in [
        ("reference",dict(size=[260,260],roi=[60,60,140,140],amount=0,radius=10)),
        ("custom",dict(size=[440,440],roi=[161,178,101,96],amount=77,radius=17))
    ]:
        report["cases"].append(run(directory/name,exe,p))
    (directory/"result.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8",newline="\n")
    sys.exit(int(any(len(set(d["sha256"]))!=1 for d in report["cases"])))
