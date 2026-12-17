"""Audit the archived RAW cache, profile jobs and reference observations."""

from pathlib import Path
import json


def differences(a, b):
    keys = {k for k in ("exit", "stdout", "stderr") if a[k] != b[k]}
    l, r = a["outputs"], b["outputs"]
    return keys | {k for k in l.keys() | r.keys() if l.get(k) != r.get(k)}


def audit(folder: Path, cli, desktop):
    def suite(name, previous=False):
        data = json.loads((folder / (name + ".json")).read_bytes())
        assert data["desktop_sha256"] == desktop
        assert (data["cli_sha256"] != cli) == previous
        return data["tests"]

    win = folder.name == "windows"
    old = suite("cache-before", True)
    assert len(old) == 11 and sum(v["rust"]["exit"] == 125 for v in old.values()) == 10
    cache = suite("cache")
    assert set(cache) == set(old) | set(
        "batch-file batch-srgb-disabled batch-parent batch-tilde batch-default batch-image batch-out nef".split()
    )
    count = {
        "plain": 0,
        "explicit": 1,
        "srgb": 2,
        "audit": 2,
        "disabled": 0,
        "broken": 0,
        "unicode": 1,
        "nef": 1,
        "batch-file": 0,
        "batch-srgb-disabled": 0,
        "batch-image": 0,
        "profile": 6,
        "small": 0 if win else 1,
    }
    direct = clocks = 0
    for name, row in cache.items():
        assert row["delegations"] == 0 and row["originals_unchanged"]
        a, b = row["python"], row["rust"]
        assert b["exit"] == (2 if name == "batch-file" else 0)
        diff = differences(a, b)
        assert diff == set(row["differences"])
        direct += bool(diff)
        arrays = {k for k in b["outputs"] if k.endswith(".npy")}
        assert len(arrays) == count.get(name, 2), (name, arrays)
        for k in arrays:
            p = Path(k)
            assert p.parent.parent.name == "demosaic" and p.parent.name == p.stem[:2]
            assert len(bytes.fromhex(p.stem)) == 32
        if name == "unicode" and win:
            assert a["exit"] == 2 and diff
            continue
        assert a["exit"] == b["exit"]
        assert not any(k.endswith((".npy", ".tiff", ".icc", ".icm")) for k in diff)
        if name.startswith("batch") and name != "batch-file":
            assert (
                row["proof_exit"] == 0
                and row["controlled"] == b
                and not row["controlled_differences"]
            )
            clocks += 1
        elif name != "profile":
            assert not diff
    assert clocks == 8
    assert (
        cache["nef"]["rust"]["outputs"]["out.tiff"]
        == "8fda6121e46938ee5b71f464db286d7260f9ab06f7c8254ddc8acffebcb2df5d"
    )
    print(
        folder.name,
        f"Caché y lotes. {19 - direct}/19 idénticos. {clocks}/8 con reloj compartido.",
    )

    cross = suite("cross")
    assert set(cross) == set(
        "reuse exposure algorithm corrupt sentinel wb changed_source disabled srgb unlimited adjusted chromatic prophoto adobe".split()
    )
    for name, r in cross.items():
        assert r["python"] == r["rust"]
        step = r["rust"]
        assert not step["delegations"] and step["originals_unchanged"]
        start, end = step["seed"], step["next"]
        assert start["exit"] == end["exit"] == 0
        assert len(start["cache"]) == (
            2 if name in {"srgb", "adobe", "prophoto"} else 1
        )
        if name in {"algorithm", "wb", "changed_source"}:
            assert not step["touched"] and len(end["cache"]) == 2
        elif name == "disabled":
            assert not step["touched"] and start["cache"] == end["cache"]
        else:
            assert step["touched"] == len(start["cache"])
            if name == "sentinel":
                assert not start["black"] and end["black"]
            elif name == "exposure":
                assert start["cache"] == end["cache"] and start["tiff"] != end["tiff"]
            else:
                assert start == end
    print(folder.name, "Caché cruzada. 14/14 casos en las dos direcciones.")
    profiles = suite("profiles")
    assert set(profiles) == set(
        "serial parallel automatic environment bounded invalid_capture bad_holdout multi_damaged equals unusable reserve target".split()
    )
    changed = warnings = 0
    baseline = profiles["serial"]
    for name, row in profiles.items():
        assert (
            row["expected_outcome"]
            and row["originals_unchanged"]
            and row["delegations"] == 0
        )
        code = 2 if name == "unusable" else 0
        assert row["proof_count"] == int(code == 0)
        native = row["native"]
        assert (
            native["exit"] == row["direct"]["exit"] == row["controlled"]["exit"] == code
        )
        assert not row["controlled_differences"] and not differences(
            native, row["controlled"]
        )
        diff = differences(native, row["direct"])
        assert diff == set(row["direct_differences"])
        changed += bool(diff)
        warnings += int("stderr" in diff)
        assert not any(
            k.endswith((".npy", ".icc", ".tiff")) or k.startswith("work/") for k in diff
        )
        if name in {"parallel", "automatic", "environment", "bounded", "equals"}:
            assert (
                row["used"] == baseline["used"] == 2
                and row["skipped"] == baseline["skipped"]
            )
            paths = {k for k in native["outputs"] if k.startswith("work/")}
            assert len(paths) == (23 if name == "bounded" else 35)
            for k in paths:
                assert native["outputs"][k] == baseline["native"]["outputs"][k]
        if name == "reserve":
            assert row["validation"] == "validated"
        if name == "bad_holdout":
            assert row["validation"] == "not_validated"
        if name == "multi_damaged":
            assert row["used"] == 2 and len(row["skipped"]) == 4
    print(
        folder.name,
        f"Perfilado. {12 - changed}/12 idénticos. 12/12 con reloj compartido. {warnings} diferencias en stderr.",
    )
    independent = suite("icc")
    assert set(independent) == {"mixed", "held_out", "raw_target"}
    unequal = 0
    for name, row in independent.items():
        assert row["shared_profile_cache"] is False
        assert row["expected_outcome"] and row["originals_unchanged"]
        assert row["proof_count"] == 1 and row["delegations"] == 0
        native = row["native"]
        shape = [480, 720, 3] if name == "raw_target" else [16, 24, 3]
        assert native["tiff"]["shape"] == shape and native["tiff"]["dtype"] == "uint16"
        a = native["profile"]
        for key in ("native", "direct", "controlled"):
            run = row[key]
            p = run["profile"]
            assert run["exit"] == 0 and p["sha256"] == run["outputs"]["camera.icc"]
            assert p["bytes"] == a["bytes"] and p["target_offset"] == a["target_offset"]
            assert run["tiff"] == native["tiff"]
            tags = p["tags"]
            assert len(tags) == 14 and tags.keys() == a["tags"].keys()
            block = tags["targ"]
            assert tags["CIED"] == tags["DevD"] == block
            assert block["offset"] <= p["target_offset"]
            assert (
                p["target_offset"] + len(p["target_created"])
                <= block["offset"] + block["bytes"]
            )
            if key == "native":
                continue
            diff = differences(native, run)
            assert diff == set(row[key + "_differences"])
            assert "camera.icc" in diff and sum(k.endswith(".tiff") for k in diff) == 1
            assert {k for k in tags if tags[k] != a["tags"][k]} == {
                "CIED",
                "DevD",
                "targ",
            }

            def header(item):
                return b"".join(n.to_bytes(2, "big") for n in item["created"])

            changed_offsets = []
            for start, left, right in [
                (24, header(a), header(p)),
                (a["target_offset"], a["target_created"], p["target_created"]),
            ]:
                assert len(left) == len(right)
                changed_offsets.extend(
                    start + i for i, (l, r) in enumerate(zip(left, right)) if l != r
                )
            assert (
                run["offsets"] == changed_offsets
                and len(changed_offsets) == run["different_bytes"]
            )
            assert run["header_offsets"] == [i for i in changed_offsets if i < 128]
            unequal += bool(diff)
    print(
        folder.name,
        "ArgyllCMS sin caché. 3/3 matrices RGB idénticas. 0/3 TIFF idénticos.",
    )
    return direct + changed + unequal
