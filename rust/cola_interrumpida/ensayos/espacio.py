"""Prueba local de falta de espacio en un destino efímero de 12 KiB."""

import errno
import json
import os
import subprocess
import sys
from pathlib import Path

import grupos

assert sys.platform == "linux" and __debug__
evidence = {}


def launch(work, root, stage, side, **kw):
    if kw.get("resume"):
        return grupos.observe(work, root, stage, side, **kw)
    assert os.getuid() == 0
    for name in ("user", "mnt"):
        assert Path("/proc/self/ns", name).stat().st_ino != int(
            os.environ["PRUEBA_NS_" + name]
        )
    dest = root / "02_DRV"
    previous = dest / "01-azul.tiff"
    source = previous.read_bytes()
    assert source == b"previous"
    assert dest.resolve() == dest and not dest.is_mount()
    assert root.parent == work and work.name.startswith("qa-cola-")
    assert work.parent == Path("/dev/shm") and dest == work / "Cola/02_DRV"
    assert sorted(dest.iterdir()) == [previous]
    subprocess.run(
        ["mount", "-t", "tmpfs", "-o", "size=12k,nodev,nosuid,noexec", "tmpfs", dest],
        check=True,
    )
    try:
        fs = os.statvfs(dest)
        evidence["bytes"] = fs.f_blocks * fs.f_frsize
        assert dest.is_mount() and evidence["bytes"] == 12288
        previous.write_bytes(source)
        test = dest / "test"
        try:
            test.write_bytes(bytes(32768))
        except OSError as e:
            assert e.errno == errno.ENOSPC
            evidence["errno"] = e.errno
        else:
            raise AssertionError("El volumen debe rechazar un archivo de 32 KiB")
        finally:
            test.unlink(missing_ok=True)
        result = grupos.observe(work, root, stage, side, **kw)
        evidence["remaining"] = sorted(p.name for p in dest.iterdir())
        assert previous.read_bytes() == source
        evidence["previous"] = grupos.probar.test.sha(previous)
        return result
    finally:
        subprocess.run(["umount", dest], check=True)


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit("SALIDA SONDA")
    if os.getuid() != 0:
        env = dict(os.environ)
        for name in ("user", "mnt"):
            env["PRUEBA_NS_" + name] = str(Path("/proc/self/ns", name).stat().st_ino)
        os.execvpe(
            "unshare",
            [
                "unshare",
                "--user",
                "--map-root-user",
                "--mount",
                "--propagation",
                "private",
                "--fork",
                "--kill-child",
                sys.executable,
                *sys.argv,
            ],
            env,
        )
    grupos.probar.create_session = grupos.prepare
    grupos.probar.test.launch = launch
    out, probe = (Path(s).resolve() for s in sys.argv[1:])
    grupos.probar.run(out, probe, True, 2)
    evidence["profiles"] = grupos.seen
    (out / "espacio.json").write_text(
        json.dumps(evidence, ensure_ascii=False, indent=2) + "\n",
        encoding="utf8",
        newline="\n",
    )
    print(evidence)
