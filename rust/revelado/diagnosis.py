"""Trace only the exception reported by the original CLI on a disposable two-image batch."""

import json
from pathlib import Path
import tempfile, sys
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "signing"))
import compare as c

TRACE = r"""
import sys,json,re,traceback
from pathlib import Path
from probraw import cli
def report(*args, **kwargs):
    exc=sys.exception()
    if exc is not None:
        frames=[(Path(f.filename).name,f.lineno,f.name) for f in traceback.extract_tb(exc.__traceback__)]
        if exc.__cause__:
            for fn,line,name in re.findall(r'File "(.*?)", line (\d+), in (\S+)',str(exc.__cause__)):
                frames.append((Path(fn).name,int(line),name))
        Path("../trace.json").write_text(json.dumps(dict(kind=type(exc).__name__,winerror=getattr(exc,"winerror",None),errno=getattr(exc,"errno",None),frames=frames)))
    print(*args,**kwargs)
cli.print=report
raise SystemExit(cli.main(sys.argv[1:]))
"""


def main(folder, count):
    folder.mkdir(parents=True, exist_ok=False)
    cli, _, data = c.identity()
    data["runs"] = []
    setup = c.setup
    execute = c.execute

    def prefill(name, work, env, url):
        args = setup(name, work, env, url)
        if preloaded:
            from probraw.profile.generic import ensure_generic_output_profile

            ensure_generic_output_profile("srgb", directory=work / "render/_profiles")
        return args

    def execute_trace(args, work, env):
        if args[:3] == [sys.executable, "-m", "probraw"]:
            args = [sys.executable, "-c", TRACE, *args[3:]]
        return execute(args, work, env)

    with (
        c.authority(folder) as server,
        patch.object(c, "execute", execute_trace),
        patch.object(c, "setup", prefill),
    ):
        for i in range(count):
            for preloaded in (False, True):
                row = {"preloaded": preloaded}
                with tempfile.TemporaryDirectory(dir=folder) as temp:
                    try:
                        result = c.run_case("parallel", Path(temp), cli, server)
                        row["rust"] = result["rust"]["exit"]
                        row["python"] = result["python"]["exit"]
                        row["different"] = list(result["direct_differences"])
                    except AssertionError as exc:
                        fields = exc.args[0]
                        if not isinstance(fields, tuple) or fields[:3] != (
                            "parallel",
                            "python",
                            2,
                        ):
                            raise
                        row.update(
                            rust=0,
                            python=2,
                            exception=json.loads(
                                (Path(temp) / "parallel/trace.json").read_bytes()
                            ),
                        )
                    print(i, row, flush=True)
                    data["runs"].append(row)
                (folder / "diagnosis.json").write_text(
                    json.dumps(data, indent=2) + "\n", encoding="utf-8", newline="\n"
                )
    return int(
        any(r["rust"] != r["python"] or r.get("different") for r in data["runs"])
    )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Sin -O")
    raise SystemExit(main(Path(sys.argv[1]).resolve(), int(sys.argv[2])))
