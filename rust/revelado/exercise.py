"""Recheck the sealed binaries without invoking external signing services."""

from pathlib import Path
import hashlib, json, os, platform, subprocess, sys
import tempfile

RUST = Path(__file__).resolve().parents[1]


def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def run(out):
    env = os.environ.copy()
    cli, desktop = [
        Path(env["PROBRAW_NATIVE_" + x]).resolve(strict=True) for x in ("CLI", "GUI")
    ]
    assert cli.parent == desktop.parent
    manifest = cli.parent / "SHA256SUMS"
    files = {
        p: h
        for h, p in (
            line.split("  ", 1)
            for line in manifest.read_text(encoding="utf-8").splitlines()
        )
    }
    assert {
        p.relative_to(cli.parent).as_posix()
        for p in cli.parent.rglob("*")
        if p.is_file()
    } == set(files) | {"SHA256SUMS"}
    for f, h in files.items():
        assert sha(cli.parent / f) == h, f
    assert not any(
        Path(f).suffix.lower() in {".py", ".pyd", ".pyc"}
        or Path(f).name.lower().startswith(("libpython", "python"))
        for f in files
    )
    data = {
        "system": platform.system(),
        "python": platform.python_version(),
        "cli_sha256": sha(cli),
        "desktop_sha256": sha(desktop),
        "files": files,
        "tests": {},
    }
    with tempfile.TemporaryDirectory() as sandbox:
        env.update(
            PROBRAW_NATIVE_ONLY="1",
            PROBRAW_HOME=sandbox,
            PROBRAW_SETTINGS_DIR=sandbox,
            QT_QPA_PLATFORM="offscreen",
            ICC_DETERMINISTIC="1",
            PYTHONDONTWRITEBYTECODE="1",
        )
        for name, script, argv in [
            ("cli", "fixtures/check_native.py", [cli]),
            ("editor", "desktop/tests/verify.py", ["--balance"]),
            ("inspection", "desktop/tests/inspector.py", []),
            ("sessions", "desktop/tests/sessions.py", []),
            ("standalone", "revelado/independent.py", [cli]),
        ]:
            run = subprocess.run(
                [sys.executable, RUST / script, *argv],
                env=env,
                cwd=RUST.parent,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                capture_output=True,
                timeout=300,
            )
            if run.returncode:
                raise RuntimeError(
                    (name, run.returncode, run.stdout[-600:], run.stderr[-1000:])
                )
            output = run.stdout.decode("utf8").strip().splitlines()
            data["tests"][name] = {"code": run.returncode, "messages": output}
            print(name, len(output), flush=True)
    out.write_text(
        json.dumps(data, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O")
    run(Path(sys.argv[1]))
