"""Recheck the native build, file protection and all unfiltered comparisons."""

import argparse
import hashlib
import sys
from datetime import datetime
from pathlib import Path

from PIL import Image, ImageChops

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
sys.path[:0] = [str(RUST), str(RUST.parent)]
from colisiones import CONFLICT, plans
from manual_nativo.comprobar import installed_files, modes
from manual_nativo.documentos import MANUALS, check
from medir import CASES
from unidades import comprobar as base

OLD = base.HERE
RELEASE = RUST / "target/informes-e9cjahgk"
read, digest, manifest = base.read, base.digest, base.manifest
pkg, lab, prior, history = base.pkg, base.lab, base.prior, base.history
batch = base.baseline
EMPTY = hashlib.sha256(b"").hexdigest()


def sources():
    for path in (HERE, OLD, batch.HERE, batch.OLD):
        pkg.prior.receipts(path, manifest(path / "SHA256SUMS"))
    assert (
        digest(OLD / "sources.json")
        == "64ca524cd797b4da0e2b480c826f368ccc60eb233d6b462e3a63bb07ec0c254c"
    )
    before, now = read(OLD / "sources.json"), read(HERE / "sources.json")
    assert len(now) == 931 and now.keys() == before.keys() | {
        "rust/unidades/SHA256SUMS",
        "rust/app/src/usage/reports.rs",
    }
    assert {k for k in before if before[k] != now[k]} == {
        "rust/README.md",
        "rust/HANDOFF.md",
        "rust/app/Cargo.toml",
        "rust/app/src/usage.rs",
        "rust/app/reference_env.py",
    }
    pkg.prior.receipts(RUST.parent, now)


def sides(folder, test, previous, current):
    items = []
    for side, sha in (("python", None), ("anterior", previous), ("actual", current)):
        item = read(folder / f"{test}-{side}.json")
        assert item["cli"] == sha and item["side"] == side
        assert not items or item["inputs"] == items[0]["inputs"]
        items.append(item)
    return items


def profile_check(folder, current, expected):
    wait = read(folder / "espera.json")
    assert (
        wait["side"] == "python"
        and wait["exception"] == "subprocess.TimeoutExpired"
        and wait["seconds"] == 1200
    )
    assert wait["args"] == plans(windows=False)["profile-report"][0]
    assert (
        wait["samples"]
        == read(folder / "lecturas-python.json")["inputs"]["samples.json"]
    )
    data = read(folder / "perfil.json")
    assert data["cli"] == current
    samples = digest(HERE / "agregadas.json")
    assert data["inputs"] == samples != wait["samples"]
    assert len(read(HERE / "agregadas.json")["samples"]) == 24
    assert len(data["cache"]) == 1
    valid = data["cases"]["valid"]
    assert valid["actual"] == valid["python"]
    control = valid["actual"]["after"]
    assert control["camara.icc"] == next(iter(data["cache"].values()))
    assert control["muestras.json"] == samples
    assert set(control) == {
        "muestras.json",
        "receta.json",
        "camara.icc",
        "camara.profile.json",
        "resultado.json",
    }
    for name, report in [
        ("valid", "resultado.json"),
        ("input", "muestras.json"),
        ("shared", "camara.profile.json"),
    ]:
        entry = data["cases"][name]
        a, b = entry["python"], entry["actual"]
        assert (
            a["args"]
            == b["args"]
            == [
                "build-profile",
                "muestras.json",
                "--recipe",
                "receta.json",
                "--report",
                report,
                "--out",
                "camara.icc",
            ]
        )
        assert a["before"] == b["before"] == valid["actual"]["before"]
        assert a["before"]["muestras.json"] == samples
        assert not a["code"] and a["stderr"] == EMPTY
        assert a["after"][report] == control["resultado.json"]
        if name != "valid":
            assert b["code"] == 2 and b["stdout"] == EMPTY and b["stderr"] == expected
            assert b["before"] == b["after"]
    print(
        "Ubuntu · Verificada por separado la escritura con el ICC predeterminado en caché. Cálculo de la primera carta interrumpido a los 1.200 s en la beta."
    )


