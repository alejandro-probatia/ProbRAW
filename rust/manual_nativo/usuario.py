"""Test two trusted, locally built DEBs as a different, unprivileged Linux user."""

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

SAMPLE = "synthetic_colorchecker.tiff"
RECIPE = "scientific_recipe.yml"


def sha(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def prepare(previous, current, control):
    if os.getuid() == 0:
        raise SystemExit("Ejecutar como usuario de desarrollo")
    control.mkdir()
    with tempfile.TemporaryDirectory(prefix="probraw-deb-", dir="/tmp") as temporary:
        root = Path(temporary)
        project = Path(__file__).resolve().parents[2]
        for path in [
            project / "testdata/charts" / SAMPLE,
            project / "testdata/recipes" / RECIPE,
            Path(__file__),
        ]:
            file = Path(shutil.copyfile(path, root / path.name))
            file.chmod(0o644)
        inventory = {}
        for name, deb in (("previous", previous), ("current", current)):
            # Extract the original modes even under a private build umask.
            subprocess.run(
                ["dpkg-deb", "--extract", deb, root / name], check=True, umask=0o022
            )
            inventory[name] = sha(deb)
        (root / "deb.json").write_text(json.dumps(inventory), encoding="ascii")
        (root / "deb.json").chmod(0o644)
        root.chmod(0o711)
        (control / "ready").write_text(str(root), encoding="ascii")
        print(root, flush=True)
        for _ in range(600):
            if (control / "done").is_file():
                return
            time.sleep(0.5)
        raise SystemExit("Tiempo de espera agotado")


def invoke():
    root = Path.cwd()
    if os.getuid() in (0, root.stat().st_uid):
        raise SystemExit("Se necesita otra cuenta sin privilegios")
    reports = {}
    for name, checksum in json.loads((root / "deb.json").read_bytes()).items():
        assert name in ("previous", "current")
        cmd = [
            "bwrap",
            "--unshare-all",
            "--uid",
            "1200",
            "--gid",
            "1200",
            "--new-session",
            "--die-with-parent",
            "--proc",
            "/proc",
            "--dev",
            "/dev",
            "--tmpfs",
            "/tmp",
            "--ro-bind",
            "/usr",
            "/usr",
            "--symlink",
            "usr/bin",
            "/bin",
            "--symlink",
            "usr/lib",
            "/lib",
            "--symlink",
            "usr/lib64",
            "/lib64",
            "--ro-bind",
            root / name / "opt/probraw",
            "/opt/probraw",
        ]
        for file in (
            "/etc/fonts",
            "/etc/ld.so.cache",
            "/etc/alternatives",
            "/etc/perl",
            "/etc/os-release",
            "/etc/localtime",
        ):
            cmd += ["--ro-bind-try", file, file]
        for file in (SAMPLE, RECIPE, "usuario.py"):
            cmd += ["--ro-bind", root / file, "/input/" + file]
        cmd += [
            "--chdir",
            "/tmp",
            "/usr/bin/python3",
            "-B",
            "/input/usuario.py",
            "--inside",
        ]
        report = subprocess.check_output(
            cmd, env={"PATH": "/usr/bin", "LANG": "C.UTF-8"}, timeout=120
        )
        reports[name] = {"sha256": checksum, **json.loads(report)}
    print(
        json.dumps(
            {"uid": os.getuid(), "owner": root.stat().st_uid, "packages": reports},
            indent=2,
        )
    )


def inside():
    app = Path("/opt/probraw")
    assert (
        os.getuid() == 1200
        and Path.cwd() == Path("/tmp")
        and app.stat().st_uid != os.getuid()
    )
    assert os.statvfs(app).f_flag & os.ST_RDONLY
    work = Path("/tmp/Prueba")
    work.mkdir(mode=0o700)
    tools = work / "bin"
    tools.mkdir()
    (tools / "exiftool").symlink_to("/usr/bin/exiftool")
    env = {
        "LANG": "C.UTF-8",
        "HOME": str(work),
        "PATH": str(tools),
        "PROBRAW_NATIVE_ONLY": "1",
        "PROBRAW_HOME": str(work / ".probraw"),
        "PROBRAW_SETTINGS_DIR": str(work / "settings"),
        "ICC_DETERMINISTIC": "1",
        "OPENBLAS_NUM_THREADS": "1",
        "QT_QPA_PLATFORM": "offscreen",
    }
    source = Path("/input") / SAMPLE
    before = sha(source)
    dest = work / "salida"
    dest.mkdir()
    info = {
        "uid": os.getuid(),
        "owner": app.stat().st_uid,
        "source": before,
        "manifest": sha(app / "SHA256SUMS"),
    }
    for task, name, args in (
        ("version", "probraw", ["--version"]),
        ("tools", "probraw", ["check-tools", "--strict"]),
        (
            "desktop",
            "probraw-ui",
            ["--check-offscreen", source, Path("/input") / RECIPE, dest],
        ),
    ):
        program = app / name
        row = info[task] = {
            "mode": oct(program.stat().st_mode & 0o777),
            "execute": os.access(program, os.X_OK),
        }
        try:
            result = subprocess.run(
                [program, *args],
                env=env,
                cwd=work,
                capture_output=True,
                timeout=50,
                check=False,
            )
        except PermissionError as err:
            row["errno"] = err.errno
            continue
        if result.returncode:
            raise RuntimeError((task, result.returncode, result.stderr[-290:]))
        row["exit"] = result.returncode
        if task == "version":
            row["value"] = result.stdout.decode().strip()
        if task == "tools":
            row["status"] = json.loads(result.stdout)["status"]
    info["editor"] = {p.name: sha(p) for p in dest.iterdir() if p.is_file()}
    assert sha(source) == before
    print(json.dumps(info))


if __name__ == "__main__":
    if not __debug__ or sys.platform != "linux":
        raise SystemExit("Linux sin -O")
    if sys.argv[1:] == ["--inside"]:
        inside()
    elif sys.argv[1:] == ["--invoke"]:
        invoke()
    else:
        prepare(*map(Path, sys.argv[1:]))
