"""Assemble the exact tested pair in a new folder, keeping build_local output intact."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from battery import ROOT, RUST, identity, settings, sha

sys.path.insert(0, str(RUST))
from build_local import release_hashes


def check_manifest(folder):
    expected = {}
    for line in (folder / "SHA256SUMS").read_text("utf8").splitlines():
        digest, name = line.split("  ", 1)
        expected[name] = digest
    actual = {
        p.relative_to(folder).as_posix(): sha(p)
        for p in folder.rglob("*")
        if p.is_file() and p != folder / "SHA256SUMS"
    }
    if expected != actual:
        raise RuntimeError("El contenido del paquete cambió")
    return len(actual)


def assemble(template):
    cli, gui, _ = identity()
    if sha(gui) != sha(template / gui.name):
        raise ValueError("No coincide el escritorio para el que se preparó Qt")
    if (template / "SHA256SUMS").exists():
        check_manifest(template)
    package = Path(tempfile.mkdtemp(prefix="probraw-0.4.4-local-", dir=RUST / "target"))
    shutil.copytree(
        template,
        package,
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns("SHA256SUMS", cli.name, gui.name),
    )
    for binary in (cli, gui):
        target = package / binary.name
        shutil.copy2(binary, target)
        if sha(target) != sha(binary):
            raise RuntimeError(binary.name)
    with tempfile.TemporaryDirectory() as tmp:
        env = settings(Path(tmp))
        env.update(
            PROBRAW_NATIVE_CLI=str(package / cli.name),
            PROBRAW_NATIVE_GUI=str(package / gui.name),
            PROBRAW_NATIVE_ONLY="1",
        )
        if os.name == "nt":
            for key in ("QT_PLUGIN_PATH", "QT_QPA_PLATFORM_PLUGIN_PATH"):
                env.pop(key, None)
            env["PATH"] = os.pathsep.join(
                p
                for p in env["PATH"].split(os.pathsep)
                if p and "\\qt\\" not in p.lower()
            )
        for script, argv in [
            ("fixtures/check_native.py", [package / cli.name]),
            ("desktop/tests/verify.py", ["--balance"]),
            ("desktop/tests/sessions.py", []),
            ("desktop/tests/inspector.py", []),
        ]:
            subprocess.run(
                [sys.executable, RUST / script, *argv],
                cwd=ROOT,
                env=env,
                check=True,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
    release_hashes(package)
    print("Comprobados", check_manifest(package), "archivos")
    print(package)


if __name__ == "__main__":
    assemble(Path(sys.argv[1]).resolve(strict=True))
