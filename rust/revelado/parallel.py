"""Retain both sets of outputs even when the reference fails before comparison."""

import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "signing"))
import compare


def main(base):
    base.mkdir(parents=True, exist_ok=False)
    cli, _, data = compare.identity()
    original = compare.record
    observed = []

    def record(proc, work, before):
        result = original(proc, work, before)
        if not observed or observed[-1] != result:
            observed.append(result)
        return result

    complete = None
    error = None
    with compare.authority(base) as server, patch.object(compare, "record", record):
        try:
            complete = compare.run_case("parallel", base, cli, server)
        except AssertionError as exc:
            fields = exc.args[0]
            if not isinstance(fields, tuple) or fields[:3] != ("parallel", "python", 2):
                raise
            if b"WinError 32" in fields[3]:
                error = "WinError 32"
            elif b"Errno 13" in fields[3] and b"sRGB.icm" in fields[3]:
                error = "Errno 13 - sRGB.icm"
            else:
                raise
    assert len(observed) == 2
    rust, python = observed
    assert rust["exit"] == 0 and python["exit"] == (0 if complete else 2)
    assert (
        not (base / "parallel/trace.log").exists()
        or not (base / "parallel/trace.log").stat().st_size
    )
    data.update(rust=rust, python=python, complete=complete, reference_failure=error)
    (base / "parallel.json").write_text(
        json.dumps(data, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    print(
        "Rust",
        rust["exit"],
        "Python",
        python["exit"],
        "reference failure",
        error,
        flush=True,
    )
    return int(rust != python)


if __name__ == "__main__":
    if not __debug__:
        sys.exit("Ejecutar sin -O")
    sys.exit(main(Path(sys.argv[1]).resolve()))
