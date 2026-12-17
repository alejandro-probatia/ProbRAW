"""Cross-check a rejected C2PA password with disposable keys and local TSA."""

import sys
import json
from pathlib import Path
import tempfile
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "signing"))
import compare as c


def main(folder):
    folder.mkdir(parents=True, exist_ok=False)
    cli, _, data = c.identity()
    data["runs"] = []
    original = c.record
    observed = []
    seen = []

    def record(proc, work, before):
        result = original(proc, work, before)
        if not seen or seen[-1] is not proc:
            seen.append(proc)
            last = proc.stderr.splitlines()[-1]
            observed.append(
                {
                    "result": result,
                    "last": c.digest(last),
                    "lines": len(proc.stderr.splitlines()),
                    "warning": b"colour-science.org" in proc.stderr,
                }
            )
        return result

    with c.authority(folder) as server, patch.object(c, "record", record):
        for i in range(5):
            with tempfile.TemporaryDirectory(dir=folder) as temp:
                observed = []
                seen.clear()
                try:
                    row = c.run_case("wrong_secret", Path(temp), cli, server)
                except AssertionError as error:
                    if error.args[0] != ("error mismatch", "wrong_secret", ["stderr"]):
                        raise
                    row = None
                assert len(observed) == 2
                assert all(item["result"]["exit"] == 2 for item in observed)
                print(
                    i,
                    [
                        (
                            x["result"]["stderr"][:6],
                            x["last"][:6],
                            x["lines"],
                            x["warning"],
                        )
                        for x in observed
                    ],
                    flush=True,
                )
                data["runs"].append(
                    {"rust": observed[0], "python": observed[1], "case": row}
                )
    (folder / "password.json").write_text(
        json.dumps(data, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    return int(any(not row["case"] for row in data["runs"]))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Sin -O")
    raise SystemExit(main(Path(sys.argv[1]).resolve()))
