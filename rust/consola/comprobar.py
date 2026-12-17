"""Verify the standalone CLI and desktop records. Never waive a strict difference."""

import argparse
import base64
import collections
import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
ROOT = RUST.parent
sys.path.insert(0, str(RUST / "revelado"))
import verify as prior
from batch_checks import differences

PACKAGES = {
    "windows": "probraw-0.4.4-rust-windows-x64-v_nbmmgr.zip",
    "linux": "probraw-0.4.4-rust-wsl2-linux-x64-sxb8478c.tar.gz",
}
VIEWER = "probraw-comparacion-v_nbmmgr.html"


def read(p):
    return json.loads(p.read_bytes())


def diagnostic(folder, cli):
    rows = read(folder / "arguments.json")
    first = read(folder / "previous.json")
    assert rows["cli_sha256"] == cli and first["cli_sha256"] != cli
    assert len(rows["tests"]) == 822 and len(first["tests"]) == 546
    assert sum(t["rust"]["exit"] == 125 for t in first["tests"]) == 233
    before = sum(t["rust"] != t["python"] for t in first["tests"])
    assert before == (257 if folder.name == "windows" else 236)
    assert collections.Counter(r["columns"] for r in rows["tests"]) == {
        80: 546,
        20: 46,
        54: 46,
        79: 46,
        81: 46,
        120: 46,
        1000: 46,
    }
    assert len({(r["columns"], *r["args"]) for r in rows["tests"]}) == 822
    for a, b in zip(first["tests"], rows["tests"][:546], strict=True):
        assert a["args"] == b["args"] and a["python"] == b["python"]
    for row in rows["tests"]:
        assert row["rust"] == row["python"] and row["rust"]["exit"] in (0, 2)
    direct = read(folder / "processes.json")
    assert direct["cli_sha256"] == cli and len(direct["tests"]) == 20
    success = set(
        "version root_help help linear equal_sign out_first multiple manual qa qa_equals chart".split()
    )
    for name, row in direct["tests"].items():
        assert row["rust"] == row["python"]
        assert row["rust"]["exit"] == (0 if name in success else 2)
        assert bool(row["rust"]["outputs"]) == (
            name in success - {"version", "root_help", "help"}
        )
    for key in ("linear", "equal_sign"):
        assert set(direct["tests"][key]["rust"]["outputs"]) == {
            "imagen.tiff",
            "audit.tiff",
        }
    print(
        folder.name,
        f"Argumentos. {before} diferencias anteriores. 822/822 y 20/20 procesos idénticos.",
    )


def visuals(folder, images):
    data = read(folder / "visual.json")
    assert set(data) == {"1800x1020", "1440x900", "1366x768"}
    count = 0
    for size, item in data.items():
        assert item["requested"] == size and item["python"] == item["native"]
        assert not item["differences"] and len(item["native"]) == 25
        assert set(item["rgb"]) == {"srgb", "screen"}
        for r in item["rgb"].values():
            assert not r["different"] and r["samples"] == 720 * 480 * 3
            assert r["python_sha256"] == r["native_sha256"]
        assert not item["lab"]["differences"]
        assert set(item["windows"]) == set("0123567") | {
            "ab",
            "curve",
            "table",
            "cards",
            "empty",
        }
        for k, r in item["windows"].items():
            assert (
                r["pixels"] == r["size"][0] * r["size"][1]
                and r["different_pixels"] == 0
            )
            if images:
                actual = images[size + "-" + k]
                assert all(actual[key] == v for key, v in r.items())
                for side in ("python", "rust"):
                    prefix, payload = actual[side].split(",", 1)
                    assert prefix == "data:image/png;base64"
                    assert (
                        hashlib.sha256(
                            base64.b64decode(payload, validate=True)
                        ).hexdigest()
                        == r[side + "_sha256"]
                    )
            count += 1
    assert count == 36 and (images is None or len(images) == 36)
    print(folder.name, "36/36 capturas de Qt 6.11.0 con píxeles idénticos.")