def paths(folder, previous, current):
    win = folder.name == "windows"
    rows = sides(folder, "rutas", previous, current)
    assert all(r["colprof"] == "-ql -as" for r in rows)
    assert len(rows[0]["inputs"]) == 24
    assert (
        read(folder / "lecturas-actual.json")["inputs"].items()
        <= rows[0]["inputs"].items()
    )
    beta, old, native = [r["rows"] for r in rows]
    assert native.keys() == old.keys() == beta.keys()
    cases = plans(True, windows=win)
    assert cases.keys() == native.keys()
    # The second series omits the explicit Argyll mode. Check every saved
    # disposition again, without requiring clocks or random keys to repeat.
    for reference in rows:
        side = reference["side"]
        file = folder / f"predeterminado-{side}.json"
        if not win and side == "python":
            assert not file.exists()
            continue
        normal = read(file)
        assert all(normal[k] == reference[k] for k in ("inputs", "side", "cli"))
        assert not normal.get("colprof")
        assert normal["rows"].keys() == plans(windows=win).keys()
        for name, trial in normal["rows"].items():
            original = reference["rows"][name]
            assert all(
                trial[k] == original[k]
                for k in ("args", "code", "changed", "delta", "conflict")
            )
            assert trial["new"].keys() == original["new"].keys()
            if trial["conflict"]:
                assert trial == original
    expected = hashlib.sha256(
        ("ERROR: " + CONFLICT + ("\r\n" if win else "\n")).encode()
    ).hexdigest()
    if not win:
        profile_check(folder, current, expected)
    conflicts = ok = 0
    for name, (args, link, outputs) in cases.items():
        item = native[name]
        assert beta[name]["args"] == old[name]["args"] == item["args"] == args
        assert not item["changed"] and not item["originals"]
        if outputs:
            assert name.startswith("ok-")
            assert (
                item["code"] == 0 and item["stderr"] == EMPTY and not item["conflict"]
            )
            assert item["new"].keys() == beta[name]["new"].keys() == set(outputs)
            assert item["delta"] == sorted(
                [*outputs, *(["nuevo"] if name == "ok-meta" else [])]
            )
            assert beta[name]["code"] == 0 and not beta[name]["changed"]
            assert all(len(bytes.fromhex(h)) == 32 for h in item["new"].values())
            assert old[name]["code"] == (125 if name in {"ok-proof", "ok-json"} else 0)
            ok += 1
        else:
            assert item["conflict"] and item["code"] == 2 and item["stderr"] == expected
            assert item["stdout"] == EMPTY and not item["new"] and not item["delta"]
            conflicts += 1
        for record in (beta[name], old[name]):
            assert sorted(record["originals"]) == record["changed"]
            assert all(a != b for a, b in record["originals"].values())
    assert (conflicts, ok) == (38 if win else 39, 13)
    counts = [
        sum(bool(row["changed"]) for row in records.values())
        for records in (beta, old, native)
    ]
    assert counts == [32 if win else 33, 29, 0], counts
    for key in [
        "meta-tiff",
        "meta-dng",
        "meta-hardlink",
        "meta-proof",
        "profile-report",
        "validate-icc",
        "chart-png-link",
    ]:
        assert beta[key]["changed"]
    print(
        folder.name,
        f"· {conflicts} conflictos rechazados antes de escribir y {ok} destinos válidos. Casos con entradas alteradas en beta, anterior y actual",
        counts,
    )


def utc(row):
    start, end = map(datetime.fromisoformat, row["interval"])
    value = datetime.fromisoformat(row["utc"])
    assert start <= value <= end and not value.utcoffset()


