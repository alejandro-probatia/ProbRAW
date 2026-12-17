"""Compare saved session files with the Python writer using only private copies."""
from dataclasses import asdict
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from unittest.mock import patch
from verify import EXE, ROOT, TARGET, gui_env
from probraw import session
from probraw.core.models import Recipe


def run_case(folder, kind):
    root = folder / "Sesión óptica ñ"
    root.mkdir()
    assert root == root.resolve()
    image = root / "01_ORG" / "cámara.tiff"
    image.parent.mkdir()
    shutil.copy2(ROOT / "rust/fixtures/images/ramp.tiff",image)
    sidecar = Path(str(image)+".probraw.json")
    if kind=="sidecar":
        sidecar.write_text(json.dumps({"development_profile":{"id":"selected"}}))
    config = root / ("config" if kind=="legacy" else "00_configuraciones") / "session.json"
    payload = {}
    if kind!="new":
        config.parent.mkdir()
        payload = dict(version=1,metadata={"name":"Cámara de prueba","capture_notes":"año 2026",
                      "illumination_notes":"lámpara D50","created_at":"2025-01-27T18:11:10+00:00"},
                      state={"development_profiles":[{"id":"selected","title":"Medición"}],
                             "active_development_profile_id":"other","profile_min_confidence":.32,
                             "recipe":{"exposure_compensation":0.5,"illuminant_metadata":"neutro"}},
                      queue=[{"source":"   "},None,{"source":"\u001cA.nef\t","status":"pending"},
                             {"source":"A.nef","status":"done","message":"Se procesó","output_tiff":"A.tif"},
                             {"source":13,"message":True}])
        if kind=="paths":
            payload["directories"]={"charts":"carta/é","profiles":"../outside",
                                    "exports":"/carpeta/externa" if os.name=="nt" else r"C:\otra"}
        if kind=="controls":
            payload["state"].update({
                "render_adjustments":{"temperature_kelvin":6504,"tint":3.5,"vibrance":-0.35},
                "adjustments":{"sharpen":83,"ca_red":-31},
                "detail_profiles":[{"id":"op","name":"Óptica"}],
                "tiff_compression":"deflate","tiff_maxworkers":3,
            })
        config.write_text(json.dumps(payload,ensure_ascii=False,indent=2),encoding="utf-8")
    known={f:f.read_bytes() for f in root.rglob("*") if f.is_file() and f!=config}
    before = datetime.now(timezone.utc).replace(microsecond=0)
    actual = subprocess.run([EXE, "--check-session-offscreen", image, kind, root],
                            cwd=folder, env=gui_env(folder),capture_output=True,
                            creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0), timeout=60)
    assert actual.returncode==0,(kind,actual.returncode,actual.stderr)
    assert not (folder/"outside").exists()
    assert all(f.read_bytes()==data for f,data in known.items())
    files={p for p in root.rglob("*") if p.is_file()}
    assert files==set(known)|{config}, files
    observed=config.read_bytes()
    written=json.loads(observed)
    changed=written["metadata"]["updated_at"]
    assert before <= datetime.fromisoformat(changed) <= datetime.now(timezone.utc)
    if kind=="new":
        created=written["metadata"]["created_at"]
        assert before<=datetime.fromisoformat(created)<=datetime.fromisoformat(changed)
        payload={"metadata":{"created_at":created}}
    state=payload.setdefault("state",{})
    recipe=asdict(Recipe(exposure_compensation=-.75,illuminant_metadata=None if kind=="new" else "neutro"))
    state.setdefault("recipe",{}).update(recipe)
    profile="selected" if kind=="sidecar" else state.get("active_development_profile_id","")
    payload.setdefault("queue",[]).append({"source":str(image),"development_profile_id":profile})
    with patch.object(session,"_utc_now_iso",lambda:changed):
        saved=session.save_session(root,payload)
    assert observed==config.read_bytes(), (kind,[k for k in saved if saved[k]!=written[k]])
    assert session.load_session(root)==saved
    print(kind, "exact saved session, queue and profiles preserved")


if __name__ == "__main__":
    for kind in ["new","current","legacy","paths","sidecar","controls"]:
        with tempfile.TemporaryDirectory(dir=TARGET) as temp:
            run_case(Path(temp),kind)
