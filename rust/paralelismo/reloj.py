"""Separate Python control. Replay only the observed date for each source."""

import json
import sys
from datetime import datetime
from functools import partial
from pathlib import Path

from probraw import cli, sidecar
from probraw.profile import export
from probraw.provenance import probraw_proof

original = export._process_batch_develop_job


def timed(job, times):
    key = job[1].stem
    if key in times:

        class Clock:
            @staticmethod
            def now(tz):
                return datetime.fromisoformat(times[key]["proof"]).astimezone(tz)

        probraw_proof.datetime = Clock
        if "sidecar" in times[key]:
            sidecar._utc_now_iso = lambda: times[key]["sidecar"]
    return original(job)


if __name__ == "__main__":
    stamps = json.loads(Path(sys.argv[1]).read_bytes())
    export._process_batch_develop_job = partial(timed, times=stamps)
    sys.exit(cli.main(sys.argv[2:]))
