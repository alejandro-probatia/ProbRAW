"""Verify processing, recovery, signing, sessions and export. --strict counts all unresolved differences."""

import argparse
import hashlib
import sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUST = HERE.parent
sys.path[:0] = [str(RUST), str(RUST.parent)]
from ajustes import comprobar as panels
from aplicar import comprobar as actions
from camara import comprobar as cameras
from carpetas import comprobar as folders
from distribucion import comprobar as history
from grupos import comprobar as groups
from monitor import comparador as viewer

from rust.visor import comprobar as loaded

read = history.read
manifest = history.manifest
RELEASE = RUST / "target" / viewer.RELEASE


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def project(folder, run, win):
    current = read(folder / "proyecto.json")
    before = read(RUST / "sesiones" / "results" / folder.name / "inicial.json")
    assert current["cli"] == run["cli"] and current["probe"] != run["desktop"]
    assert (
        current["originals"] == before["originals"] and len(current["originals"]) == 8
    )
    for part in ["checks", "saved"]:
        assert (
            current[part]["python"] == before[part]["python"] == current[part]["rust"]
        )
        assert before[part]["rust"] != before[part]["python"]
    data = current["checks"]["rust"]
    assert (
        set(data)
        == set(current["screens"])
        == set(before["screens"])
        == set(viewer.SCREENS)
    )
    for label, record in data.items():
        first = label in ("abrir", "lista")
        assert len(record) == 20 and record["editable"] and not record["apply"]
        assert (record["threads"], record["compression"]) == (
            (5, "zstd") if first else (3, "zip")
        )
        assert record["name"] == "Estudio" and len(record["recent"]) == 1
        assert record["source"] == record["charts"] == record["folder"]
        assert record["source"].endswith("Toma ñ") and record["recipe"].endswith(
            "base.yml"
        )
        assert record["icc"].endswith("Perfil propio.icm")
        assert record["destination"].endswith("Sala uno" if first else "Exportar ñ")
        names = [row[0].replace("\\", "/").split("/")[-1] for row in record["items"]]
        assert names == ([] if label == "abrir" else ["01.TIF", "02.JpEg", "03.png"])
        screen = current["screens"][label]
        assert screen["dimensions"] == [[1440, 922 if win else 900]] * 2
        assert screen["pixels"] == 0 and screen["bounds"] is None
        original = before["screens"][label]
        assert (
            (
                original["dimensions"] == [[1440, 922], [1440, 900]]
                and original["pixels"] == -1
            )
            if win
            else original["pixels"] > 0
        )
    saved = current["saved"]["rust"]
    assert len(saved["state"]) == 8 and len(saved["queue"]) == 3
    assert saved["metadata"] == {
        "name": "Estudio",
        "illumination_notes": "D50",
        "capture_notes": "Óptica D50 · segunda toma",
    }
    assert [r["source"] for r in saved["queue"]] == [
        r[0] for r in data["cola"]["items"]
    ]
    report = read(folder / "tiff.json")
    assert report["probe"] == current["probe"] and report["cli"] == current["cli"]
    tests = report["results"]
    assert report["cpus"] > 0 and len(tests) == 30
    assert {(c["mode"], c["codec"], c["requested"]) for c in tests} == {
        (mode, codec, n)
        for mode in ("batch", "single")
        for codec in ("none", "lzw", "jpeg", "zip", "zstd")
        for n in (0, 1, 3)
    }
    hashes = {}
    for c in tests:
        compressed = c["codec"] != "none"
        expected = c["requested"] or None
        if c["mode"] == "batch":
            expected = (expected or report["cpus"]) if compressed else None
        assert c["workers"] == expected and c["proof"]
        assert c["strips"] > 1 if compressed else c["strips"] == 1
        assert (
            c["python"]
            == c["rust"]
            == hashes.setdefault((c["mode"], c["codec"]), c["rust"])
        )
    print(
        "5 estados de sesión, 100 valores, 30 TIFF y 30 verificaciones Proof correctos."
    )


