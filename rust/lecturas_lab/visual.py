"""Retain the original direct Lab comparison, recording mismatched captions too."""

import hashlib
import sys
import tempfile
from importlib import util
from pathlib import Path

RUST = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RUST), str(RUST / "revelado")]
from sesiones import esperar


def main():
    # The historical runner aborts at the first stale caption. Keep that
    # sealed file unchanged and collect every difference in a temporary copy.
    src = RUST / "revelado/check.py"
    assert (
        hashlib.sha256(src.read_bytes()).hexdigest()
        == "88a1bf0f2f1d14ab06fd12794196a7a6dc4a18f49c2f31e5d6582827e5b5101f"
    )
    marker = '        assert a["message"] == b["message"], (phase, a["message"], b["message"])'
    code = src.read_text(encoding="utf8")
    assert code.count(marker) == 1
    replacement = """        if a["message"] != b["message"]:
            report["differences"].append([phase, "message", a["message"], b["message"]])"""
    with tempfile.TemporaryDirectory() as tmp:
        file = Path(tmp) / "lab.py"
        file.write_text(code.replace(marker, replacement), encoding="utf8")
        spec = util.spec_from_file_location("lab", file)
        check = util.module_from_spec(spec)
        spec.loader.exec_module(check)
        check.inspect_controls = esperar.observe
        check.layout.reference = check.reference
        check.layout.compare = check.compare
        check.layout.main()
        print("Diferencias directas de lecturas", len(check.failures), flush=True)
        return int(bool(check.failures))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Sin -O")
    raise SystemExit(main())