def timing(folder, current):
    report = read(folder / "tiempo.json")
    cases = report["results"]
    assert report["cli"] == current and set(cases) == {
        "proof",
        "samples",
        "ext-tune-write",
        "ext-cgats",
    }
    for name, row in cases.items():
        a, b = row["python"], row["rust"]
        assert all(x["status"] == 0 and x["stderr"] == EMPTY for x in row.values())
        if name in {"proof", "samples"}:
            assert (
                a == b and b["stdout"] != EMPTY and list(b["outputs"]) == ["meta.json"]
            )
            assert b["exif"] == "ok" and b["c2pa"] == "absent_or_invalid"
            assert b["proof"] == ("ok" if name == "proof" else "not_probraw_proof")
        else:
            utc(a)
            utc(b)
            assert a["outputs"] != b["outputs"] and a["utc"] != b["utc"]
            assert all(x["stdout"] == b["stdout"] for x in row.values())
            assert b["utc"] == row["replay"]["utc"]
            extra = folder.name == "linux" and name == "ext-tune-write"
            if extra:
                assert row["replay"]["outputs"] != b["outputs"]
                assert (
                    row["snapshot"]["available"]
                    == b["available"]
                    != row["replay"]["available"]
                )
                assert row["snapshot"]["utc"] == b["utc"]
            match = row["snapshot" if extra else "replay"]
            assert match["outputs"] == b["outputs"]
            assert set(b["outputs"]) == (
                {"local/policy.json", "result.json"}
                if name == "ext-tune-write"
                else {"chart.ti3"}
            )
    print(
        folder.name,
        "· Lectura de dos JSON idéntica a Python. Tres archivos reproducidos con las mismas entradas de tiempo y memoria.",
    )


def reads(folder, previous, current):
    win = folder.name == "windows"
    fields = read(folder / "campos.json")
    direct = fields["direct"]
    assert direct.keys() == CASES.keys()
    compare = read(folder / "actual.json")
    for case, files in direct.items():
        assert files.keys() == {"stdout", *compare[case]["rust"]["outputs"]}
        for k, changes in files.items():

            def get(side, pair=compare[case], name=k):
                doc = pair[side]
                return doc["stdout"] if name == "stdout" else doc["outputs"][name]

            assert bool(changes) == (get("python") != get("rust"))
    acts = "/c2pa/manifest_store/manifests/<manifest>/assertions/0/data/actions/"
    order = acts + "1/parameters/@order"
    signed = direct["ext-meta-signed"]
    assert signed["meta.json"] == signed["stdout"] == ([order] if win else [])
    assert direct["ext-cgats"]["chart.ti3"] == ["CREATED"]
    check = direct["ext-check-c2pa"]
    assert (
        check["report.json"]
        == check["stdout"]
        == [
            "/module_path",
            *(["/native_libraries/@length"] if win else []),
            "/native_libraries/0",
        ]
    )
    mem = [] if win else ["/hardware/available_memory_bytes"]
    tune = direct["ext-tune"]
    assert (
        tune["policy.json"]
        == tune["stdout"]
        == [
            *mem,
            *[
                "/recommended_policy/" + k
                for k in (
                    "native_threads",
                    "opencv_threads",
                    "batch_native_threads",
                    "batch_worker_cap",
                )
            ],
            "/active_policy/mode",
            "/active_policy/interactive_worker_cap",
        ]
    )
    written = direct["ext-tune-write"]
    assert (
        written["result.json"]
        == written["local/policy.json"]
        == ["/generated_at", *mem]
    )
    shared = set()
    for info in sides(folder, "lecturas", previous, current):
        side = info["side"]
        beta = side == "python"
        cases = info["cases"]
        assert cases.keys() == CASES.keys()
        for name, entries in cases.items():
            assert len(entries) == (6 if name == "ext-meta-signed" else 2)
            for row in entries:
                assert not row["code"] and row["stderr"] == EMPTY
                if "utc" in row:
                    utc(row)
        for entry in cases["ext-check-c2pa"]:
            shared.add(entry["sdk"])
            assert entry["version"] == ("0.32.3" if win else "0.39.1")
            assert entry["module_is_sdk"] != beta and len(entry["libraries"]) == (
                6 if win and beta else 1
            )
            assert entry["module"] == ("__init__.py" if beta else entry["libraries"][0])
        for entry in cases["ext-tune"]:
            active = entry["active_policy"]
            target = entry["recommended_policy"]
            assert target["mode"] == "conservative"
            assert active["mode"] == ("conservative" if beta else "balanced")
            assert active["native_threads"] == (12 if win else 8)
            assert target["native_threads"] == (active["native_threads"] if beta else 6)
        meta = cases["ext-meta-signed"]
        for key in ["report", "stdout", "order"]:
            assert len({tuple(i[key]) for i in meta}) == (6 if win else 1)
        assert len({frozenset(i["order"]) for i in meta}) == 1
        repeats = fields["repeats"][side]
        assert len(repeats) == 6 and not repeats[0]
        for idx, changes in enumerate(repeats):
            assert set(changes) <= {
                order,
                acts + "0/parameters/@order",
                "/exif_gps/groups/File/FileAccessDate",
                "/exif_gps/all/File:FileAccessDate",
            }
            assert (order in changes) == (meta[idx]["order"] != meta[0]["order"])
            assert bool(changes) == (idx > 0 and win)
    assert len(shared) == 1
    print(
        folder.name,
        "· 42 lecturas de control con la misma biblioteca C2PA. Órdenes de parámetros por cada seis lecturas",
        6 if win else 1,
    )