def queue(folder, run):
    before = read(folder / "antes.json")
    current = read(folder / "cola.json")
    individual = read(folder / "individual.json")
    resume = read(folder / "reanudar.json")
    assert current["cli"] == resume["cli"] == run["cli"]
    assert current["probe"] == resume["probe"] != run["desktop"]
    assert current["probe"] != before["probe"]
    assert (
        before["different"]
        and sum(v["pixels"] > 0 for v in before["screens"].values()) == 7
    )
    assert len(before["files"]["rust"]) == 19 and len(before["files"]["python"]) == 5
    assert (
        sum(k.startswith("02_DRV/batch_manifest") for k in before["files"]["rust"]) == 3
    )
    assert sum("/_linear_audit/" in k for k in before["files"]["rust"]) == 5
    names = {"01-bien_v002.tiff", "03-nueva.tiff"}
    direct = {"02_DRV/" + item for item in names} | {"02_DRV/01-bien.tiff"}
    proofs = {f"02_DRV/{name}.probraw.proof.json" for name in names}
    timed = read(folder / "reloj.json")
    assert timed["cli"] == run["cli"] and timed["checks"] == current["checks"]
    assert timed["same_instants"] == timed["files"]["rust"]
    assert timed["emissions"].keys() == {"python", "rust"}
    for side, window in timed["emissions"].items():
        start, stop = (datetime.fromisoformat(window[n]) for n in ["start", "stop"])
        assert set(window["issued"]) == names
        stamps = [datetime.fromisoformat(window["issued"][n]) for n in sorted(names)]
        assert start <= stamps[0] <= stamps[1] <= stop
        assert all(timed["files"][side][k] == current["files"][side][k] for k in direct)
    for trial in [individual, current, timed]:
        assert trial["different"] == []
        assert trial["checks"]["python"] == trial["checks"]["rust"]
        assert list(trial["screens"]) == viewer.QUEUE
        for scene in trial["screens"].values():
            assert scene["dimensions"] == [[1440, 900]] * 2
            assert scene["pixels"] == 0 and scene["bounds"] is None
        a, b = trial["files"]["python"], trial["files"]["rust"]
        assert a.keys() == b.keys() == direct | proofs
        assert {k for k in a if a[k] != b[k]} == proofs
        assert (
            a["02_DRV/01-bien.tiff"] == before["files"]["python"]["02_DRV/01-bien.tiff"]
        )
        assert trial["tiffs"]["rust"] == trial["tiffs"]["python"]
        assert set(trial["tiffs"]["rust"]) == names
        for tiff in trial["tiffs"]["rust"].values():
            assert tiff["verified"] and tiff["icc"] and tiff["settings"]
            assert tiff["compression"] == 1 and tiff["software"] == "tifffile.py"
        fields = [
            ".generated_at_utc",
            ".signature.signed_payload_sha256",
            ".signature.value",
        ]
        if trial is individual:
            fields += [".signer.public_key_pem", ".signer.public_key_sha256"]
        assert trial["proof_differences"] == dict.fromkeys(names, fields)
    assert current["same_instants"] == current["files"]["rust"]
    states = current["checks"]["rust"]
    assert [int(states[k]["count"]) for k in viewer.QUEUE] == [4, 3, 3, 3, 1, 1, 0, 0]
    assert (
        states["mixta"]["session"]
        == states["reposo"]["session"]
        == states["recuperada"]["session"]
    )
    assert all(
        row[2:4] == ["error", [100, "Error"]] for row in states["mixta"]["queue"]
    )
    assert all(
        row[2:4] == ["error", [0, "Error"]] for row in states["recuperada"]["queue"]
    )
    assert states["invalida"]["prompts"] == [
        ["Info", "No hay archivos válidos para procesar en la cola."]
    ]
    assert states["vacia"]["prompts"] == [["Info", "No hay elementos en cola."]]
    assert not states["invalida-progress"] and not states["vacia-progress"]
    assert states["limpia"]["session"] == states["vacia"]["session"] == []
    assert states["reintento"]["tasks"] == [
        [str(n), "Procesar cola de revelado", "Completado", "OK"] for n in (1, 2)
    ]
    events = states["mixta-progress"]
    assert [e[1] for e in events] == ["queued"] * 2 + ["processing"] * 3 + [
        "done",
        "processing",
        "error",
    ]
    assert [e[2] for e in events] == [0, 0, 5, 35, 70, 100, 5, 100]
    assert [e[5] for e in events] == [0, 0, 2, 18, 35, 50, 52, 100]
    assert [e[2] for e in states["reintento-progress"]] == [0, 5, 35, 70, 100]
    stopped = resume["first"]["cancelar"]
    assert resume["first"]["antes"]["count"] == "2"
    assert stopped["tasks"][0][2] == "Cancelado"
    assert stopped["session"] == resume["next"]["reabrir"]["session"]
    assert len(stopped["session"]) == 1 and stopped["session"][0]["status"] == "pending"
    assert resume["next"]["terminar"]["session"] == []
    assert resume["sources_intact"] and resume["pixels_equal"]
    assert len(resume["before"]) == 2 and len(resume["after"]) == 4
    assert resume["before"].items() <= resume["after"].items()
    assert all(
        t["observed"]["remaining"] == 0
        for t in read(folder / "firmas.json")["tests"].values()
    )
    old = set(
        read(RUST / "sesiones" / "results" / folder.name / "checks.json")["cargo"][
            "uitest"
        ]
    )
    assert set(read(folder / "checks.json")["cargo"]["uitest"]) - old == {
        "editor::tests::leaving_a_folder_detaches_the_document_and_invalidates_its_frame",
        "editor::tests::revisiting_an_original_requires_the_same_bytes_recipe_and_color_space",
        "browser::tests::folders_are_not_photos_and_a_single_subfolder_is_not_a_project",
        "browser::tests::limit_only_applies_to_the_strip",
        "editor::profiles::tests::clipboard_preserves_destination_identity_and_other_settings",
        "editor::profiles::tests::saved_controls_do_not_copy_crop_and_keep_project_settings",
        "editor::cache::neighbour_tests::remembered_preview_is_scoped_to_source_content_and_display_settings",
        "delivery::settings::sidecar_tests::sidecar_keeps_pixel_bounds_before_normalized_crop",
        "editor::tests::raw_preview_uses_display_precision_without_quantizing_export",
        "geometry::tests::exported_region_records_full_sensor_pixels_and_signed_rotation",
        "session::development::tests::viewing_a_photo_applies_known_ids_and_leaves_existing_queue_alone",
        "session::cameras::tests::catalog_merges_path_variants_without_losing_status",
        "session::cameras::tests::catalog_normalizes_the_link_without_reassigning_the_queue",
        "session::cameras::tests::only_a_loaded_descriptor_can_reference_an_external_file",
        "editor::batch::direct::tests::manual_snapshot_without_a_session_keeps_chart_and_limits_crop_to_single_file",
        "editor::batch::direct::tests::reports_follow_input_order_even_if_workers_finish_in_reverse",
        "editor::profiles::tests::raw_profile_roundtrip_without_an_open_photo",
        "editor::profiles::tests::selected_raw_clipboard_preserves_target_measurements_and_source",
        "thumbnail::badges::tests::neutral_and_enabled_markers",
        "thumbnail::badges::tests::distinguish_camera_balance_from_fixed_and_only_render_active_adjustments",
        "editor::batch::tests::cancel_does_not_dispatch_another_photo_and_drains_progress",
        "editor::batch::tests::reserve_parallel_names_before_render_and_skip_existing_proofs",
        "session::development::tests::missing_recipe_uses_manifest_but_unreadable_recipe_stops_the_queue",
        "session::development::tests::only_a_recipe_masks_a_group_including_legacy_sidecars",
        "photo::queue::white_balance_tests::keep_a_deliberate_fixed_balance_and_camera_space",
        "tiff_threads::tests::per_file_limit_does_not_change_group_concurrency",
        "photo::queue::tests::neutral_controls_are_explicit_and_separate_from_the_recipe",
        "photo::queue::tests::saved_edits_and_extension_blocks_survive_queue_defaults",
        "session::queue::tests::missing_file_can_be_repaired_and_retried",
        "session::queue::tests::queue_completion_requires_current_snapshot_and_valid_indices",
        "session::queue::tests::only_completed_rows_are_retired_on_cancel_or_failure",
        "delivery::settings::tests::report_uses_applied_units_and_omits_inactive_curve_points",
    }
    print(
        "Cola verificada en 8 estados y 13 eventos. Dos TIFF exactos. Dos Proof distintos con relojes reales e idénticos al fijar los instantes."
    )
    return len(proofs)