def batches(folder, cli, desktop):
    def suite(file):
        t = read(folder / (file + ".json"))
        assert t["cli_sha256"] == cli and t["desktop_sha256"] == desktop
        return t["tests"]

    cross = suite("cross")
    assert len(cross) == 14
    for row in cross.values():
        assert row["python"] == row["rust"] and row["rust"]["originals_unchanged"]
        assert row["rust"]["seed"]["exit"] == row["rust"]["next"]["exit"] == 0
        assert row["rust"]["delegations"] == 0
    assert cross["sentinel"]["rust"]["next"]["black"]
    data = suite("cache")
    assert len(data) == 19
    cache_errors = controls = 0
    for case, row in data.items():
        a, b = row["python"], row["rust"]
        assert row["originals_unchanged"] and row["delegations"] == 0
        diff = differences(a, b)
        assert diff == set(row["differences"])
        assert b["exit"] == (2 if case == "batch-file" else 0)
        if folder.name == "windows" and case == "unicode":
            assert a["exit"] == 2
        else:
            assert a["exit"] == b["exit"] and not any(
                k.endswith((".npy", ".tiff", ".icc")) for k in diff
            )
        if case.startswith("batch") and case != "batch-file":
            assert row["controlled"] == b and row["proof_exit"] == 0
            controls += 1
        cache_errors += bool(diff)
    assert controls == 8
    errors = 0
    for name in ("profiles", "icc"):
        rows = suite(name)
        assert len(rows) == (12 if name == "profiles" else 3)
        for key, row in rows.items():
            assert (
                row["expected_outcome"]
                and row["originals_unchanged"]
                and row["delegations"] == 0
            )
            a = row["native"]
            assert a["exit"] == (2 if key == "unusable" else 0) and row[
                "proof_count"
            ] == int(a["exit"] == 0)
            for reference in ("direct", "controlled"):
                b = row[reference]
                assert b["exit"] == a["exit"]
                diff = differences(a, b)
                assert diff == set(row[reference + "_differences"])
                if name == "profiles":
                    if reference == "controlled":
                        assert not diff
                    else:
                        errors += bool(diff)
                    assert not any(
                        k.startswith("work/") or k.endswith((".tiff", ".icc", ".npy"))
                        for k in diff
                    )
                    continue
                assert not row["shared_profile_cache"] and a["tiff"] == b["tiff"]
                assert (
                    "camera.icc" in diff and sum(k.endswith(".tiff") for k in diff) == 1
                )
                assert a["tiff"]["dtype"] == "uint16"
                x, y = a["profile"], b["profile"]
                assert (
                    x["bytes"] == y["bytes"] and len(x["tags"]) == len(y["tags"]) == 14
                )
                changed = {k for k in x["tags"] if x["tags"][k] != y["tags"][k]}
                assert changed == {"targ", "CIED", "DevD"}
                for run in (a, b):
                    tags = run["profile"]["tags"]
                    assert tags["targ"] == tags["CIED"] == tags["DevD"]
                    assert run["profile"]["sha256"] == run["outputs"]["camera.icc"]
                assert x["target_offset"] == y["target_offset"]

                def header(p):
                    return b"".join(v.to_bytes(2, "big") for v in p["created"])

                expected = []
                for pos, left, right in [
                    (24, header(x), header(y)),
                    (x["target_offset"], x["target_created"], y["target_created"]),
                ]:
                    expected.extend(
                        pos + i
                        for i, (l, r) in enumerate(zip(left, right, strict=True))
                        if l != r
                    )
                assert (
                    b["offsets"] == expected and len(expected) == b["different_bytes"]
                )
    print(
        folder.name,
        f"Caché {19 - cache_errors}/19. Lectura cruzada 14/14. Perfiles {12 - errors}/12. Sin caché ICC 3/3 RGB, 0/3 archivos.",
    )
    return cache_errors + errors + len(rows)


