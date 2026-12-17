"""Comprueba los resultados conservados, incluidas las diferencias deliberadas."""

import json

from .escenarios import cases


def read(path):
    return json.loads(path.read_bytes())


def regression(folder, cli):
    win = folder.name == "windows"
    report = read(folder / "consola.json")
    assert report["clippy"] and report["nef"] == [
        "real_nef_matches_reference_output_and_audit"
    ]
    tests = set(report["normal"])
    assert len(tests) == len(report["normal"]) == (88 if win else 89)
    assert {
        "roi::tests::invalid_regions_have_actionable_errors",
        "roi::tests::region_uses_reference_rounding_for_display_and_source_values",
        "roi::tests::cache_never_replaces_the_input_or_request",
        "performance::tests::policy_and_report_must_be_distinct_before_saving",
        "usage::tests::native_options_preserve_leading_hyphens_and_do_not_swallow_switches",
        "calibration::tests::invalid_recipe_is_rejected_before_writing_either_file",
    } <= tests
    for name, count in (("arguments", 1492), ("processes", 32)):
        data = read(folder / (name + ".json"))
        assert data["cli_sha256"] == cli
        rows = data["tests"]
        assert len(rows) == count
        if name == "processes":
            rows = rows.values()
        else:
            assert len({(r["columns"], *r["args"]) for r in rows}) == count
        assert all(
            r["python"] == r["rust"] and r["rust"]["exit"] in (0, 2) for r in rows
        )


def verify_regions(rows):
    regions = {
        name: r["rust"]["region"] for name, r in rows.items() if "region" in r["rust"]
    }
    assert len(regions) == 11
    for name, region in regions.items():
        assert region == rows[name]["python"]["region"]
        meta = region["meta"]
        assert len(region["pixels"]) == 64 and meta["analysis_dimensions"] == [24, 16]
        x, y, w, h = meta["padded_roi"]
        dx, dy, dw, dh = meta["relative_roi"]
        assert 0 <= x < x + w <= 24 and 0 <= y < y + h <= 16
        assert 0 <= dx < dx + dw <= w and 0 <= dy < dy + dh <= h
        assert [x + dx, y + dy, dw, dh] == meta["analysis_roi"]
    for k, expected in {
        "normal": [3, 4, 10, 9],
        "numeros": [2, 1, 4, 4],
        "unicode": [0, 8, 12, 8],
        "limites": [0, 7, 17, 9],
        "fraccion": [2, 0, 4, 6],
        "escala": [6, 4, 10, 8],
        "esquina": [23, 15, 1, 1],
    }.items():
        assert regions["mtf-" + k]["meta"]["analysis_roi"] == expected
    assert regions["mtf-extension-distinta"] == regions["mtf-sin-extension"]
    assert (
        regions["mtf-temporal"] == regions["mtf-sustitucion"] == regions["mtf-normal"]
    )
    assert regions["mtf-unicode"]["meta"]["source_key"] == "óptica ñ 📷"


def scenarios(folder, previous, current):
    win = folder.name == "windows"
    log = read(folder / "pruebas.json")
    assert log["before"] == previous and log["cli"] == current
    plan, rows = log["plan"], log["cases"]
    assert plan == cases("win32" if win else "linux")
    assert rows.keys() == plan.keys() and len(rows) == 79
    conflicts = {k for k, p in plan.items() if p.get("protect")}
    assert len(conflicts) == 12
    assert sum(row["before"]["status"] == 125 for row in rows.values()) == 47
    assert sum(row["before"] == row["python"] for row in rows.values()) == 24
    differences = set()
    for name, row in rows.items():
        a, b, c = [row[k] for k in ("python", "before", "rust")]
        assert a["inputs"] == b["inputs"] == c["inputs"]
        assert c["status"] in (0, 2)
        assert c["directories"] == a["directories"] or name in conflicts
        if a != c:
            differences.add(name)
        if name in conflicts:
            assert a["status"] == b["status"] == 0 and a["changes"] and b["changes"]
            assert c["status"] == 2 and not c["changes"] and not c["outputs"]
            assert (
                "La salida coincide" in c["error"] and "nueva" not in c["directories"]
            )
        elif name == "no-finito":
            assert a["status"] == 0 and a["nan_files"] == [
                "calibrada.json",
                "perfil.json",
            ]
            assert c["status"] == 2 and "libraw_bright" in c["error"]
            assert not c["changes"] and not c["outputs"]
        elif name == "mtf-temporal":
            assert a["changes"]["antes.npz.tmp"] is None
            assert c["changes"] == {"antes.npz": a["changes"]["antes.npz"]}
        elif name == "mtf-directorio":
            assert c["status"] == a["status"] == 2 and not c["outputs"]
            assert set(a["outputs"]) == {"carpeta.tmp"}
        else:
            assert c["status"] == a["status"] and c["changes"] == a["changes"]
            assert c["outputs"].keys() == a["outputs"].keys()
    assert differences == conflicts | {
        "no-finito",
        "mtf-temporal",
        "mtf-directorio",
        "check-c2pa-repetida",
        "check-c2pa-espacio",
    } | ({"meta-espacio", "meta-igual"} if win else set())
    verify_regions(rows)
    print(
        folder.name,
        "· 79 casos, 47 códigos 125 anteriores y ninguno actual. Coincidencias de 24 a",
        79 - len(differences),
    )
    return len(differences)


