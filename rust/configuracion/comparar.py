"""Differential test of the non-modal settings dialog. Requires the disposable probe."""

import hashlib
import json
import os
import secrets
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from PIL import Image, ImageChops

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
ROOT = RUST.parent
WIN = os.name == "nt"
PROBE = (
    RUST
    / "target/functional-desktop/release"
    / ("probraw-desktop.exe" if WIN else "probraw-desktop")
)
PAGES = ["general", "signature", "monitor", "manual", "system"]


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def read(p):
    return json.loads(p.read_bytes())


def diff(a, b):
    with Image.open(a) as ai, Image.open(b) as bi:
        sizes = [list(i.size) for i in [ai, bi]]
        r, g, bp = ImageChops.difference(ai.convert("RGB"), bi.convert("RGB")).split()
        peak = ImageChops.lighter(r, ImageChops.lighter(g, bp))
        return {
            "python": digest(a),
            "rust": digest(b),
            "size": sizes,
            "pixels": sum(peak.histogram()[1:]),
            "bounds": peak.getbbox(),
        }


def inspect_identity(home, secret):
    root = home / ".probraw/proof"
    path = root / "probraw-proof-private.pem"
    private = path.read_bytes()
    encrypted = private.startswith(b"-----BEGIN ENCRYPTED PRIVATE KEY-----")
    key = serialization.load_pem_private_key(
        private, password=secret.encode() if encrypted else None
    )
    assert isinstance(key, Ed25519PrivateKey)
    pub = serialization.load_pem_public_key(
        (root / "probraw-proof-public.pem").read_bytes()
    )
    pub.verify(key.sign(b"ProbRAW test"), b"ProbRAW test")
    protected = False
    if encrypted:
        try:
            serialization.load_pem_private_key(private, password=b"invalid")
        except ValueError:
            protected = True
    if not WIN:
        assert path.stat().st_mode & 0o077 == 0
    return {"encrypted": encrypted, "wrong_password_rejected": protected, "pair": True}


