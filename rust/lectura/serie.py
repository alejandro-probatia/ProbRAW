"""Differential RGB and decoder diagnostics for synthetic JPEG inputs."""

import argparse
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import warnings
from collections import Counter
from pathlib import Path

import numpy as np
from PIL import Image, features

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from probraw.core.utils import read_image

PROBE = (
    ROOT
    / "rust/chart-rs/target/release/examples"
    / ("raster_series.exe" if os.name == "nt" else "raster_series")
)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def images():
    y, x = np.indices((73, 113), dtype=np.int32)
    color = Image.fromarray(
        np.stack(
            [(5 * x + y * 3) % 256, (x * x + y * 5) % 256, (9 * x + y * y) % 256],
            axis=2,
        ).astype("uint8")
    )
    for name, mode, options in [
        ("rgb", "RGB", {"subsampling": 2}),
        ("progressive", "RGB", {"progressive": True, "subsampling": 1}),
        ("gray", "L", {}),
        ("cmyk", "CMYK", {}),
        ("restart", "RGB", {"restart_marker_blocks": 3}),
        ("full", "RGB", {"subsampling": 0}),
    ]:
        buffer = io.BytesIO()
        color.convert(mode).save(buffer, format="JPEG", quality=89, **options)
        yield name, buffer.getvalue()


