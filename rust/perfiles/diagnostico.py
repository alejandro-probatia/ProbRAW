"""Audit an existing private comparison without changing either data set.
Classify binary deltas only after verifying all files and original streams.
"""

import argparse
import hashlib
import sys
from pathlib import Path

import tifffile

HERE = Path(__file__).resolve().parent
sys.path[:0] = [
    str(HERE.parent / "lotes"),
    str(HERE.parent / "validation"),
    str(HERE.parents[1] / "src"),
]
import independent
from repetir import a, write


def image(folder):
    icc = folder / "camera.icc"
    raw = icc.read_bytes()
    target = independent.icc(icc)
    tiff = folder / "renders/target_v002.tiff"
    with tifffile.TiffFile(tiff) as tif:
        [page] = tif.pages
        pixels = page.asarray()
        embed = page.tags[34675]
        assert embed.value == raw
        offset = embed.valueoffset
    start = target["target_offset"]
    end = start + len(target["target_created"])
    assert raw[start:end].decode("ascii") == target["target_created"]
    tiff_bytes = tiff.read_bytes()
    assert tiff_bytes[offset : offset + len(raw)] == raw

    def sha(data):
        return hashlib.sha256(data).hexdigest()

    return {
        "icc": a.sha(icc),
        "tiff": a.sha(tiff),
        "icc_bytes": len(raw),
        "tiff_bytes": len(tiff_bytes),
        "embedded_at": offset,
        "header_time": target["created"],
        "target_time": target["target_created"],
        "created_range": [start, end],
        "icc_sections": [sha(raw[:24]), sha(raw[36:start]), sha(raw[end:])],
        "tiff_sections": [
            sha(tiff_bytes[:offset]),
            sha(tiff_bytes[offset + len(raw) :]),
        ],
        "pixels": sha(pixels.tobytes()),
        "shape": list(pixels.shape),
        "dtype": str(pixels.dtype),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    root = args.folder.resolve()
    series = a.read(root / "repeat.json")
    details = {
        "series": a.sha(root / "repeat.json"),
        "cli_sha256": series["cli_sha256"],
        "warnings": {},
        "checked": {},
        "nocache": {},
    }
    for name, row in series["cases"].items():
        folder = root / name
        before = a.paths.snapshot(folder / "seed")
        checks = 0
        for client in ("rust", "python", "control"):
            digests = row[client]
            work = folder / client
            for stream in ("stdout", "stderr"):
                file = folder / (client + "." + stream)
                assert a.sha(file) == digests[stream]
                if (
                    stream == "stderr"
                    and client == "python"
                    and digests[stream] != row["rust"][stream]
                ):
                    data = file.read_bytes()
                    details["warnings"][name] = {
                        "bytes": len(data),
                        "sha256": a.sha(file),
                        "colour_matplotlib": data.count(
                            b'ColourUsageWarning: "Matplotlib"'
                        ),
                    }
            after = a.paths.snapshot(work)
            assert all(p in after for p in before)
            assert {k: v for k, v in after.items() if before.get(k) != v} == digests[
                "outputs"
            ]
            assert (
                sorted(k for k in before if before[k] != after[k])
                == digests["modified"]
            )
            assert all(k.endswith((".icc", ".json")) for k in digests["modified"])
            checks += sum(v != "dir" for v in after.values())
            if name == "nocache":
                details["nocache"][client] = image(work)
        details["checked"][name] = checks
    values = details["nocache"]
    for field in (
        "icc_sections",
        "tiff_sections",
        "pixels",
        "shape",
        "dtype",
        "embedded_at",
    ):
        assert all(v[field] == values["rust"][field] for v in values.values()), field
    write(root / "diagnostic.json", details)
    print(
        "verified",
        sum(details["checked"].values()),
        "file occurrences, warnings",
        sorted(details["warnings"]),
    )
    print(
        "strict ICC",
        len({v["icc"] for v in values.values()}) == 1,
        "strict TIFF",
        len({v["tiff"] for v in values.values()}) == 1,
    )
    return int(len({v["tiff"] for v in values.values()}) != 1)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O")
    sys.exit(main())