def exports(folder, previous, current):
    report = read(folder / "lotes.json")
    assert report["cli"] == current and list(report["cases"]) == batch.lotes.SCENARIOS
    total = reports = 0
    for name, record in report["cases"].items():
        batch.lotes.validate(name, record, report["controls"])
        assert len(record["processes"]) == len(record["reports"]) == 3
        files = record["files"]
        for r in record["processes"]:
            assert not r["exit"]
            item = r["verification"]
            batch.proofs(item)
            out = Path(r["output"])
            audit = out.parent / "_linear_audit" / (out.stem + ".scene_linear.tiff")
            assert files[item["source"]] == item["input"]
            assert files[r["output"]] == item["tiff"]
            assert files[r["output"] + batch.PROOF] == item["proof"]
            assert files[audit.as_posix()] == item["audit"]
            total += 1
        reports += len(record["reports"])
    assert total == reports == 21
    cut = read(folder / "corte.json")
    assert cut["cli"] == current
    other = cut["unrelated"]
    assert (
        other["exit"] == 2
        and other["files"]["out/batch_manifest.json"]
        == hashlib.sha256(b"documento ajeno").hexdigest()
    )
    for key, count in (("interrupted", 1), ("multiple", 2)):
        test = cut[key]
        assert test["exit"] and not test["next_exit"] and test["requests"] == count
        if count == 1:
            assert not test["extra"]
            batch.proofs(test["verification"])
        else:
            assert len(test["verification"]) == 2 and len(test["files"]) == 11
            for item in test["verification"]:
                batch.proofs(item)
                path = "out/" + Path(item["source"]).name
                assert (
                    test["files"][path] == item["tiff"]
                    and test["files"][path + batch.PROOF] == item["proof"]
                )
    signed = cut["signed"]
    assert len(set(signed["manifests"])) == 4 and signed["requests"] == 2
    assert set(signed["targets"]) == {batch.lotes.qa.V3, batch.lotes.qa.V4}
    for item in signed["targets"].values():
        batch.proofs(item["verification"])
        assert (
            len(bytes.fromhex(item["c2pa"])) == 32
            and item["manifest"] in signed["manifests"]
        )
    queue = read(folder / "hilos.json")
    assert queue["cli"] == current and queue["previous"] == previous
    expected = read(RUST / "rendimiento/results" / folder.name / "ensayo.json")["cases"]
    assert queue["cases"].keys() == expected.keys() and len(expected) == 39
    for name, row in queue["cases"].items():
        assert row["checked"] == expected[name]["checked"]
        assert row["rust"]["status"] == (
            2 if name in {"bad-path", "bad-report", "write-before-error"} else 0
        )
    print(
        folder.name,
        "· 39 políticas de rendimiento, 21 lotes completos y dos interrupciones con recuperación.",
    )


