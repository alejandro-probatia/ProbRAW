"""Generate all ICCs independently and compare both the full bytes and tag payloads."""

import sys, json, tempfile, hashlib
from datetime import datetime
import re
import tifffile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "validation"))
import auto as a


def icc(path):
    blob = path.read_bytes()

    def digest(b):
        return hashlib.sha256(b).hexdigest()

    def u32(i):
        return int.from_bytes(blob[i : i + 4], "big")

    assert len(blob) == u32(0) and blob[36:40] == b"acsp"
    tags = {}
    for i in range(u32(128)):
        p = 132 + 12 * i
        key = blob[p : p + 4].decode("ascii")
        start, size = u32(p + 4), u32(p + 8)
        assert key not in tags and start + size <= len(blob) and size > 0
        tags[key] = {
            "offset": start,
            "bytes": size,
            "sha256": digest(blob[start : start + size]),
        }
    assert tags
    target = tags["targ"]
    offset = target["offset"]
    block = blob[offset : offset + target["bytes"]]
    [created] = re.finditer(rb'^CREATED "([^"]+)"\r?$', block, re.M)
    instant = created.group(1).decode("ascii")
    assert datetime.fromisoformat(instant).tzinfo is not None
    return dict(
        target_created=instant,
        target_offset=offset + created.start(1),
        sha256=digest(blob),
        bytes=len(blob),
        tags=tags,
        created=[int.from_bytes(blob[i : i + 2], "big") for i in range(24, 36, 2)],
        header=digest(blob[:128]),
        payload=digest(blob[128:]),
        profile_id=blob[84:100].hex(),
    )


def trial(root, cli, case):
    original = a.execute
    calls = []

    def execute(args, folder, env):
        if "auto-profile-batch" in args:
            calls.append("native" if str(args[0]) == str(cli) else "reference")
        return original(
            args,
            folder,
            dict(
                env,
                PROBRAW_ARGYLL_COLPROF_CACHE="no",
                OMP_NUM_THREADS="1",
                OPENBLAS_NUM_THREADS="1",
            ),
        )

    with patch.object(a, "execute", execute):
        result = a.exercise(cli, root, case, root / "unused")
    assert calls == ["native", "reference", "reference"] and not list(
        (root / "unused").rglob("*.icc")
    )
    for key in ["native", "direct", "control"]:
        file = root / case / key / "camera.icc"
        item = icc(file)
        row = result["controlled" if key == "control" else key]
        assert item["sha256"] == row["outputs"]["camera.icc"]
        row["profile"] = item
        [tiff] = file.parent.glob("renders/*.tiff")
        assert a.sha(tiff) == row["outputs"][tiff.relative_to(file.parent).as_posix()]
        tiff_data = tiff.read_bytes()
        with tifffile.TiffFile(tiff) as tif:
            [page] = tif.pages
            pixels = page.asarray()
            tag = page.tags[34675]
            assert tag.value == file.read_bytes()
            embedded = tag.valueoffset
        assert tiff_data[embedded : embedded + item["bytes"]] == tag.value
        row["tiff"] = dict(
            embedded=embedded,
            pixels_sha256=hashlib.sha256(pixels.tobytes()).hexdigest(),
            shape=list(pixels.shape),
            dtype=str(pixels.dtype),
            prefix=hashlib.sha256(tiff_data[:embedded]).hexdigest(),
            suffix=hashlib.sha256(tiff_data[embedded + item["bytes"] :]).hexdigest(),
            bytes=len(tiff_data),
        )
        if key != "native":
            data = (root / case / "native/camera.icc").read_bytes()
            other = file.read_bytes()
            differences = [i for i, (l, r) in enumerate(zip(data, other)) if l != r]
            row["offsets"] = differences
            row["header_offsets"] = [n for n in differences if n < 128]
            row["different_bytes"] = len(differences) + abs(len(data) - len(other))
    result["shared_profile_cache"] = False
    return result


def main(folder):
    folder.mkdir(parents=True, exist_ok=False)
    cli, _, data = a.identity()
    data["tests"] = {}
    for case in ("mixed", "held_out", "raw_target"):
        with tempfile.TemporaryDirectory(dir=folder) as temp:
            row = trial(Path(temp), cli, case)
            data["tests"][case] = row
            print(
                case,
                row["expected_outcome"],
                len(row["native"]["profile"]["tags"]),
                [
                    (
                        k,
                        row[k]["different_bytes"],
                        row[k]["header_offsets"],
                        row[k]["profile"]["payload"]
                        == row["native"]["profile"]["payload"],
                    )
                    for k in ("direct", "controlled")
                ],
                flush=True,
            )
        (folder / "icc.json").write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
            newline="\n",
        )
    assert a.sha(cli) == data["cli_sha256"]
    return int(
        any(
            not row["expected_outcome"]
            or row["direct_differences"]
            or row["controlled_differences"]
            for row in data["tests"].values()
        )
    )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Sin -O")
    raise SystemExit(main(Path(sys.argv[1]).resolve()))
