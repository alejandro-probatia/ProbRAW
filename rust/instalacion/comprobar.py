"""Verify the sealed Ubuntu installation trial, optionally against a local DEB."""

import argparse
import hashlib
import io
import json
import tarfile
from pathlib import Path

from PIL import Image, ImageChops

HERE = Path(__file__).resolve().parent
METRICS = HERE.parent / "monitor/results/linux"


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def payload(package):
    # Only reached after verifying the release digest. Read without extraction.
    files = {}
    with package.open("rb") as f:
        assert f.read(8) == b"!<arch>\n"
        while h := f.read(60):
            assert h[58:] == b"\x60\n"
            size = int(h[48:58])
            name = h[:16].decode("ascii").strip().rstrip("/")
            if name != "data.tar.xz":
                f.seek(size + size % 2, 1)
                continue
            with tarfile.open(fileobj=io.BytesIO(f.read(size)), mode="r:xz") as archive:
                aliases = {}
                for item in archive:
                    key = item.name.removeprefix(".")
                    if item.issym():
                        assert key in ("/usr/bin/probraw", "/usr/bin/probraw-ui")
                        assert item.linkname == "../../opt/probraw/" + Path(key).name
                        aliases[key] = item.linkname[5:]
                    elif item.isfile():
                        assert key not in files
                        files[key] = hashlib.file_digest(
                            archive.extractfile(item), "sha256"
                        ).hexdigest()
                    else:
                        assert item.isdir()
                files.update({k: files[v] for k, v in aliases.items()})
            break
    return files


def keyboard(folder, keys):
    assert keys["size"] == [1440, 900] and keys["scale"] == 1 and keys["dpi"] == 96
    assert keys["rust"] == keys["python"]
    assert set(keys["screens"]) == set(keys["rust"]) == {"sesion", "ajustar", "cola"}
    hashes = set()
    for name, pair in keys["screens"].items():
        row = keys["rust"][name]
        assert row["dialog"] == [535, 355, 350, 110] and row["title"] == "Info"
        imgs = []
        for side in ("python", "rust"):
            path = folder / "teclado" / (side + "-" + name + ".png")
            assert digest(path) == pair[side] == row["png"]
            hashes.add(row["png"])
            with Image.open(path) as im:
                assert im.format == "PNG" and list(im.size) == keys["size"]
                imgs.append(im.convert("RGB"))
        diff = ImageChops.difference(*imgs)
        assert not pair["pixels"] and pair["bounds"] is None and diff.getbbox() is None
    assert len(hashes) == 3


def verify(folder, package):
    data = json.loads((folder / "result.json").read_bytes())
    ref = json.loads((METRICS / "packages.json").read_bytes())["deb"]
    assert data["package"] == ref["sha256"]
    assert data["exercise"] == ref["run"]
    assert data["keyboard"]["desktop"] == ref["run"]["desktop"]
    assert data["installed"]["query"] == "install ok installed 0.4.4~rust1 amd64"
    inventory = data["installed"]["files"]
    assert len(inventory) == 223
    tree = {
        name.removeprefix("/opt/probraw/"): v
        for name, v in inventory.items()
        if name.startswith("/opt/probraw/")
    }
    assert (
        tree.pop("SHA256SUMS")
        == ref["run"]["manifest"]
        == digest(METRICS / "payload.sha256")
    )
    manifest = (METRICS / "payload.sha256").read_text(encoding="utf-8").splitlines()
    assert tree == {line[66:]: line[:64] for line in manifest}
    assert inventory["/usr/bin/probraw"] == tree["probraw"] == ref["run"]["cli"]
    assert (
        inventory["/usr/bin/probraw-ui"] == tree["probraw-ui"] == ref["run"]["desktop"]
    )
    assert (
        len(data["installed"]["icons"]) == 8
        and "/usr/share/applications/probraw.desktop" in inventory
    )
    if package:
        assert digest(package) == data["package"]
        assert payload(package) == inventory
    before = data["user_before"]
    assert before == {
        "Carta.tiff": digest(
            HERE.parents[1] / "testdata/charts/synthetic_colorchecker.tiff"
        ),
        "ProbRAW.conf": hashlib.sha256(b"[General]\nidioma=es\n").hexdigest(),
    }
    assert data["user_after"] == {
        **before,
        "resultado.tiff": ref["run"]["editor"]["resultado.tiff"],
    }
    steps = ["--install", "--install", "--remove", "--install", "--purge"]
    for i, (op, row) in enumerate(zip(steps, data["actions"], strict=True)):
        assert row["operation"] == op and row["exit"] == 0 and not row["stderr"]
        action = "Setting up probraw" if op == "--install" else "Removing probraw"
        assert any(line.startswith(action) for line in row["log"])
        assert row["user"] == (data["user_after"] if i else before)
    assert data["absent_after_purge"]
    keyboard(folder, data["keyboard"])
    print(
        "Cinco operaciones de dpkg. Se conservan el original, la configuración y el TIFF. Tres pares RGB idénticos."
    )
    if package:
        print("El DEB y los 223 archivos y enlaces instalados coinciden.")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar Python sin -O")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--deb", type=Path)
    parser.add_argument("--results", type=Path)
    args = parser.parse_args()
    if not args.results:
        for line in (HERE / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
            sha, name = line.split("  ", 1)
            assert digest(HERE / name) == sha, name
    verify(args.results or HERE / "evidencia", args.deb)
    if not args.results:
        verify(HERE / "repeticion", args.deb)
        a, b = [
            json.loads((HERE / f / "result.json").read_bytes())
            for f in ("evidencia", "repeticion")
        ]
        assert a.pop("keyboard") != b.pop("keyboard")
        assert a == b