def explorer(folder, current):
    report = read(folder / "actual/prueba.json")
    earlier = read(OLD / "results" / folder.name / "actual/prueba.json")
    same = report.keys() - {"sizes", "cli", "desktop", "probe"}
    assert report.keys() == earlier.keys() and all(
        report[k] == earlier[k] for k in same
    )
    assert all(report[k] == current[k] for k in ["cli", "desktop"])
    assert (
        len(bytes.fromhex(report["probe"])) == 32
        and report["probe"] != current["desktop"]
    )
    rows = report["sizes"]
    assert len(rows) == 16
    for row, old in zip(rows, earlier["sizes"], strict=True):
        assert row.keys() == old.keys() and all(
            row[k] == old[k] for k in row.keys() - {"folder", "tree"}
        )
        assert row["hits"] == 18 and row["refresh"][2] >= row["needed"]
        px, py, pw, ph = row["page"]
        fx, fy, fw, fh = row["folder"]
        x, y, w, h = row["tree"]
        assert row["folder"][:3] == old["folder"][:3]
        assert (
            fh > 0
            and fx == x
            and fw == w
            and fy + fh <= y
            and h >= 260
            and x + w <= px + pw
            and y + h <= py + ph
        )
    for width in [215, 280, 450]:
        with Image.open(folder / "actual" / f"panel-{width}.png") as img:
            assert img.format == "PNG" and img.width == next(
                r["page"][2] for r in rows if r["index"] == width
            )
            img.verify()
    print(
        folder.name,
        "· Explorador actualizado por ratón y teclado en las 16 disposiciones de prueba.",
    )


def regression(folder, base, cli):
    win = folder.name == "windows"
    record = read(folder / "rutas.json")
    assert (record["before"], record["current"]) == (base, cli)
    cases = record["cases"]
    assert len(cases) == 25 and record["symlinks"]
    control = read(batch.OLD / "results" / folder.name / "rutas.json")["cases"]
    assert cases.keys() == control.keys()
    pairs = verified = exact = 0
    for name, case in cases.items():
        a, b = case["python"], case["rust"]
        exact += a == b
        expected = control[name]["rust"]
        assert not b["changed"] and b["status"] == expected["status"] == a["status"]
        assert (
            b.get("paths") == expected.get("paths")
            and b["stderr"] == expected["stderr"]
        )
        tiffs = {k: h for k, h in b["files"].items() if k.endswith(".tiff")}
        assert tiffs == {
            k: h for k, h in expected["files"].items() if k.endswith(".tiff")
        }
        pairs += len(tiffs)
        for proof in case.get("verified", []):
            assert proof["verified"] == ["rust", "python"] and len(proof["checks"]) == 2
            assert all(r["status"] == 0 for r in proof["checks"])
            for k in ("tiff", "audit", "proof"):
                assert proof["assets"][proof[k]] == b["files"][proof[k]]
            verified += 1
    assert (pairs, verified, exact) == (52, 15, 3 if win else 8)
    run = read(folder / "concurrencia.json")
    assert run["cli"] == cli and len(run["rounds"]) == 12
    assert (
        run["expected"]
        == read(batch.OLD / "results" / folder.name / "concurrencia.json")["expected"]
    )
    for row in run["rounds"]:
        built = row["before"].copy()
        assert len(row["results"]) == 4
        for name, r in row["results"].items():
            assert (
                not r["status"] and list(r["files"].values()) == run["expected"][name]
            )
            assert not built.keys() & r["files"].keys()
            built.update(r["files"])
        assert row["after"] == built
    print(
        folder.name,
        "· Regresión de 25 escenarios. Coincidencias completas con la beta",
        exact,
    )
    return len(cases) - exact


