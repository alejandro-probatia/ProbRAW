"""Describe uncached colprof byte variation. No normalization or threshold."""
from pathlib import Path
import json
import os
import time
from tempfile import TemporaryDirectory
from contextlib import chdir
from unittest.mock import patch

from builder_verify import call, samples


def inspect():
    with TemporaryDirectory() as tmp,chdir(tmp),patch.dict(os.environ,{
        "PROBRAW_ARGYLL_CACHE_DIR":str(Path(tmp)/"cache"),"PROBRAW_ARGYLL_COLPROF_CACHE":"off",
        "ICC_ARGYLL_COLPROF_ARGS":"","LC_ALL":"C","LANG":"C"}):
        Path("samples.json").write_text(json.dumps(samples()),encoding="utf8")
        Path("r.json").write_text(json.dumps({"argyll_colprof_args":["-ql","-as"]}),encoding="utf8")
        baseline=call(False)
        assert baseline["code"]==0 and not baseline["cache"]
        for engine in ("Python","Rust"):
            time.sleep(1.1)
            other=call(engine=="Rust")
            assert other["code"]==0 and not other["cache"]
            for key in baseline:
                a,b=baseline[key],other[key]
                if a==b:
                    print(f"Python vs {engine}  {key}  exact")
                elif isinstance(a,bytes) and isinstance(b,bytes):
                    diff=[i for i,(x,y) in enumerate(zip(a,b)) if x!=y]
                    print(f"Python vs {engine}  {key}  {len(diff)} differing offsets, lengths {len(a)}/{len(b)}",diff[:80])
                    if key!="camera.icc":
                        raise AssertionError(f"unexpected change in {key}")
                else:
                    raise AssertionError(key)


if __name__=="__main__":
    inspect()