def platform(name, images, packages):
    folder = HERE / "results" / name
    data = read(folder / "exercise.json")
    cli, desktop = data["cli_sha256"], data["desktop_sha256"]
    ext = ".exe" if name == "windows" else ""
    assert (
        data["files"]["probraw-local" + ext] == cli
        and data["files"]["probraw-desktop" + ext] == desktop
    )
    assert not any(
        Path(f).name.lower().startswith(("python", "libpython"))
        or f.endswith((".py", ".pyd", ".pyc"))
        for f in data["files"]
    )
    if packages:
        prior.archive(RUST / "target" / PACKAGES[name], data["files"])
    diagnostic(folder, cli)
    visuals(folder, images)
    pending = batches(folder, cli, desktop)
    runs = data["tests"]
    assert {k: len(v["messages"]) for k, v in runs.items() if not v["code"]} == dict(
        cli=2, editor=8, sessions=6, inspection=1, standalone=1
    )
    assert "40/40" in runs["cli"]["messages"][0]
    assert all(
        "all 4 files matched byte for byte" in m for m in runs["editor"]["messages"]
    )
    assert "5 reports matched" in runs["inspection"]["messages"][0]
    assert all("exact saved session" in m for m in runs["sessions"]["messages"])
    assert "23 command switches" in runs["standalone"]["messages"][0]
    cam = read(folder / "camera.json")
    assert cam["binary"] == cli and len(cam["cases"]) == 19
    for k, item in cam["cases"].items():
        assert not item["changed"] and item["rust"] == item["python"]
        assert item["rust"]["code"] == (2 if k == "invalid_method" else 0)
        assert ("result.tiff" in item["rust"]) == (k != "invalid_method")
    batch = read(folder / "batch.json")
    assert set(batch["cases"]) == {"on", "off"}
    for mode, c in batch["cases"].items():
        enabled = mode == "on"
        assert not c["delegations"] and c["originals_unchanged"] and c["stamps"] == 3
        assert c["applied"] == c["apply"] == enabled
        assert c["original_shape"] == [480, 720, 3] and c["shape"] == [
            480,
            360 if enabled else 720,
            3,
        ]
        assert c["verified"]["proof"]["exit"] == c["verified"]["c2pa"]["exit"] == 0
        assert (c["rgb_sha256"] != c["baseline_sha256"]) == enabled
    balance = read(folder / "balance.json")
    assert len(balance["runs"]) == 3
    for r in balance["runs"]:
        assert (
            not r["errors"]
            and not r["different_bytes"]
            and r["lengths"][0] == r["lengths"][1]
        )
        for k in ("settings", "output"):
            assert r["files"][k]["python"] == r["files"][k]["rust"]
    signed = read(folder / "cases.json")
    for record in (signed, batch, balance):
        assert (record["cli_sha256"], record["desktop_sha256"]) == (cli, desktop)
    changes, checks = prior.checked_cases(
        signed, {"parallel"} if name == "windows" else set()
    )
    if name == "windows":
        attempts = read(folder / "attempts.json")
        log = attempts["attempts"]
        assert len(log) == 5 and "Errno 13" in log[0] and "sRGB.icm" in log[0]
        assert all("'python', 2" in line for line in log[:4])
        assert all("WinError 32" in line for line in log[1:4]) and log[-1].startswith(
            "parallel 0 2 "
        )
        repeat = attempts["repeat"]
        assert repeat["cli_sha256"] == cli and repeat["desktop_sha256"] == desktop
        rep, extra = prior.checked_cases(repeat, only_parallel=True)
        assert rep == 1 and extra == 8
        pending += 4
    review = read(folder / "obligations.json")
    assert not review["attested"] and not review["waived"]
    remaining = sum(review["uncovered"].values())
    print(
        name,
        f"40/40 CLI, 19/19 cámara, 3/3 NEF, 2/2 lotes. Firma {checks}/54 en la primera serie. Rust Anything {remaining} pendientes.",
    )
    return pending + changes + remaining


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--packages", action="store_true")
    parser.add_argument("--strict", action="store_true")
    options = parser.parse_args()
    prior.receipts(HERE, prior.lines((HERE / "SHA256SUMS").read_text(encoding="utf-8")))
    prior.receipts(ROOT, read(HERE / "sources.json"))
    pictures = [None, None]
    if options.packages:
        artifacts = prior.lines((HERE / "paquetes.sha256").read_text(encoding="utf-8"))
        assert set(artifacts) == set(PACKAGES.values()) | {VIEWER}
        prior.receipts(RUST / "target", artifacts)
        line = next(
            l
            for l in (RUST / "target" / VIEWER).read_text(encoding="utf-8").splitlines()
            if l.startswith("const records=")
        )
        pictures = json.loads(line.removeprefix("const records=").removesuffix(";"))
    pending = sum(
        platform(name, images, options.packages)
        for name, images in zip(PACKAGES, pictures, strict=True)
    )
    missing = {"windows", "linux", "macos"} - set(PACKAGES)
    print(
        "Integridad verificada. Siguen pendientes diferencias, revisión en pantalla, Linux de escritorio y macOS."
    )
    return int(options.strict and bool(pending or missing))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Sin -O")
    raise SystemExit(main())