def clock(folder, cli):
    win = folder.name == "windows"
    data = read(folder / "reloj.json")
    assert data["cli"] == cli
    assert set(data["cases"]) == {"lote", "tiff", "auditoria", "simultaneos"} | (
        set() if win else {"simultaneos-caso"}
    )
    differences = 0
    total = 0
    for key, run in data["cases"].items():
        a, b, r = [run[k] for k in ("python", "rust", "replay")]
        assert a["status"] == b["status"] == r["status"] == 0
        assert a["files"].keys() == b["files"].keys() and b["files"] == r["files"]
        assert b["stdout"] == r["stdout"] and b["times"] == r["times"]
        assert len(b["files"]) == (7 if key.startswith("simultaneos") else 4)
        total += len(b["files"])
        noise = {"stderr": ["Matplotlib"]} if win and key == "simultaneos" else {}
        assert run["replay_diff"] == noise
        assert (b["stderr"] != r["stderr"]) == bool(noise)
        changed = {k for k, h in a["files"].items() if b["files"][k] != h}
        if changed:
            assert a["times"] != b["times"] and a["stdout"] != b["stdout"]
            assert set(run["python_diff"]) == set(noise) | changed | {"stdout"}
            for filename in ("out/batch_manifest.json", "stdout"):
                count = sum(name.endswith(batch.PROOF) for name in changed)
                assert count > 0
                assert (
                    run["python_diff"][filename] == [".entries[].proof_sha256"] * count
                )
            for filename in changed - {"out/batch_manifest.json"}:
                assert filename.endswith(batch.PROOF) and run["python_diff"][
                    filename
                ] == [
                    ".generated_at_utc",
                    ".signature.signed_payload_sha256",
                    ".signature.value",
                ]
            differences += 1
        else:
            assert run["python_diff"] == noise and a["stdout"] == b["stdout"]
    assert differences == (4 if win else 1)
    print(
        folder.name, "· Lotes repetidos con reloj de control. Archivos idénticos", total
    )


def keyboard(folder, keys):
    assert (
        keys["strict_exit"] == 1
        and keys["size"] == [1440, 900]
        and keys["scale"] == 1
        and keys["dpi"] == 96
    )
    assert (
        keys["screens"].keys()
        == keys["python"].keys()
        == keys["rust"].keys()
        == {"sesion", "ajustar", "cola"}
    )
    for name, info in keys["screens"].items():
        images = []
        for side in ("python", "rust"):
            stats = keys[side][name].copy()
            file = folder / "teclado" / (side + "-" + name + ".png")
            assert digest(file) == info[side] == stats.pop("png")
            assert stats == {"dialog": [535, 355, 350, 110], "title": "Info"}
            with Image.open(file) as img:
                assert img.format == "PNG" and list(img.size) == keys["size"]
                images.append(img.convert("RGB"))
        diff = ImageChops.difference(*images)
        r, g, b = diff.split()
        assert (
            sum(ImageChops.lighter(r, ImageChops.lighter(g, b)).histogram()[1:])
            == info["pixels"]
        )
        if name == "ajustar":
            assert list(diff.getbbox()) == info["bounds"] == [50, 176, 1436, 874]
            # Keep the whole image in the strict comparison. Separately
            # locate the two groups of changes and test the centre.
            assert diff.crop((0, 0, 285, 900)).getbbox() == (50, 176, 276, 284)
            assert diff.crop((285, 0, 1066, 900)).getbbox() is None
            panel = diff.crop((1066, 0, 1440, 900))
            assert panel.getbbox() == (0, 192, 370, 874)
            r, g, b = panel.split()
            assert (
                sum(ImageChops.lighter(r, ImageChops.lighter(g, b)).histogram()[1:])
                == {"deb1": 149630, "deb2": 149627}[folder.name]
            )
            assert info["pixels"] > 0
        else:
            assert (
                info["pixels"] == 0
                and info["bounds"] is None
                and diff.getbbox() is None
            )
    print(
        "Ubuntu · Ctrl+R abre el mismo diálogo en las tres pestañas. La captura de Ajustar difiere en el explorador y en el panel derecho."
    )


