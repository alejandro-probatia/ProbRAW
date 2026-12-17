"""Install the sealed Jammy DEB only inside a disposable, offline user namespace."""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
QA = ROOT / "rust"
METRICS = QA / "monitor/results/linux/packages.json"
PAYLOAD = Path("/opt/probraw")
PROGRAMS = Path("/usr/bin")
PROGS = ("probraw", "probraw-ui")
STATUS = Path("/var/lib/dpkg/status")
DESKTOP = Path("/usr/share/applications/probraw.desktop")
MOUNTS = (
    "/usr/bin",
    "/usr/share/applications",
    "/usr/share/pixmaps",
    "/usr/share/icons/hicolor",
)
BASE = ("/tmp", "/var", "/root", "/run", "/usr/share/doc", *MOUNTS)
SAMPLE = Path("testdata/charts/synthetic_colorchecker.tiff")
RECIPE = Path("testdata/recipes/scientific_recipe.yml")


def require(ok, msg):
    if not ok:
        raise RuntimeError(msg)


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def save(path, data):
    with path.open("x", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")


def expected():
    return read(METRICS)["deb"]


def run(cmd, *, quiet=False):
    proc = subprocess.run(cmd, capture_output=True, check=False, timeout=220)
    if proc.returncode:
        raise RuntimeError(
            (cmd, proc.returncode, proc.stdout[-600:], proc.stderr[-850:])
        )
    if quiet:
        require(not proc.stderr, (cmd, proc.stderr[-512:]))
    return proc.stdout


def initialize():
    # A direct invocation with privileges on the host or a missing disposable
    # mount must never allow dpkg to modify the host.
    ids = Path("/proc/self/uid_map").read_text().split()
    require(
        len(ids) == 3
        and ids[0] == "0"
        and int(ids[1]) > 0
        and ids[2] == "1"
        and os.getuid() == 0,
        "Falta el espacio de usuario privado",
    )
    mounts = {
        p[1]: p[2:4]
        for p in (
            line.split() for line in Path("/proc/self/mounts").read_text().splitlines()
        )
    }
    require(
        "/opt" not in mounts, "Se requiere un directorio ordinario en la raíz privada"
    )
    for path in ("/", *BASE):
        require(mounts[path][0] == "tmpfs" and "rw" in mounts[path][1].split(","), path)
    for path in ("/usr", "/paquete.deb", "/base/dpkg"):
        require("ro" in mounts[path][1].split(","), path)
    require(
        not any(
            k in os.environ
            for k in (
                "DISPLAY",
                "DBUS_SESSION_BUS_ADDRESS",
                "WAYLAND_DISPLAY",
                "XAUTHORITY",
            )
        ),
        "Pantalla del anfitrión",
    )
    require(sha(Path("/paquete.deb")) == expected()["sha256"], "Paquete desconocido")
    for path in MOUNTS:
        shutil.copytree(
            "/base" + path,
            path,
            symlinks=True,
            dirs_exist_ok=True,
            copy_function=shutil.copy,
        )
    db = STATUS.parent
    db.mkdir(parents=True)
    for folder in ("updates", "parts"):
        (db / folder).mkdir()
    for folder in ("info", "triggers"):
        shutil.copytree(
            Path("/base/dpkg") / folder,
            db / folder,
            ignore=shutil.ignore_patterns("Lock"),
            symlinks=True,
            copy_function=shutil.copy,
        )
    for file in ("status", "available", "diversions", "statoverride"):
        shutil.copyfile(Path("/base/dpkg") / file, db / file)
    Path("/var/log").mkdir()
    Path("/tmp").chmod(0o1777)
    audit = run(["dpkg", "--audit"])
    require(not audit, ("Base inicial de dpkg inconsistente", audit[:230]))
    return sha(STATUS)


def absent():
    status = subprocess.run(
        ["dpkg-query", "-s", "probraw"],
        capture_output=True,
        check=False,
        env={**os.environ, "LC_ALL": "C"},
    )
    require(
        status.returncode == 1 and b"is not installed" in status.stderr,
        "ProbRAW presente en dpkg",
    )
    require(not PAYLOAD.exists() and not DESKTOP.exists(), "Archivos encontrados")
    for name in PROGS:
        require(not os.path.lexists(PROGRAMS / name), "Lanzador existente")


def probe_installed():
    sys.path.insert(0, str(QA / "distribucion"))
    from probar import run as exercise

    home = Path("/root/pruebas")
    home.mkdir()
    # The reference looks for xicclu on PATH. The application subprocess
    # gets the much smaller PATH set by distribucion/probar.py.
    os.environ["PATH"] += os.pathsep + str(PAYLOAD / "tools/argyll/bin")
    result = exercise(PAYLOAD, PROGRAMS, home)
    ref = expected()["run"]
    require(
        result == ref,
        (
            "Diferencias con el DEB extraído",
            [k for k in result if result[k] != ref.get(k)],
        ),
    )
    run(
        [
            sys.executable,
            QA / "aplicar/teclado.py",
            PROGRAMS / "probraw-ui",
            "/salida/teclado",
        ]
    )
    keys = read(Path("/salida/teclado/teclado.json"))
    require(keys["desktop"] == result["desktop"], "Binario distinto")
    require(not any(p["pixels"] for p in keys["screens"].values()), "Cambio de aspecto")
    return result, keys


def installed():
    info = run(
        ["dpkg-query", "-W", "-f=${Status} ${Version} ${Architecture}", "probraw"]
    ).decode()
    require(info == "install ok installed 0.4.4~rust1 amd64", info)
    files = run(["dpkg-query", "-L", "probraw"]).decode().splitlines()
    names = [name for name in files if Path(name).is_file() or Path(name).is_symlink()]
    require(all(Path(name).exists() for name in files), "Archivo de paquete ausente")
    require(not run(["dpkg", "--verify", "probraw"]), "Fallo de dpkg --verify")
    for prog in PROGS:
        link = PROGRAMS / prog
        require(
            Path(shutil.which(prog)) == link
            and link.is_symlink()
            and link.resolve(strict=True) == PAYLOAD / prog,
            prog,
        )
    shortcuts = DESKTOP.read_text().splitlines()
    require(
        all(
            item in shortcuts
            for item in ["Exec=probraw-ui", "Icon=probraw", "Terminal=false"]
        ),
        "Lanzador de escritorio incorrecto",
    )
    icons = [name for name in names if name.startswith("/usr/share/icons/")]
    require(
        len(icons) >= 6 and all(Path(name).stat().st_size > 0 for name in icons),
        "Iconos",
    )
    return {
        "query": info,
        "icons": icons,
        "files": {name: sha(Path(name)) for name in sorted(names)},
    }


def inner():
    before = initialize()
    absent()
    photo = Path("/root/Fotografías/Carta.tiff")
    photo.parent.mkdir()
    shutil.copyfile(ROOT / SAMPLE, photo)
    settings = Path("/root/.config/ProbRAW/ProbRAW.conf")
    settings.parent.mkdir(parents=True)
    settings.write_text("[General]\nidioma=es\n", encoding="utf-8")
    doc_before = {f.name: sha(f) for f in (photo, settings)}
    actions = []
    output = Path("/root/pruebas/editor/resultado.tiff")

    def documents():
        files = {f.name: sha(f) for f in (photo, settings)}
        require(files == doc_before, "Cambio de la configuración o el original")
        if actions:
            files[output.name] = sha(output)
            require(
                files[output.name] == expected()["run"]["editor"][output.name],
                "Cambió el TIFF revelado",
            )
        return files

    def dpkg(op, subject):
        out = run(["dpkg", op, subject], quiet=True).decode().splitlines()
        actions.append(
            {"operation": op, "log": out, "user": documents(), "exit": 0, "stderr": ""}
        )
        require(not run(["dpkg", "--audit"]), "Estado de paquetes incoherente")

    dpkg("--install", "/paquete.deb")
    first = installed()
    test, keys = probe_installed()
    require(installed() == first, "La prueba modificó la instalación")
    dpkg("--install", "/paquete.deb")
    require(installed() == first, "La reinstalación cambió el contenido")
    require(
        run(["probraw", "--version"]).strip() == b"probraw 0.4.4",
        "Versión tras reinstalar",
    )
    dpkg("--remove", "probraw")
    require(all(not os.path.lexists(name) for name in first["files"]), "Restos")
    require(
        not PAYLOAD.exists() and not Path("/usr/share/doc/probraw").exists(),
        "Carpeta de programa sin retirar",
    )
    # With no conffiles dpkg can forget a package directly during --remove.
    absent()
    dpkg("--install", "/paquete.deb")
    require(installed() == first, "Contenido distinto tras quitar e instalar")
    dpkg("--purge", "probraw")
    absent()
    require(not Path("/usr/share/doc/probraw").exists(), "Restos de documentación")
    require(
        all(not os.path.lexists(name) for name in first["files"]), "Restos tras purgar"
    )
    doc_after = documents()
    save(
        Path("/salida/result.json"),
        {
            "package": expected()["sha256"],
            "dpkg": run(["dpkg", "--version"]).decode().splitlines()[0],
            "status_input": before,
            "actions": actions,
            "installed": first,
            "exercise": test,
            "keyboard": keys,
            "absent_after_purge": True,
            "user_before": doc_before,
            "user_after": doc_after,
        },
    )


def outer(package, out):
    require(
        sys.platform == "linux" and os.getuid() != 0,
        "Ejecutar como usuario normal de Linux",
    )
    require(sha(package) == expected()["sha256"], "El DEB no es el de la prueba")
    require(not out.exists(), "Use una carpeta nueva")
    absent()
    before = sha(STATUS)
    with tempfile.TemporaryDirectory(prefix="probraw-deb-") as scratch:
        tmp = Path(scratch)
        report = tmp / "resultados"
        report.mkdir()
        (tmp / "passwd").write_text("root:x:0:0:root:/root:/bin/sh\n")
        import grp

        overrides = STATUS.with_name("statoverride").read_text().splitlines()
        groups = {
            "root",
            *(r.split()[1] for r in overrides if not r.split()[1].startswith("#")),
        }
        (tmp / "group").write_text(
            "".join(f"{n}:x:{grp.getgrnam(n).gr_gid}:\n" for n in sorted(groups))
        )
        cmd = [
            "bwrap",
            "--unshare-all",
            "--unshare-user",
            "--uid",
            "0",
            "--gid",
            "0",
            "--new-session",
            "--die-with-parent",
            "--proc",
            "/proc",
            "--dev",
            "/dev",
            "--ro-bind",
            "/usr",
            "/usr",
            "--bind",
            report,
            "/salida",
            "--ro-bind",
            package,
            "/paquete.deb",
            "--ro-bind",
            "/var/lib/dpkg",
            "/base/dpkg",
        ]
        for path in MOUNTS:
            cmd += ["--ro-bind", path, "/base" + path]
        for path in BASE:
            cmd += ["--tmpfs", path]
        for f in ("bin", "lib", "lib64", "sbin"):
            cmd += ["--symlink", "usr/" + f, "/" + f]
        for f in ("passwd", "group"):
            cmd += ["--ro-bind", tmp / f, "/etc/" + f]
        for path in (
            "/etc/alternatives",
            "/etc/fonts",
            "/etc/perl",
            "/etc/ld.so.cache",
            "/etc/os-release",
            "/etc/localtime",
            "/etc/dpkg",
            "/etc/ld.so.conf",
            "/etc/ld.so.conf.d",
            "/etc/ssl/certs",
            "/etc/X11/xkb",
        ):
            cmd += ["--ro-bind-try", path, path]
        for path in sorted({sys.base_prefix, sys.prefix}):
            if not Path(path).is_relative_to("/usr"):
                require(
                    Path(path).is_absolute() and Path(path) / "bin" != Path("/bin"),
                    "Entorno inválido",
                )
                cmd += ["--ro-bind", path, path]
        # uv may use a stable interpreter name that links to a versioned prefix.
        python = Path(sys.executable)
        if python.is_symlink() and python.readlink().is_absolute():
            alias = python.readlink().parent.parent
            if (
                alias.is_symlink()
                and alias.resolve() == Path(sys.base_prefix)
                and not alias.is_relative_to("/usr")
            ):
                cmd += ["--symlink", sys.base_prefix, alias]
        for path in (
            SAMPLE,
            RECIPE,
            "src/probraw",
            "rust/app/Cargo.toml",
            "rust/instalacion/debian.py",
            "rust/distribucion",
            "rust/aplicar",
            "rust/plataformas",
            "rust/monitor/results/linux/packages.json",
        ):
            cmd += ["--ro-bind", ROOT / path, Path("/qa") / path]
        cmd += [
            "--chdir",
            "/qa",
            sys.executable,
            "/qa/rust/instalacion/debian.py",
            "--inside",
        ]
        env = {
            "PATH": "/usr/bin:/usr/sbin:/bin:/sbin",
            "HOME": "/root",
            "LANG": "C.UTF-8",
            "PYTHONPATH": "/qa/src",
            "PYTHONDONTWRITEBYTECODE": "1",
            "QT_QPA_PLATFORM": "offscreen",
            "OPENBLAS_NUM_THREADS": "1",
            "PROBRAW_NATIVE_ONLY": "1",
        }
        proc = subprocess.run(cmd, env=env, check=False, timeout=440)
        require(sha(STATUS) == before, "Cambio en dpkg del anfitrión")
        absent()
        require(proc.returncode == 0, ("Prueba aislada", proc.returncode))
        data = read(report / "result.json")
        require(data["status_input"] == before, "Estado de partida diferente")
        print(
            data["installed"]["query"],
            len(data["installed"]["files"]),
            "archivos y enlaces",
        )
        print([a["operation"] for a in data["actions"]])
        print("Sin cambios en el estado de dpkg del anfitrión")
        shutil.copytree(report, out, symlinks=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inside", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("deb", type=Path, nargs="?")
    parser.add_argument("out", type=Path, nargs="?")
    args = parser.parse_args()
    if args.inside:
        inner()
    elif args.deb and args.out:
        outer(args.deb.resolve(strict=True), args.out)
    else:
        parser.error("Se necesita el DEB y el directorio de resultados")
