"""Compare verified final TIFFs, including visible samples and embedded ICCs."""

import hashlib
import json
import struct
import sys
from pathlib import Path

import numpy as np
import tifffile


def sha(data):
    return hashlib.sha256(data).hexdigest()


def image(path):
    with tifffile.TiffFile(path) as source:
        (page,) = source.pages
        rgb = page.asarray()
        assert rgb.shape == (16, 24, 3) and rgb.dtype == np.uint16
        icc = sha(page.tags[34675].value)
        return rgb, {
            "file": sha(path.read_bytes()),
            "icc": icc,
            "pixels": sha(rgb.tobytes()),
        }


def tags(blob):
    def number(start):
        return int.from_bytes(blob[start : start + 4], "big")

    assert number(0) == len(blob) and blob[36:40] == b"acsp"
    tags = {}
    for i in range(132, 132 + 12 * number(128), 12):
        key = blob[i : i + 4].decode("ascii")
        offset, length = number(i + 4), number(i + 8)
        assert key not in tags and offset + length <= len(blob)
        tags[key] = blob[offset : offset + length]
    return tags


def icc_difference(a, b):
    left, right = tags(a), tags(b)
    assert left.keys() == right.keys()
    different = sorted(k for k in left if left[k] != right[k])
    xyz = {}
    for k in ("wtpt", "bkpt", "rXYZ", "gXYZ", "bXYZ"):
        p, q = left[k], right[k]
        assert p[:4] == q[:4] == b"XYZ " and len(p) == len(q) == 20
        xyz[k] = [
            x - y
            for x, y in zip(
                struct.unpack(">iii", p[8:]), struct.unpack(">iii", q[8:]), strict=True
            )
        ]
    return {
        "different": different,
        "xyz_delta_s15fixed16": xyz,
        "platform": [v[40:44].decode("ascii") for v in (a, b)],
        "size": [len(a), len(b)],
    }


def main(windows, linux, output):
    comparisons = {}
    tables = {
        label: json.loads((path / "reperfilado.json").read_bytes())["cases"]
        for label, path in (("windows", windows), ("linux", linux))
    }
    for name, case in tables["windows"].items():
        if case["actual"]["code"]:
            continue
        values = {}
        blobs = {}
        result = comparisons[name] = {}
        for key, folder in (("windows", windows), ("linux", linux)):
            item = tables[key][name]
            app = item["actual"]
            assert app["code"] == 0
            (path,) = [
                k
                for k, v in app["writes"].items()
                if k.startswith("renders/a")
                and k.endswith(".tiff")
                and v == app["proof"]["tiff"]
            ]
            root = folder / name / "actual"
            samples, data = image(root / path)
            assert data["file"] == app["proof"]["tiff"]
            data["source"] = sha((root / "targets/a.tiff").read_bytes())
            assert data["source"] == app["proof"]["source"]
            blobs[key] = (root / "camera.icc").read_bytes()
            data["camera"] = sha(blobs[key])
            assert data["icc"] == data["camera"]
            assert data["camera"] == item["icc"]
            result[key] = data
            values[key] = samples.astype(np.int32)
        assert result["windows"]["source"] == result["linux"]["source"]
        result["profile"] = icc_difference(blobs["windows"], blobs["linux"])
        diff = np.abs(values["windows"] - values["linux"])
        result["delta"] = {
            "pixels": int(np.any(diff, axis=2).sum()),
            "max": diff.max(axis=(0, 1)).tolist(),
            "sum": int(diff.sum()),
        }
        print(
            name,
            result["delta"],
            [k for k, v in result["windows"].items() if result["linux"][k] != v],
        )
    assert len(comparisons) == 14
    with output.open("x", encoding="utf8", newline="\n") as stream:
        json.dump(comparisons, stream, indent=2)
        stream.write("\n")


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 4:
        raise SystemExit("WINDOWS LINUX ARCHIVO")
    main(*(Path(k) for k in sys.argv[1:]))