def raw_queue(folder, run):
    before = read(folder / "raw0.json")
    current = read(folder / "raw.json")
    optional = read(folder / "audit.json")
    assert current["probe"] == optional["probe"] == read(folder / "cola.json")["probe"]
    assert current["cli"] == optional["cli"] == run["cli"]
    assert current["source_intact"] and before["source_intact"]
    assert optional["source_intact"] and optional["linked"]
    assert before["control_count"]["rust"] == [0, 0]
    assert not before["profile_relative"]["rust"]
    assert (
        ".process.render_settings.context.linear_audit_tiff"
        in before["proof_differences"]["01-bien_v002.tiff"]
    )
    assert current["control_count"] == {
        key: [6, 32] for key in ["python", "rust", "control"]
    }
    assert current["profile_relative"] == dict.fromkeys(
        ["python", "rust", "control"], True
    )
    assert (
        not current["different"]
        and current["checks"]["python"] == current["checks"]["rust"]
    )
    assert list(current["screens"]) == viewer.QUEUE
    assert all(
        v["pixels"] == 0 and v["dimensions"] == [[1440, 900]] * 2
        for v in current["screens"].values()
    )
    names = {"01-bien_v002.tiff", "03-nueva.tiff"}
    files = {"02_DRV/" + item for item in names} | {"02_DRV/01-bien.tiff"}
    proofs = {f"02_DRV/{name}.probraw.proof.json" for name in names}
    assert current["proof_differences"] == {
        key: [
            ".generated_at_utc",
            ".signature.signed_payload_sha256",
            ".signature.value",
        ]
        for key in names
    }
    for stamp in current["emissions"].values():
        start, stop = (datetime.fromisoformat(stamp[key]) for key in ["start", "stop"])
        assert set(stamp["issued"]) == names
        assert all(
            start <= datetime.fromisoformat(t) <= stop for t in stamp["issued"].values()
        )
    original, native = current["files"]["python"], current["files"]["rust"]
    assert original.keys() == native.keys() == files | proofs
    assert {k for k in native if native[k] != original[k]} == proofs
    assert current["same_instants"] == native
    assert current["tiffs"]["rust"] == current["tiffs"]["python"]
    assert set(current["tiffs"]["rust"]) == names
    assert all(t["verified"] and t["icc"] for t in current["tiffs"]["rust"].values())
    assert current["sidecar_differences"] == {
        "python": [".created_at", ".outputs[0].rendered_at", ".updated_at"],
        "control": [],
    }
    hashes = current["sidecars"]
    assert hashes["control"] == hashes["rust"] != hashes["python"]
    linear = "02_DRV/_linear_audit/01-bien_v002.scene_linear.tiff"
    assert (
        optional["files"].keys()
        == before["files"]["rust"].keys()
        == native.keys() | {linear, "02_DRV/batch_manifest.json"}
    )
    for path in files:
        assert native[path] == optional["files"][path] == before["files"]["rust"][path]
    assert optional["files"][linear] == before["files"]["rust"][linear]
    print(
        "NEF con ICC de sesión y 38 ajustes. TIFF idénticos. Dos Proof y un archivo auxiliar distintos con reloj real e idénticos con tiempos comunes. Auditoría opcional comprobada."
    )
    return len(proofs) + 1