def direct(folder):
    win = folder.name == "windows"
    rows = read(folder / "direct.json")
    assert len(rows) == 91
    diff = set()
    tiffs = 0
    for k, v in rows.items():
        a, b = v["python"], v["rust"]
        assert a["status"] == b["status"] and b["status"] in (0, 2)
        assert (
            a["changed"] == b["changed"] == []
            and a["outputs"].keys() == b["outputs"].keys()
        )
        assert a["stderr"] == b["stderr"]
        if a != b:
            diff.add(k)
        for path, sha in b["outputs"].items():
            if path.lower().endswith((".tif", ".tiff")):
                assert a["outputs"][path] == sha
                tiffs += 1
    assert diff == {"ext-tune", "ext-tune-write", "ext-cgats", "ext-check-c2pa"} | (
        {"ext-meta-signed"} if win else set()
    )
    fields = read(folder / "campos.json")
    for key in ["meta-espacio", "meta-igual"]:
        assert fields[key] == (
            ["exif_gps.all.File:FileAccessDate", "exif_gps.groups.File.FileAccessDate"]
            if win
            else []
        )
    for key in [
        "check-c2pa-espacio",
        "check-c2pa-repetida",
        "ext-check-c2pa/report.json",
    ]:
        assert fields[key] == [
            "module_path",
            "native_libraries" if win else "native_libraries[0]",
        ]
    if win:
        order = fields["ext-meta-signed/meta.json"]
        assert len(order) == 1 and order[0].endswith("parameters.<orden>")
    assert fields["ext-cgats/chart.ti3"] == ["CREATED"]
    assert "active_policy.mode" in fields["ext-tune/policy.json"]
    assert (
        fields["ext-tune-write/result.json"]
        == fields["ext-tune-write/local/policy.json"]
        == (
            ["generated_at"]
            if win
            else ["generated_at", "hardware.available_memory_bytes"]
        )
    )
    assert tiffs >= 10
    print(
        folder.name,
        "· 91 recorridos, coinciden",
        91 - len(diff),
        "y los",
        tiffs,
        "TIFF. Diferencias en",
        sorted(diff),
    )
    return len(diff)


def repetitions(folder, cli):
    saved = read(folder / "repeticion.json")
    assert saved["cli"] == cli and saved["cases"].keys() == {
        "meta-igual",
        "meta-espacio",
        "ext-meta-signed",
    }
    for name, rows in saved["cases"].items():
        assert len(rows) == 4
        unstable = name == "ext-meta-signed" and folder.name == "windows"
        for row in rows:
            a, b = row["python"], row["rust"]
            assert a["exit"] == b["exit"] == 0 and a["stderr"] == b["stderr"]
            if unstable:
                assert (
                    a["file"] != b["file"]
                    and a["stdout"] != b["stdout"]
                    and row["fields"]
                )
                assert all(k.endswith("parameters.<orden>") for k in row["fields"])
            else:
                assert a == b and not row["fields"]
        assert (
            len({r[side]["values"] for r in rows for side in ("python", "rust")}) == 1
        )
        for engine in ("python", "rust"):
            assert len({r[engine]["in_order"] for r in rows}) == (4 if unstable else 1)
            assert len({r[engine]["file"] for r in rows}) == (4 if unstable else 1)
    print(
        folder.name,
        "· 8/8 informes repetidos con fecha de acceso controlada. C2PA firmado,",
        "cuatro órdenes por motor." if folder.name == "windows" else "4/4 idénticos.",
    )
