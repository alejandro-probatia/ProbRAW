"""Check the directed CLI corpus independently of the dispatcher's fallback counter.

Run the same fixed inputs in empty directories. Compare the process exit, both
streams and every file, including unchanged inputs. Never write to the source
corpus or the user's configuration. Unsupported cases must fail before writing.
"""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import tomllib

ROOT = Path(__file__).resolve().parents[2]
CASES = ROOT / "rust/app-cases"
DEFAULT = ROOT / "rust/app/target/debug" / ("probraw-local.exe" if os.name == "nt" else "probraw-local")


def snapshot(work):
    return {file.relative_to(work): hashlib.sha256(file.read_bytes()).digest()
            for file in work.rglob("*") if file.is_file()}


def run_case(binary, item, directory=CASES):
    name = item["name"]
    test = tomllib.loads((directory / f"{name}.toml").read_text(encoding="utf-8"))
    assert test["args"] == item["args"]
    env = {key: val for key, val in os.environ.items() if not key.startswith(
        ("PROBRAW_", "NEXORAW_", "ICC_", "RUST_ANYTHING_", "PYTHON"))}
    env["PATH"] = os.pathsep.join(folder for folder in env["PATH"].split(os.pathsep)
                                  if folder and not shutil.which("python", path=folder))
    if shutil.which("python", path=env["PATH"]):
        raise RuntimeError("Python still on PATH")
    with tempfile.TemporaryDirectory(prefix="probraw-native-") as tmp:
        work = Path(tmp) / "case"
        work.mkdir()
        env.update(PROBRAW_HOME=tmp, PROBRAW_NATIVE_ONLY="1", ICC_DETERMINISTIC="1",
                   RUST_ANYTHING_FALLBACK_LOG=str(Path(tmp) / "delegations"))
        shutil.copytree(ROOT / "rust/fixtures/images", work / "rust/fixtures/images")
        if (inputs := directory / f"{name}.in").exists():
            shutil.copytree(inputs, work, dirs_exist_ok=True)
        before = snapshot(work)
        result = subprocess.run([binary, *item["args"]], cwd=work, env=env, capture_output=True,
                                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
        if Path(env["RUST_ANYTHING_FALLBACK_LOG"]).read_bytes():
            raise AssertionError(f"{name}: fallback log was not empty")
        if result.returncode == 125:
            if before != snapshot(work) or result.stdout:
                raise AssertionError(f"{name}: unsupported operation with side effects")
            return None
        def stream(suffix):
            # app record tokenizes absolute temporary paths. Reconstitute
            # Python repr(path) in file errors before comparing the bytes.
            raw = (directory / f"{name}.{suffix}").read_bytes()
            return raw.replace(b"[CWD]", repr(str(work.resolve()))[1:-1].encode())

        if (result.returncode != test["status"]["code"]
                or result.stdout != stream("stdout") or result.stderr != stream("stderr")):
            raise AssertionError(f"{name}: exit status or stream mismatch, rc={result.returncode}")
        expected = before | snapshot(directory / f"{name}.out")
        if expected != snapshot(work):
            raise AssertionError(f"{name}: input or output bytes differ")
        return result.returncode


def main(directory=CASES):
    binary = Path(sys.argv[1]).resolve() if len(sys.argv) == 2 else DEFAULT
    cases = [json.loads(row) for row in (ROOT / "rust/fixtures/cli.jsonl").read_text(
        encoding="utf-8").splitlines()]
    unhandled, errors, completed = [], [], []
    for item in cases:
        try:
            outcome = run_case(binary, item, directory)
        except AssertionError as error:
            errors.append(str(error))
            continue
        if outcome is None:
            unhandled.append(item["name"])
        else:
            completed.append(outcome)
    print(f"Native matches: {len(completed)}/{len(cases)} ({completed.count(0)} successful, "
          f"{completed.count(2)} expected errors)")
    print(f"Unsupported ({len(unhandled)}): {', '.join(unhandled)}")
    if errors:
        raise SystemExit("\n".join(errors))
    if unhandled:
        raise SystemExit(1)


if __name__ == "__main__":
    if CASES.exists():
        main()
    else:
        # The source distribution carries the original platform-specific
        # recordings. Never replace or repair a developer's existing corpus.
        sys.path.insert(0, str(ROOT / "rust"))
        from informes_qa.corpus import unpack

        with tempfile.TemporaryDirectory(prefix="probraw-cases-") as temp:
            folder = Path(temp) / "recordings"
            unpack(folder)
            main(folder)