def install(root, package, archive, files):
    reports = []
    for name in ("deb1", "deb2"):
        folder = root / name
        data = read(folder / "result.json")
        assert (
            data["package"] == package["sha256"] and data["exercise"] == package["run"]
        )
        assert data["installed"]["query"] == "install ok installed 0.4.4~rust1 amd64"
        tree = data["installed"]["files"]
        assert len(tree) == 236 and len(data["installed"]["icons"]) == 8
        assert {
            k.removeprefix("/opt/probraw/"): v
            for k, v in tree.items()
            if k.startswith("/opt/probraw/")
        } == files
        for exe in ("probraw", "probraw-ui"):
            assert tree["/usr/bin/" + exe] == files[exe]
        assert (
            data["user_before"]
            == read(OLD / "results/linux/deb1/result.json")["user_before"]
        )
        assert data["user_after"] == {
            **data["user_before"],
            "resultado.tiff": package["run"]["editor"]["resultado.tiff"],
        }
        phases = ["--install", "--install", "--remove", "--install", "--purge"]
        for i, (kind, row) in enumerate(zip(phases, data["actions"], strict=True)):
            assert row["operation"] == kind and row["exit"] == 0 and not row["stderr"]
            assert row["user"] == data["user_after" if i else "user_before"]
        assert data["absent_after_purge"]
        assert data["keyboard"]["desktop"] == package["run"]["desktop"]
        keyboard(folder, data["keyboard"])
        reports.append(data)
    assert reports[0]["installed"] == reports[1]["installed"]
    if archive:
        assert installed_files(archive) == tree
        modes(archive, files)
    print(
        "Ubuntu · Dos ciclos completos de dpkg con 236 archivos y enlaces en cada instalación. Se conserva la discrepancia de Ctrl+R."
    )


def frames():
    for system, label, prefix in (
        ("windows", "Windows", ""),
        ("linux", "Ubuntu", "ubuntu/"),
    ):
        for size, shot in read(HERE / "results" / system / "visual.json").items():
            for key, pair in shot["windows"].items():
                yield (
                    label + " · Escritorio",
                    size,
                    key,
                    prefix + system + "/" + size + "/{}-" + key + ".png",
                    pair["python_sha256"],
                    pair["rust_sha256"],
                    pair["different_pixels"],
                )


