"""Diagnose differences on volatile inputs without replacing the original runs."""
import argparse
from contextlib import redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
import time
from unittest.mock import patch

from battery import RUST, identity, settings, sha
from paths import changed_fields, snapshot, summary


def control(base):
    cli, _, report = identity()
    env = settings(base / "config")
    log = base / "native.log"
    native = dict(env, PROBRAW_NATIVE_ONLY="1", RUST_ANYTHING_FALLBACK_LOG=str(log))
    sys.path.insert(0, str(RUST / "fixtures"))
    import cgats_bytecheck
    message = StringIO()
    with redirect_stdout(message), patch.dict(os.environ, native, clear=True):
        cgats_bytecheck.compare(cli)
    report["cgats_same_utc"] = message.getvalue().strip()
    case = base / "run"
    case.mkdir()
    image = case / "image.tiff"
    shutil.copyfile(RUST / "fixtures/images/ramp.tiff", image)
    if os.name != "nt":
        os.utime(image, (time.time()+86400, 1685050234.125))
    for label, args, order in (
        ("same_file", ["metadata", "image.tiff", "--no-c2pa"], ["python","rust"]),
        ("sampling", ["tune-performance"], ["python","rust","python","rust"]),
    ):
        results = []
        reports = []
        for i,variant in enumerate(order):
            cmd = [cli] if variant == "rust" else [sys.executable, "-m", "probraw"]
            initial = snapshot(case)
            if os.name == "nt":
                os.utime(image, (1694030400.25, 1685050234.125))
            result,_ = summary(case, [*cmd,*args,"--out","report.json"],
                               native if variant=="rust" else env, initial)
            assert result["exit"] == 0 and not result["changed_inputs"]
            if variant=="rust":
                assert log.read_bytes() == b""
            output = case / "report.json"
            reports.append(json.loads(output.read_bytes()))
            output.rename(base / f"{label}-{i}.json")
            results.append(result)
        report[label] = dict(order=order, equivalent=results[0]==results[1],
            fields_vs_first=[changed_fields(reports[0],other) for other in reports[1:]],
            runs=results)
    report["fixture_sha256"] = sha(image)
    return report


if __name__=="__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("private",type=Path)
    out = ap.parse_args().private.resolve()
    out.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=out) as tmp:
        result = control(Path(tmp))
        print(result["cgats_same_utc"],result["same_file"]["equivalent"],
              result["sampling"]["fields_vs_first"])
        (out/"controls.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf8")