def variants():
    for name, data in images():
        pos = data.index(b"\xff\xda")
        begin = pos + 2 + int.from_bytes(data[pos + 2 : pos + 4], "big")
        yield name + "-ok", data
        yield name + "-extra", data + b"\ntrailing bytes\n"
        yield name + "-padding", data[:2] + b"\xff\xff" + data[2:]
        yield name + "-comment", data[:2] + b"\xff\xfe\x00\x09ProbRAW" + data[2:]
        yield name + "-junk", data[:2] + b"abc" + data[2:]
        yield (
            name + "-premature",
            data[: begin + (len(data) - begin) // 2] + b"\xff\xd9",
        )
        yield name + "-empty_scan", data[:begin] + b"\xff\xd9"
        for i in [
            0,
            1,
            2,
            3,
            4,
            5,
            6,
            7,
            8,
            11,
            15,
            19,
            20,
            21,
            24,
            44,
            72,
            118,
            168,
            250,
            300,
            450,
            567,
            pos - 1,
            pos,
            pos + 1,
            begin - 3,
            begin - 1,
        ]:
            if 0 <= i < begin:
                yield f"{name}-header-{i}", data[:i]
        offsets = {0, 1, 2, 3, 6, 7, 8, 14, 32, 63, 64, 99, 128, 255, 512}
        offsets.update((len(data) - begin) * i // 16 for i in range(1, 16))
        offsets.update(len(data) - begin - i for i in range(1, 19))
        for i in sorted(offsets):
            if begin + i < len(data):
                yield f"{name}-scan-{i}", data[: begin + i]
        for i in [
            begin + 1,
            begin + 80,
            begin + (len(data) - begin) // 2,
            len(data) - 12,
        ]:
            yield (
                f"{name}-altered-{i}",
                data[:i] + bytes([data[i] ^ 0x2A]) + data[i + 1 :],
            )


def reference(path):
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        try:
            a = read_image(path)
            trace = {
                "shape": list(a.shape),
                "sha256": digest(a.astype("<f4").tobytes()),
            }
        except (OSError, ValueError, SyntaxError) as e:
            trace = {"error": str(e)}
        return trace, [
            str(m.message) for m in caught if m.category is not ResourceWarning
        ]


def native_env(base):
    env = {
        k: v
        for k, v in os.environ.items()
        if not k.startswith(
            ("PYTHON", "PROBRAW_", "NEXORAW_", "RUST_ANYTHING_", "QT_", "LD_")
        )
    }
    env["PATH"] = os.pathsep.join(
        p
        for p in env["PATH"].split(os.pathsep)
        if p and not any(shutil.which(x, path=p) for x in ("python", "python3"))
    )
    assert not any(shutil.which(x, path=env["PATH"]) for x in ("python", "python3"))
    env.update(
        PROBRAW_NATIVE_ONLY="1",
        PROBRAW_HOME=str(base / "private"),
        PROBRAW_SETTINGS_DIR=str(base / "settings"),
    )
    return env


def extended():
    # Cover every byte through the first scan, independently of the shorter
    # series. Repeat with files larger than the reference's streaming chunk.
    for name, body in images():
        pos = body.index(b"\xff\xda")
        start = pos + 2 + int.from_bytes(body[pos + 2 : pos + 4], "big")
        for i in range(start + 3):
            yield f"{name}-prefix-{i}", body[:i]
    rng = np.random.default_rng(108065)
    base = Image.fromarray(rng.integers(0, 256, (321, 521, 3), dtype=np.uint8))
    for name, options in [
        ("sequential", {"subsampling": 2}),
        ("multi", {"progressive": True}),
        ("restart", {"restart_marker_rows": 2}),
        ("single", {"subsampling": 0}),
    ]:
        buf = io.BytesIO()
        base.save(buf, format="JPEG", quality=95, **options)
        body = buf.getvalue()
        assert len(body) > 131072
        yield name + "-whole", body
        for offset in (65536, 131072, len(body) - 7):
            for delta in [-5, -2, -1, 0, 1, 2, 4, 5]:
                yield f"{name}-chunk-{offset + delta}", body[: offset + delta]
        # A long application segment crossing the first read boundary.
        tagged = body[:2] + b"\xff\xfe\xff\xff" + b"A" * 65533 + body[2:]
        yield name + "-tagged", tagged
        yield name + "-short_tag", tagged[:65538]
        for i in (0, 1, 19, 3071):
            yield f"{name}-tagged-scan-{i}", tagged[: 131072 + i]


def run(out, more=False):
    data = {
        "probe": digest(PROBE.read_bytes()),
        "pillow": Image.__version__,
        "libjpeg_turbo": features.version_feature("libjpeg_turbo"),
        "tests": {},
    }
    with tempfile.TemporaryDirectory(prefix="ProbRAW lectura ") as temporary:
        root = Path(temporary)
        prev = Path.cwd()
        try:
            os.chdir(root)
            for key, body in extended() if more else variants():
                path = Path(key + " ñ.JPG")
                path.write_bytes(body)
                item, notes = reference(path)
                data["tests"][str(path)] = {
                    "bytes": len(body),
                    "input": digest(body),
                    "python": item,
                    "warnings": notes,
                }
            process = subprocess.run(
                [PROBE],
                env=native_env(root),
                input=json.dumps(list(data["tests"])).encode(),
                capture_output=True,
                check=True,
                timeout=150,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            assert process.returncode == 0 and not process.stderr, (
                process.returncode,
                process.stderr[:510],
            )
            for (file, row), line in zip(
                data["tests"].items(), process.stdout.splitlines(), strict=True
            ):
                field = json.loads(line)
                rgb = Path(file).with_suffix(".rgb")
                if isinstance(field, str):
                    assert not rgb.exists()
                    row["rust"] = {"error": field}
                else:
                    row["rust"] = {"shape": field, "sha256": digest(rgb.read_bytes())}
                assert row["input"] == digest(Path(file).read_bytes())
        finally:
            os.chdir(prev)
    rows = list(data["tests"].values())
    different = [row for row in rows if row["rust"] != row["python"]]
    data["different"] = len(different)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("x", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")
    print(
        "Total",
        len(rows),
        "decoded",
        sum("shape" in row["python"] for row in rows),
        "different",
        len(different),
    )

    def code(item):
        e = item.get("error", "RGB")
        return e.split(" file ")[0] if " file " in e else e.split(" (")[0]

    for key, count in Counter(
        (code(v["python"]), code(v["rust"])) for v in different
    ).most_common(10):
        print(count, key)
    return int(bool(different))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O")
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("out", type=Path)
    args.add_argument("--extended", action="store_true")
    options = args.parse_args()
    raise SystemExit(run(options.out.resolve(), options.extended))