def validate(system, hashes, packages):
    folder = HERE / "results" / system
    old = OLD / "results" / system
    win = system == "windows"
    filename = "probraw-ui" + (".exe" if win else "")
    payload, ancestor = [manifest(d / "payload.sha256") for d in (folder, old)]
    assert ancestor.keys() == payload.keys() and {
        k for k in ancestor if ancestor[k] != payload[k]
    } == {filename, "probraw" + (".exe" if win else "")}
    assert check(system, payload) == {
        **{k: [21, 13] for k in MANUALS},
        "LEEME.md": [2, 0],
    }
    records = read(folder / "packages.json")
    assert records.keys() == pkg.PACKAGES[system].keys()
    previous = next(iter(read(old / "packages.json").values()))["run"]
    current = {
        **previous,
        "manifest": digest(folder / "payload.sha256"),
        "desktop": payload[filename],
        "cli": payload["probraw" + (".exe" if win else "")],
    }
    assert len(payload) == current["files"] == (695 if win else 221)
    for kind, name in pkg.PACKAGES[system].items():
        assert records[kind] == {"sha256": hashes[name], "run": current}
        if packages and kind != "deb":
            pkg.prior.archive(RELEASE / name, payload)
    if win:
        from instalador import inspect

        installers = read(folder / "instalador.json")
        built = installers["original"]
        assert (
            built["installer"] == hashes[pkg.SETUP] and built["zip"] == hashes[pkg.WIN]
        )
        assert (
            built["files"] == len(payload) + 1
            and built["manifest"] == current["manifest"]
        )
        assert built["installer"] != installers["second"]["installer"]
        assert {**installers["second"], "installer": built["installer"]} == built
        if packages:
            assert (
                inspect(
                    RELEASE / pkg.WIN, RELEASE / pkg.SETUP, folder / "payload.sha256"
                )
                == built
            )
        print(
            "Windows · Bloque de datos del instalador reproducido desde el ZIP.",
            built["bytes"],
            "bytes.",
        )
    if not win:
        files = {**payload, "SHA256SUMS": current["manifest"]}
        if packages:
            pkg.debian(RELEASE / pkg.DEB, files, folder / "control")
        install(folder, records["deb"], RELEASE / pkg.DEB if packages else None, files)
        prior.account(folder)
    checks = read(folder / "pruebas.json")
    tests = checks["tests"]
    assert checks["clippy"] and len(tests) == len(set(tests)) == (59 if win else 60)
    assert sum(t.startswith("develop::outputs::tests::") for t in tests) == 3
    assert sum(t.startswith("batch::reservation_tests::") for t in tests) == (
        1 if win else 2
    )
    lines = checks["release"]
    assert "Native matches: 40/40 (20 successful, 20 expected errors)" in lines
    assert sum("all 4 files matched byte for byte" in line for line in lines) == 8
    assert sum("exact saved session" in line for line in lines) == 6
    assert (
        f"Standalone checks passed with {5 if win else 8} pinned libraries and 23 command switches"
        in lines
    )
    before = read(old / "pruebas.json")
    assert current["cli"] != previous["cli"] and before["release"] == lines
    assert set(before["tests"]) < set(tests) and len(before["tests"]) == 54
    assert all(
        k.startswith("usage::reports::tests::")
        for k in set(tests) - set(before["tests"])
    )
    desktop = read(folder / "escritorio.json")
    assert desktop["clippy"] and len(set(desktop["normal"])) == len(
        desktop["normal"]
    ) == (127 if win else 128)
    assert set(desktop["nef"]) == {
        "editor::profiles::tests::selected_raw_clipboard_preserves_target_measurements_and_source",
        "editor::transfer::tests::saved_raw_settings_keep_target_history_and_reject_a_changed_input",
    }
    assert not set(desktop["normal"]) & set(desktop["nef"])
    assert desktop == read(old / "escritorio.json")
    prev, cli = previous["cli"], current["cli"]
    paths(folder, prev, cli)
    reads(folder, prev, cli)
    timing(folder, cli)
    exports(folder, prev, cli)
    assert regression(folder, prev, cli) == (22 if win else 17)
    clock(folder, cli)
    explorer(folder, current)
    base.design(folder)
    return history.earlier.direct(folder)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packages", action="store_true")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    sources()
    hashes = manifest(HERE / "paquetes.sha256")
    previous = manifest(OLD / "paquetes.sha256")
    assert set(hashes) == set(previous)
    assert {k for k in previous if previous[k] != hashes[k]} == {
        pkg.WIN,
        pkg.LINUX,
        pkg.DEB,
        pkg.SETUP,
        lab.HTML,
    }
    if args.packages:
        pkg.prior.receipts(RELEASE, hashes)
    differences = [validate(s, hashes, args.packages) for s in ("windows", "linux")]
    assert differences == [5, 4]
    rows = list(frames())
    assert len(rows) == 96 and sum(not r[-1] for r in rows) == 16
    if args.packages:
        lab.viewer.check(RELEASE / lab.HTML, rows)
        lab.check_gallery(RELEASE / lab.HTML, HERE / "results")
        lab.galeria.render(RELEASE / lab.galeria.GALLERY)
        lab.pantallas.HERE = prior.OLD
        lab.pantallas.render(RELEASE / lab.pantallas.HTML)
    if args.strict and (any(differences) or any(row[-1] for row in rows)):
        print(
            "Pendientes de revisión las diferencias de salida, las rutas de destino, los mensajes y el diseño en Windows y Ubuntu."
        )
        return 1
    return 0


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O.")
    raise SystemExit(main())