def signing(folder, run):
    # This series predates the directory menu. Bind its signatures to the
    # specific adapter and binaries that produced these immutable results.
    provenance = read(RUST / "explorador/origen.json")
    assert (
        provenance["archive"]
        == "3dadf2a6921d6b85202828b3088afff1c2b448a44bd1d78b09974fa7e86da44b"
    )
    assert (
        digest(folder / "firmas.json")
        == provenance["observations"][f"results/{folder.name}/firmas.json"]
    )
    d = read(folder / "firmas.json")
    assert (d["cli_sha256"], d["desktop_sha256"]) == (run["cli"], run["desktop"])
    assert (
        d["source_sha256"]
        == provenance["previous"]["rust/desktop/src/widgets.cpp"]
        == "37f58a24c026299fa8523b6a72858286ae31313e9543f527bedae869e415a61c"
    )
    assert d["actions_sha256"] == digest(RUST / "signing/dialog.inc")
    assert set(d["tests"]) == {"local", "external"}
    for kind, test in d["tests"].items():
        observed = test["observed"]
        assert (
            test["originals_unchanged"]
            and test["stamps"] == 3
            and test["delegations"] == 0
        )
        assert (
            test["sidecar_outputs"] == 2
            and observed["row"] == "done"
            and observed["prefs_saved"]
        )
        assert (
            observed["masked"]
            and observed["inspected"]
            and not observed["window_shown"]
        )
        if kind == "external":
            assert test["secret_absent"] and observed["encrypted_proof"]
        assert set(test["outputs"]) == {"single.tiff", "raw.tiff", "batch/02.tiff"}
        for row in test["outputs"].values():
            assert row["c2pa"]["exit"] == row["proof"]["exit"] == 0


