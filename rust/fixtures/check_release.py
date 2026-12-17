"""Verify native dispatch and the temporary original route on the same build."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
EXE = "probraw-local.exe" if os.name == "nt" else "probraw-local"


def main():
    binary = Path(sys.argv[1]).resolve() if len(sys.argv)==2 else ROOT / "rust/app/target/release" / EXE
    config = json.loads((ROOT/"rust/app/rust-anything.json").read_bytes())
    units = {cmd:unit["switch"] for unit in config["units"] for cmd in unit["commands"]}
    clean = {k:v for k,v in os.environ.items()
             if not k.startswith(("PROBRAW_", "RUST_ANYTHING_", "NEXORAW_", "ICC_"))}
    with tempfile.TemporaryDirectory(prefix="probraw-switch-") as temp:
        root = Path(temp)
        log = root / "delegated.log"
        audit = root / "journal.jsonl"
        clean.update(PYTHONPATH=str(ROOT / "src"), PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1",
                     ICC_DETERMINISTIC="1", PROBRAW_HOME=temp, COLUMNS="80",
                     PATH=str(Path(sys.executable).parent)+os.pathsep+os.environ["PATH"],
                     RUST_ANYTHING_FALLBACK_LOG=str(log), RUST_ANYTHING_FALLBACK_JOURNAL=str(audit))
        def call(args, **updates):
            result = subprocess.run([binary, *args], env=dict(clean, **updates), cwd=temp,
                                    timeout=60,capture_output=True,
                                    creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
            return result.returncode,result.stdout,result.stderr
        names = []
        for command in config["commands"]:
            args = [command, "--help"]
            expected = call(args, PROBRAW_NATIVE_ONLY="1")
            assert expected[0] == 0 and expected[1] and not expected[2], command
            reset = {units[command]:"original"}
            assert call(args, PROBRAW_NATIVE_ONLY="1", **reset)[0] == 125, command
            assert call(args, **reset) == expected, command
            names.append(command)
        version = call(["--version"], PROBRAW_NATIVE_ONLY="1")
        assert version[0] == 0 and version[1]
        assert call(["--version"], RUST_ANYTHING_MODE="old") == version
        names.append(config["name"])
        # A non-secret canary must be absent from both fallback logs.
        marker="probraw-redaction-test"
        test = call(["proof-keygen", "--passphrase", marker, "--help"],RUST_ANYTHING_MODE="old")
        assert test[0] == 0
        names.append("proof-keygen")
        assert log.read_text().splitlines()==names
        records=[json.loads(row) for row in audit.read_bytes().splitlines()]
        assert [row["args"] for row in records]==[[n,"[redacted]"] for n in names]
        assert marker.encode() not in audit.read_bytes()
        assert not list(root.rglob("*.pem"))
    print(f"Verified {len(units)-1} command switches, global rollback, native guard and redacted logs")


if __name__ == "__main__":
    main()