def launch(side, work, out, again, secret):
    user = work / "home"
    home = user / ".probraw"
    settings = work / "settings"
    cache = (
        user / "Library/Caches"
        if sys.platform == "darwin" and side == "python"
        else home
    ) / "ProbRAW"
    if not again:
        home.mkdir(parents=True)
        (home / ".qa-private").touch()
        for name, ext in [
            ("previews", "npy"),
            ("raw-demosaic/demosaic", "npy"),
            ("thumbnails", "png"),
            ("mtf-roi", "npz"),
        ]:
            bucket = cache / name / "ab"
            bucket.mkdir(parents=True)
            (bucket / ("ab" * 32 + "." + ext)).write_bytes(b"test")
        settings.joinpath("ProbRAW").mkdir(parents=True)
        ini = settings / "ProbRAW/ProbRAW.ini"
        ini.write_bytes(
            b"[app]\nlanguage=en\n[proof]\nsigner_name=Firma previa\n[c2pa]\nalg=ps384\n[ensayo]\nconservar=yes\n"
        )
        argyll = Path(shutil.which("colprof")).resolve().parents[1]
        path = next(
            p
            for p in (
                argyll / "ref/ProPhoto.icm",
                argyll / "share/color/argyll/ref/ProPhoto.icm",
            )
            if p.is_file()
        )
        shutil.copyfile(path, work / "Perfil de prueba.icc")
    env = {
        k: v
        for k, v in os.environ.items()
        if not k.startswith(
            ("PROBRAW_", "NEXORAW_", "QT_", "RUST_ANYTHING_", "LD_", "PYTHON", "ICC_")
        )
    }
    env.update(
        PROBRAW_SETTINGS_DIR=str(settings),
        PROBRAW_HOME=home.as_posix(),
        USERPROFILE=user.as_posix(),
        HOME=user.as_posix(),
        LOCALAPPDATA=str(home),
        XDG_CACHE_HOME=str(home),
        XDG_CONFIG_HOME=str(work / "xdg"),
        QT_QPA_PLATFORM="offscreen",
        QT_SCALE_FACTOR="1",
        PROBRAW_PERFORMANCE_CONFIG=str(work / "performance.json"),
        PROBRAW_QA_SECRET=secret,
        PYTHONPATH=str(ROOT / "src"),
        PYTHONDONTWRITEBYTECODE="1",
        PYTHONUTF8="1",
        ICC_DETERMINISTIC="1",
        ICC_ENABLE_ROTATION="0",
        OPENBLAS_NUM_THREADS="1",
    )
    if again:
        env["PROBRAW_QA_AGAIN"] = "1"
    if side == "python":
        cmd = [sys.executable, HERE / "referencia.py", out]
    else:
        cli = Path(os.environ["PROBRAW_NATIVE_CLI"]).resolve(strict=True)
        env.update(PROBRAW_NATIVE_CLI=str(cli), PROBRAW_NATIVE_ONLY="1")
        if WIN:
            env.update(
                QT_PLUGIN_PATH=str(cli.parent),
                QT_QPA_PLATFORM_PLUGIN_PATH=str(cli.parent / "platforms"),
            )
        else:
            env.update(
                LD_LIBRARY_PATH=str(cli.parent / "qt/lib"),
                QT_PLUGIN_PATH=str(cli.parent / "qt/plugins"),
                QT_QPA_PLATFORM_PLUGIN_PATH=str(cli.parent / "qt/plugins/platforms"),
            )
        cmd = [PROBE, "--check-layout-offscreen", user, "1440x900", out]
    p = subprocess.run(
        cmd,
        cwd=work,
        env=env,
        capture_output=True,
        timeout=140,
        check=False,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    if p.returncode:
        raise RuntimeError(
            (
                side,
                p.returncode,
                p.stderr[-800:].decode("utf8", "replace").replace(secret, "<omitted>"),
            )
        )
    raw = (settings / "ProbRAW/ProbRAW.ini").read_bytes()
    for file in settings.rglob("*.ini"):
        b = file.read_bytes()
        assert secret.encode() not in b and secret.encode("utf-16le") not in b
    assert b"conservar=yes" in raw
    assert not any(
        (cache / n).exists() for n in ("thumbnails", "previews", "raw-demosaic")
    )
    assert (cache / "mtf-roi/ab" / ("ab" * 32 + ".npz")).read_bytes() == b"test"
    return {
        "public_settings": all(
            k in raw
            for k in (
                b"signer_name=",
                b"public_key_path=",
                b"timestamp_url=",
                b"manual_override_enabled=true",
                b"max_side=0",
            )
        ),
        **inspect_identity(user, secret),
    }


def compare(out):
    out.mkdir(parents=True)
    report = {
        "probe": digest(PROBE),
        "cli": digest(Path(os.environ["PROBRAW_NATIVE_CLI"])),
        "checks": {},
    }
    with tempfile.TemporaryDirectory(prefix="ProbRAW settings ") as tmp:
        for side in ("python", "rust"):
            work = Path(tmp) / side
            secret = secrets.token_urlsafe(34)
            before = launch(side, work, out, False, secret)
            after = launch(side, work, out, True, secret)
            assert before == after
            data = read(out / (side + ".json"))
            user_pem = work / "home/.probraw/proof/probraw-proof-public.pem"
            public = serialization.load_pem_public_key(user_pem.read_bytes())
            der = public.public_bytes(
                serialization.Encoding.DER,
                serialization.PublicFormat.SubjectPublicKeyInfo,
            )
            data["fingerprint_match"] = (
                data.pop("fingerprint") == hashlib.sha256(der).hexdigest()
            )
            assert (
                data["fingerprint_match"]
                and data["stable_pair"]
                and data["cancel_cache"]
            )
            for key in PAGES:
                data[key + "_controls"].sort()
            data["reopen"] = read(out / (side + "-reopen.json"))
            data["identity"] = after
            report["checks"][side] = data
    a, b = report["checks"].values()
    report["differences"] = [
        k for k in sorted(a.keys() | b.keys()) if a.get(k) != b.get(k)
    ]
    report["screens"] = {
        name: diff(out / ("python-" + name + ".png"), out / ("rust-" + name + ".png"))
        for name in PAGES
    }
    (out / "report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print("Fields", report["differences"], "identity", b["identity"], flush=True)
    for name, r in report["screens"].items():
        print(name, r["pixels"], r["bounds"], flush=True)
    return int(
        bool(report["differences"])
        or any(
            row["pixels"] or row["size"][0] != row["size"][1]
            for row in report["screens"].values()
        )
    )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O")
    raise SystemExit(compare(Path(sys.argv[1]).resolve()))