def check_release(system, hashes, packages):
    folder = HERE / "results" / system
    win = system == "windows"
    ext = ".exe" if win else ""
    payload = manifest(folder / "payload.sha256")
    results = read(folder / "packages.json")
    assert results.keys() == history.PACKAGES[system].keys()
    run = next(iter(results.values()))["run"]
    assert len(payload) == run["files"] == (678 if win else 208)
    assert (
        payload["probraw" + ext] == run["cli"]
        and payload["probraw-ui" + ext] == run["desktop"]
    )
    assert not any(
        n.lower().endswith((".py", ".pyc", ".pyd", ".pem", ".key", ".nef"))
        for n in payload
    )
    assert run["manifest"] == digest(folder / "payload.sha256")
    for kind, name in history.PACKAGES[system].items():
        assert results[kind] == {"sha256": hashes[name], "run": run}
        if packages:
            if kind == "deb":
                history.debian(
                    RELEASE / name,
                    {**payload, "SHA256SUMS": run["manifest"]},
                    folder / "control",
                )
            else:
                history.prior.archive(RELEASE / name, payload)
    if win:
        assert {r["OriginalFilename"] for r in read(folder / "resources.json")} == {
            "probraw-ui.exe",
            "probraw.exe",
        }
        if packages:
            exe = (RELEASE / history.SETUP).read_bytes()
            assert exe.startswith(b"MZ") and b"Inno Setup Setup Data (6.7.0)" in exe
    assert run["version"]["output"] == "probraw 0.4.4"
    assert run["gamut"]["counts"] == run["gamut"]["expected"]
    regression = read(folder / "regression.json")
    assert regression["cli"] == run["cli"] and regression["desktop"] == run["desktop"]
    tests = regression["tests"]
    assert len(tests) == 4 and all(test["exit"] == 0 for test in tests.values())
    assert (
        sum(
            "all 4 files matched byte for byte" in row
            for row in tests["rust/desktop/tests/verify.py"]["stdout"]
        )
        == 10
    )
    assert len(tests["rust/desktop/tests/sessions.py"]["stdout"]) == 6
    checks = read(folder / "checks.json")
    assert (
        "Native matches: 40/40 (20 successful, 20 expected errors)" in checks["build"]
    )
    assert len(set(checks["cargo"]["apptest"])) == 45
    assert len(set(checks["cargo"]["uitest"])) == (79 if win else 80)
    assert len(set(checks["cargo"]["identity"])) == 4
    assert (
        "identity::tests::simultaneous_first_use_has_a_single_complete_identity"
        in checks["cargo"]["identity"]
    )
    assert len(set(checks["cargo"]["striptest"])) == 9
    assert {
        "configured_concurrency_and_strip_order",
        "partial_codec_failure_is_not_published",
        "lossless_outputs_identical_across_thread_counts",
    } <= set(checks["cargo"]["striptest"])
    assert checks["clippy"] == dict.fromkeys(
        ["applint", "desktoplint", "corelint"], True
    )
    obligations = checks["obligations"]
    assert obligations["attested"] == obligations["waived"] == 0
    count = sum(obligations["uncovered"].values())
    print(
        system,
        f"{len(payload)} archivos. Rust Anything mantiene {count} entradas pendientes.",
    )
    assert (
        "missing_raw_in_mtf_is_an_io_error_and_creates_no_output"
        in checks["cargo"]["apptest"]
    )
    project(folder, run, win)
    count += queue(folder, run) + raw_queue(folder, run)
    assert (
        read(folder / "perfiles.json")["probe"] == read(folder / "cola.json")["probe"]
    )
    count += groups.check(folder, run["cli"], win)
    count += actions.check(folder, run["cli"])
    count += loaded.check(folder, run["cli"])
    count += panels.check(folder, run["cli"])
    count += folders.check(folder, run["cli"])
    for first in (True, False):
        raw = (
            read(RUST / "sesiones" / "results" / system / "ausente_antes.json")
            if first
            else read(folder / "ausente.json")
        )
        assert (raw["cli"] != run["cli"]) == first
        assert set(raw["results"]) == {"falta.NEF", "carpeta ausente/óptica.nef"}
        for r in raw["results"].values():
            assert r["exit"] == 2 and r["stdout"] == "" and r["outputs"] == []
            expected = r["python"]
            assert (
                expected
                == "ERROR: Fallo de decodificacion RAW con LibRaw/rawpy: b'Input/output error'"
                + ("\r\n" if win else "\n")
            )
            assert sum(r["rust"].values()) == 100
            if first and not win:
                assert set(r["rust"]) == {
                    expected,
                    expected.replace(
                        "Input/output error", "Image too big for processing"
                    ),
                }
            else:
                assert r["rust"] == {expected: 100}
    if not win:
        initial, *repeats = read(folder / "ausente_series.json")
        assert repeats == [raw] * 3 and initial["cli"] == run["cli"]
        assert initial["results"].keys() == raw["results"].keys()
        for path, case in raw["results"].items():
            reference = case["python"]
            if path == "falta.NEF":
                reference = reference.replace(
                    "Input/output error", "Image too big for processing"
                )
            assert initial["results"][path] == {**case, "python": reference}
        count += 1
        print(
            "Ubuntu · La referencia de falta.NEF dio un mensaje distinto en una de cuatro series. Rust mantuvo el mismo error en los 800 procesos de ambas rutas."
        )
    waits = read(folder / "reposo.json")
    assert set(waits) == set(viewer.SIZES)
    assert all(
        v["after"] == "Listo" and 0 <= v["wait_ms"] < 8100 for v in waits.values()
    )
    print(
        "Las dos rutas inexistentes conservan el error de referencia en los 200 procesos."
    )
    signing(folder, run)
    history.windows_and_qt(folder)
    for name, prev in [("before", "imagenes"), ("base", "distribucion")]:
        file = name + ".json"
        assert digest(folder / file) == digest(RUST / prev / "results" / system / file)
    count += history.diagnostics(folder, run) + history.credentials(folder, run)
    count += history.history.execution(folder, system, run["cli"], run["desktop"])
    previous = read(folder / "anterior.json")
    current = read(folder / "images.json")
    if win:
        # Keep the unsuccessful first independent execution as well as the
        # complete retry. Matching timestamps do not explain this difference.
        first_batch = read(folder / "contencion.json")
        incident = read(folder / "contencion_error.json")
        label = "lote-sin-exiftool"
        assert incident["command"] == label
        repeated = read(folder / "repeticion_visor.json")
        assert repeated["cli"] == first_batch["cli"] != current["cli"]
        assert repeated["desktop"] == first_batch["desktop"] != current["desktop"]
        assert first_batch["inputs"] == repeated["inputs"] == current["inputs"]
        assert read(folder / "inventario_visor.json")["cli"] == repeated["cli"]
        for side in ("python", "rust"):
            result = repeated["commands"][label][side]
            assert result["code"] == 0 and len(result["files"]) == 20
        a, b = (first_batch["commands"][label][side] for side in ["python", "rust"])
        msg = incident["stderr"].encode("utf-8")
        assert hashlib.sha256(msg).hexdigest() == a["stderr"]
        assert b"[Errno 13] Permission denied" in msg and b"sRGB.icm" in msg
        assert a["code"] == 2 and b["code"] == 0
        assert len(a["files"]) == 17 and len(b["files"]) == 20
        assert set(b["files"]) - set(a["files"]) == {
            label + "/" + name
            for name in (
                "batch_manifest.json",
                "carta.tiff",
                "carta.tiff.probraw.proof.json",
            )
        }
        assert not first_batch["control"][label]["differences"]
        for side in ["python", "rust"]:
            result = current["commands"][label][side]
            assert result["code"] == 0 and len(result["files"]) == 20
        print(
            "Primer lote de Windows sin ExifTool. Python devolvió 2 y Rust 0. En la repetición ambos generaron los 20 archivos."
        )
        count += 1
        blocked = read(folder / "contencion_camara.json")
        record = read(folder / "contencion_camara_error.json")
        camera_release = read(folder / "edicion_camara.json")
        assert (
            camera_release["source_sha256"]
            == "a18acee1670e7a7cea8169d146602d2ff166224cbbb369aca2996751c4c95953"
            and digest(folder / "contencion_camara.json")
            == camera_release["evidence"]["contencion_camara"]
            and blocked["cli"] == camera_release["cli"]
            and blocked["desktop"] == camera_release["desktop"]
        )
        assert blocked["inputs"] == current["inputs"] and record["command"] == "lote"
        message = record["stderr"].encode("utf-8")
        py = blocked["commands"]["lote"]["python"]
        rs = blocked["commands"]["lote"]["rust"]
        assert hashlib.sha256(message).hexdigest() == py["stderr"]
        assert b"[Errno 13] Permission denied" in message and b"sRGB.icm" in message
        assert py["code"] == 2 and rs["code"] == 0 and len(py["files"]) == 17
        assert set(rs["files"]) - set(py["files"]) == {
            "lote/" + n
            for n in (
                "batch_manifest.json",
                "carta.tiff",
                "carta.tiff.probraw.proof.json",
            )
        }
        assert not blocked["control"]["lote"]["differences"]
        for side in ("python", "rust"):
            trial = current["commands"]["lote"][side]
            assert trial["code"] == 0 and len(trial["files"]) == 20
        count += 1
        print(
            "Windows · Denegación intermitente al escribir sRGB.icm desde Python. El lote completo y su inventario se comprobaron en una segunda carpeta."
        )
        failures = read(folder / "cierre_referencia.json")
        assert len(failures) == 2
        for crash, (attempt, photos, result) in zip(
            failures,
            [("directa", 12, "acciones"), ("doble/control", 4, "paralelo")],
            strict=True,
        ):
            assert crash["attempt"] == attempt and crash["images"] == photos
            assert crash["result"] == result
            assert crash["retry_sha256"] == digest(folder / (result + "_ajustes.json"))
            assert crash["app"] == "python.exe" and crash["module"] == "Qt6Core.dll"
            assert crash["status"] == "c0000409"
            assert crash["error"] == "AssertionError: ('python', 3221226505, b'')"
            for key in ["log_sha256", "snapshot_sha256"]:
                assert len(bytes.fromhex(crash[key])) == 32
            delay = datetime.fromisoformat(crash["event_at"]) - datetime.fromisoformat(
                crash["written_at"]
            )
            assert 0 < delay.total_seconds() < 1
        print(
            "Dos cierres fallidos de la referencia Python en Windows. Las repeticiones generaron informes completos."
        )
        count += len(failures)
    packaged = read(folder / "images_paquete.json")
    assert packaged["inputs"] == current["inputs"]
    assert packaged["editor"] == current["editor"]
    assert packaged["cli"] == run["cli"] and packaged["desktop"] == run["desktop"]
    assert packaged["commands"].keys() == current["commands"].keys()
    packaged_battery = read(folder / "battery_paquete.json")
    assert packaged_battery["cli_sha256"] == run["cli"]
    assert packaged_battery["desktop_sha256"] == run["desktop"]
    assert {k: v["exit"] for k, v in packaged_battery["tests"].items()} == {
        "proof": 0,
        "builder": 1,
        "icc": 1,
        "args": 0,
        "batch": 0,
    }
    assert packaged_battery["tests"]["builder"]["cases"] == 5
    count += 2
    for label, item in packaged["commands"].items():
        py, native = item["python"], item["rust"]
        assert (
            py["code"] == native["code"] == current["commands"][label]["rust"]["code"]
        )
        assert py["stderr"] == native["stderr"]
        assert py["files"].keys() == native["files"].keys()
        if win and label == "info-sin-exiftool":
            assert item["differences"] == ["stdout"]
            assert (
                native
                == packaged["commands"]["info"]["python"]
                == packaged["commands"]["info"]["rust"]
            )
            assert py == current["commands"][label]["python"]
            delta = read(folder / "exiftool.json")
            assert (
                delta["without"] == py["stdout"]
                and delta["bundled"] == native["stdout"]
            )
            assert delta["differences"] == {"dimensions": [None, [720, 480]]}
        elif label in packaged["control"]:
            replay = packaged["control"][label]
            if win and label == "lote-sin-exiftool":
                fields = read(folder / "exiftool.json")["fields"]
                assert set(fields) == set(replay["differences"]) and len(fields) == 8
                for file, delta in fields.items():
                    if file in ("stdout", "lote-sin-exiftool/batch_manifest.json"):
                        assert delta == [
                            f".entries[{n}].proof_sha256" for n in range(6)
                        ]
                    else:
                        assert file.endswith(".tiff.probraw.proof.json")
                        assert delta == [
                            ".camera_metadata.dimensions",
                            ".signature.signed_payload_sha256",
                            ".signature.value",
                        ]
                assert (
                    replay["python"]["code"] == native["code"]
                    and replay["python"]["stderr"] == native["stderr"]
                )
                assert replay["python"]["files"].keys() == native["files"].keys()
                assert {
                    k
                    for k, v in native["files"].items()
                    if v != replay["python"]["files"][k]
                } == set(fields) - {"stdout"}
            else:
                assert not replay["differences"]
                for field in ("code", "stderr", "stdout", "files"):
                    assert replay["python"][field] == native[field]
            for field in ("code", "stderr", "stdout", "files"):
                assert replay["rust"][field] == native[field]
            for key, sha in native["files"].items():
                if key.endswith((".tiff", ".tif")):
                    assert (
                        py["files"][key]
                        == sha
                        == current["commands"][label]["rust"]["files"][key]
                    )
        else:
            assert py == native and not item["differences"]
    series = [
        (previous, 37 if win else 38, "arbol_antes.json"),
        (current, 36 if win else 37, "arbol.json"),
        (packaged, 35 if win else 38, "arbol_paquete.json"),
    ]
    if win:
        common = read(folder / "exiftool_comun.json")
        for field in ("cli", "desktop", "inputs", "editor"):
            assert common[field] == packaged[field]
        assert common["commands"].keys() == packaged["commands"].keys()
        for label, pair in common["commands"].items():
            py, rs = pair["python"], pair["rust"]
            assert (
                py["code"] == rs["code"] == packaged["commands"][label]["rust"]["code"]
            )
            if label in common["control"]:
                assert not common["control"][label]["differences"]
                assert all(
                    common["control"][label]["rust"][k] == rs[k]
                    for k in ("files", "stderr", "stdout", "code")
                )
                for item, sha in rs["files"].items():
                    if item.endswith((".tiff", ".tif")):
                        assert (
                            sha
                            == py["files"][item]
                            == packaged["commands"][label]["rust"]["files"][item]
                        )
            else:
                assert py == rs and not pair["differences"]
        assert (
            common["commands"]["info-sin-exiftool"]["python"]
            == packaged["commands"]["info"]["rust"]
        )
        series.append((common, 36, "arbol_comun.json"))
        count += 3
        print(
            "Windows · Con la misma copia de ExifTool se obtienen las dimensiones del JPEG y coinciden los tres lotes con horas comunes."
        )
    for record, expected, inventory in series:
        assert len(record["commands"]) == 39
        assert (
            sum(c["python"] == c["rust"] for c in record["commands"].values())
            == expected
        )
        assert len(record["control"]) == 3
        layout = read(folder / inventory)
        if record is packaged:
            count += 39 - expected
            print(
                f"Paquete extraído · {expected}/39 salidas exactas. Se conservan las diferencias en las pruebas de las herramientas incluidas."
            )
        assert layout["cli"] == record["cli"]
        assert layout["trees"].keys() == record["control"].keys()
        for label, check in record["control"].items():
            tree = layout["trees"][label]
            assert tree["python"] == tree["rust"] == tree["control"]
            assert tree["control"]["files"] == sorted(check["python"]["files"])
            for side, case in (("python", "control"), ("rust", "rust")):
                assert (
                    check[side].get("directories", tree[case]["directories"])
                    == tree[case]["directories"]
                )
            if record is packaged and win and label == "lote-sin-exiftool":
                # Both trees are intact. The precise content differences are
                # verified above and counted separately from the common tool run.
                assert len(check["differences"]) == 8
                continue
            # The control script records subdirectories only for direct runs.
            # Compare the on-disk inventory as well as both recorded payloads.
            assert {
                **check["python"],
                "directories": tree["control"]["directories"],
            } == {**check["rust"], "directories": tree["rust"]["directories"]}
    assert previous["desktop"] != current["desktop"]
    if not win:
        assert read(folder / "general.json")["desktop"] == run["desktop"]
        keys = read(folder / "teclado.json")
        assert keys["desktop"] == run["desktop"]
        assert keys["size"] == [1440, 900] and keys["scale"] == 1 and keys["dpi"] == 96
        assert keys["python"] == keys["rust"]
        assert (
            set(keys["screens"]) == set(keys["rust"]) == {"sesion", "ajustar", "cola"}
        )
        assert len({k["png"] for k in keys["rust"].values()}) == 3
        for key, row in keys["screens"].items():
            dialog = keys["rust"][key]
            assert dialog["title"] == "Info" and dialog["dialog"] == [
                535,
                355,
                350,
                110,
            ]
            assert (
                row["python"] == row["rust"] == dialog["png"]
                and row["pixels"] == 0
                and row["bounds"] is None
            )
    return count + cameras.check(folder, run["cli"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packages", action="store_true")
    parser.add_argument("--strict", action="store_true")
    opts = parser.parse_args()
    for folder in [
        HERE,
        RUST / "sesiones",
        RUST / "lectura",
        RUST / "configuracion",
        RUST / "distribucion",
        RUST / "imagenes",
        RUST / "muestras",
        RUST / "opciones",
        RUST / "perfiles",
        RUST / "interaccion",
        RUST / "mediciones",
        RUST / "plataformas",
    ]:
        history.prior.receipts(folder, manifest(folder / "SHA256SUMS"))
    history.prior.receipts(RUST.parent, read(HERE / "sources.json"))
    hashes = manifest(HERE / "paquetes.sha256")
    assert set(hashes) == {
        history.WIN,
        history.SETUP,
        history.LINUX,
        history.DEB,
        viewer.VIEWER,
    }
    if opts.packages:
        history.prior.receipts(RELEASE, hashes)
        viewer.check(RELEASE / viewer.VIEWER)
    pending = sum(
        check_release(name, hashes, opts.packages) for name in ("windows", "linux")
    )
    rows = list(viewer.records())
    navigation = list(viewer.folder_records())
    assert len(navigation) == 196 and rows[: len(navigation)] == navigation
    assert sum(row[-1] != 0 for row in navigation) == 58
    rows = rows[len(navigation) :]
    print(
        "Carpetas · 138 de 196 parejas RGB idénticas. Hay 26 diferencias previas, 12 de duración y 20 en rutas largas incluidos los controles."
    )
    camera = list(viewer.camera_records())
    assert len(camera) == 188 and rows[: len(camera)] == camera
    assert sum(row[-1] != 0 for row in camera) == 30
    assert sum(" · RGB de cámara · " in row[0] for row in camera) == 64
    assert all(not row[-1] for row in camera if " · RGB de cámara · " in row[0])
    rows = rows[len(camera) :]
    print(
        "Cámara · 158 de 188 comparaciones RGB idénticas. Las 30 diferencias se concentran en la duración del ajuste. Se incluyen controles y dos repeticiones adicionales de Windows."
    )
    before = [r for r in rows if " · Antes" in r[0]]
    assert len(before) == 16 and sum(r[-1] > 0 for r in before) == 14
    rows = [r for r in rows if " · Antes" not in r[0]]
    prior = [r for r in rows if " · Histórico · " in r[0]]
    assert len(prior) == 32
    assert [(r[2], r[-1]) for r in prior if r[-1]] == [
        ("procesar", 13810),
        ("reposo", 13810),
        ("volver", 11574),
    ]
    rows = [r for r in rows if " · Histórico · " not in r[0]]
    trials = [r for r in rows if " · Ensayo · " in r[0]]
    assert len(trials) == 36 and sum(r[-1] > 0 for r in trials) == 32
    rows = [r for r in rows if " · Ensayo · " not in r[0]]
    initial_preview = [r for r in rows if " · Inicio visor · " in r[0]]
    assert len(initial_preview) == 20 and all(r[-1] > 0 for r in initial_preview)
    rows = [r for r in rows if " · Inicio visor · " not in r[0]]
    initial_panels = [r for r in rows if " · Inicio paneles · " in r[0]]
    assert len(initial_panels) == 46 and sum(r[-1] > 0 for r in initial_panels) == 42
    rows = [r for r in rows if " · Inicio paneles · " not in r[0]]
    startup = [r for r in rows if " · Orden de carpetas" in r[0]]
    assert len(startup) == 12 and [(r[2], r[-1]) for r in startup if r[-1]] == [
        ("inicio", 6782)
    ]
    rows = [r for r in rows if " · Orden de carpetas" not in r[0]]
    assert len(rows) == 290
    differences = sum(r[-1] != 0 for r in rows)
    print(
        f"{len(rows) - differences}/{len(rows)} parejas de la regresión general idénticas. En una repetición adicional coinciden 11/12. Histórico con 14 diferencias en la cola, 3 en la primera ejecución simultánea, 32 al aplicar directamente, 20 al revelar desde el visor y 42 en los perfiles de ajuste."
    )
    core = read(RUST / "sesiones" / "results/core.json")
    assert core["diff"] == ["comparison: exact", "488/488 cases match"]
    assert core["fuzz"][-1].startswith("285/285 fresh cases match")
    assert core["gate"][-1] == "Gate passed."
    assert any(
        "34 fresh and 100 perturbed inputs match" in item for item in core["gate"]
    )
    units = read(RUST / "units.json")
    assert len(units["units"]) == 18 and units["exact"] == 11942
    print(
        "Integridad verificada. Siguen abiertas la equivalencia estricta y la ejecución en macOS."
    )
    return int(
        opts.strict and bool(pending or differences or "macos" not in history.PACKAGES)
    )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O")
    sys.exit(main())
