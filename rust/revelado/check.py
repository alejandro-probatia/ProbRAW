"""Differential Lab workflow. Both UIs use the same isolated image and profile."""

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from probe import RUST, PROBE

sys.path.insert(0, str(RUST / "desktop/tests"))
import layout
from PySide6 import QtCore, QtWidgets, QtTest
from PIL import Image
import numpy as np

failures = []
reference_layout = layout.reference
checkpoints = ("five", "edited", "refreshed")
points = ((2, 31, 31), (4, 0, 0), (1, 231, 150), (0, 719, 479), (3, 90, 60))


def write(folder, label, obj):
    (folder / f"{label}.json").write_text(
        json.dumps(obj, indent=2, ensure_ascii=False), encoding="utf-8"
    )


def read(folder, label):
    return json.loads((folder / f"{label}.json").read_bytes())


def reference_progress():
    # Exercise the reference mixin with a controlled clock, separately from
    # actual loads. Do not replace the clock or progress panel in the app.
    from probraw.ui.window import preview_load
    from types import SimpleNamespace
    from unittest.mock import patch

    class Probe(preview_load.PreviewLoadMixin):
        tr = staticmethod(str)
        values = None

        def _preview_load_estimate_seconds(self, *_):
            return 2.0

        def _record_preview_load_timing(self, _):
            pass

        def _set_global_operation_progress(self, owner, text, **kw):
            assert owner == "preview"
            self.values = [
                text, kw["time_text"], kw["phase_text"],
                kw["minimum"], kw["maximum"], kw["value"],
            ]

        def _reset_global_operation_progress(self, **kw):
            pass

    result = []
    probe = Probe()
    for ok in (True, False):
        with patch.object(preview_load, "time", SimpleNamespace(perf_counter=lambda: now)):
            now = 0.0
            probe._start_preview_load_progress(Path("Carta.tiff"), False, 0)
            for now in (0.0, 0.5, 1.5, 3.2):
                probe._update_preview_load_progress_status()
                result.append(probe.values)
            probe._finish_preview_load_progress(
                success=ok, elapsed_seconds=now,
                detail=("Vista previa cargada: " if ok else "Error de vista previa: ") + "Carta.tiff"
            )
            result.append(probe.values)
    return result


def inspect_controls(window, folder, label):
    out = []
    for w in window.findChildren(QtWidgets.QWidget):
        if not w.isVisible():
            continue
        if isinstance(
            w, (QtWidgets.QAbstractButton, QtWidgets.QLabel, QtWidgets.QLineEdit)
        ):
            v = w.text()
        elif isinstance(w, QtWidgets.QComboBox):
            v = w.currentText()
        else:
            v = ""
        p = w.mapTo(window, QtCore.QPoint())
        out.append(
            [
                p.x(),
                p.y(),
                w.width(),
                w.height(),
                w.metaObject().className(),
                v[:160],
                w.isEnabled(),
            ]
        )
    write(folder, label, sorted(out))


def reference(window, folder, demo, width, height):
    rects, buffers = reference_layout(window, folder, demo, width, height)
    window.right_workflow_tabs.setCurrentIndex(0)
    window.main_tabs.setCurrentIndex(1)
    QtTest.QTest.qWait(240)
    window.chk_compare.setChecked(True)
    QtTest.QTest.qWait(550)
    assert (
        window.image_result_compare.isVisible()
        and window.image_original_compare.isVisible()
    )
    assert window.grab().save(str(folder / "pythonsamples_ab.png"))
    window.chk_compare.setChecked(False)
    window.right_workflow_tabs.setCurrentIndex(1)
    QtTest.QTest.qWait(550)
    graph = window.tone_curve_editor
    parent = graph.parentWidget()
    while parent and not isinstance(parent, QtWidgets.QScrollArea):
        parent = parent.parentWidget()
    assert parent and parent.widget()
    parent.verticalScrollBar().setValue(
        graph.mapTo(parent.widget(), QtCore.QPoint()).y() - 30
    )
    QtTest.QTest.qWait(180)
    assert not graph.visibleRegion().isEmpty()
    assert window.grab().save(str(folder / "pythonsamples_curve.png"))
    parent.verticalScrollBar().setValue(0)
    window.right_workflow_tabs.setCurrentIndex(0)
    QtTest.QTest.qWait(240)
    inspect_controls(window, folder, "py_a")
    window.left_tabs.setCurrentIndex(1)
    window.btn_color_picker.click()
    for _ in range(160):
        QtTest.QTest.qWait(90)
        if window._color_picker_source_is_real_pixels():
            break
    assert window._color_picker_source_is_real_pixels(), (
        window.statusBar().currentMessage()
    )
    QtTest.QTest.qWait(330)
    assert window.analysis_tabs.currentIndex() == 3
    inspect_controls(window, folder, "py_b")
    write(folder, "python_picker", {"status": window.statusBar().currentMessage()})
    assert window.grab().save(str(folder / "pythonsamples_empty.png"))

    def table(t):
        return [
            [t.item(i, j).text() for j in range(t.columnCount())]
            for i in range(t.rowCount())
        ]

    def capture(label):
        write(
            folder,
            "python_" + label,
            dict(
                table=table(window.color_samples_table),
                summary=table(window.color_sample_group_table),
                message=window.label_color_picker.text(),
                data=window._color_picker_samples_state(),
            ),
        )

    # Run the same task and success callback inline to make deterministic checkpoints.
    window._start_background_task = lambda label, task, success: success(task())
    for i, (index, x, y) in enumerate(points):
        if i == 2:
            window._create_color_sample_group(name="Grises y color")
        window.color_picker_matrix_combo.setCurrentIndex(index)
        window._apply_color_picker_at(x, y)
    assert window.color_samples_table.rowCount() == 5
    capture("five")
    window.color_samples_table.item(1, 2).setText("Esquina")
    window.color_samples_table.item(1, 3).setText("Texto áé ñ")
    window.color_samples_table.item(4, 1).setText("Conjunto 1")
    window.color_sample_group_reference_combo.setCurrentIndex(1)
    window._set_color_sample_marker_color(1, "#eab308")
    window.color_samples_table.selectRow(1)
    capture("edited")
    for mode, key in enumerate(("table", "cards")):
        window.color_samples_view_combo.setCurrentIndex(mode)
        QtTest.QTest.qWait(200)
        assert window.grab().save(str(folder / f"pythonsamples_{key}.png"))
    window._refresh_color_samples_table()
    capture("refreshed")
    builtin = (
        RUST.parent
        / "src/probraw/resources/references/colorchecker24_colorchecker2005_d50.json"
    )
    values = json.loads(builtin.read_bytes())["patches"]
    write(
        folder,
        "python_swatches",
        [
            "#%02x%02x%02x" % window._lab_reference_to_srgb_u8(v["reference_lab"])
            for v in values
        ],
    )
    return rects, buffers


def compare(folder, demo, env, size, rects, planes):
    sys.path.insert(0, str(RUST / "functional/closure"))
    from sensor import make_dng

    make_dng(folder / "camera.dng")
    make_dng(folder / "profile.dng")
    source = demo / "Originales/Carta.tiff"
    sidecar = Path(str(source) + ".probraw.json")
    # Keep the reference sidecar for the inverse interoperability test.
    shutil.move(sidecar, folder / "reference.probraw.json")
    shutil.copyfile(RUST / "fixtures/images/ramp.tiff", folder / "Otra.tiff")
    if sdk := os.getenv("PROBRAW_NATIVE_QT_LIB_DIR"):
        env["LD_LIBRARY_PATH"] = sdk + os.pathsep + env.get("LD_LIBRARY_PATH", "")
    env["PATH"] = os.pathsep.join(
        d for d in env["PATH"].split(os.pathsep) if "pyside6" not in d.lower()
    )
    assert env["PROBRAW_NATIVE_ONLY"] == "1" and env["QT_QPA_PLATFORM"] == "offscreen"
    proc = subprocess.run(
        [PROBE, "--check-layout-offscreen", demo, size, folder],
        env=env,
        cwd=folder,
        timeout=140,
        capture_output=True,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    if proc.returncode:
        raise RuntimeError((proc.returncode, proc.stderr[-1500:]))
    assert read(folder, "actions") == {"checks": True, "decode": True, "profile": True}
    import tifffile

    with Image.open(folder / "chart.overlay.png") as overlay:
        assert overlay.size == (720, 480)
    assert tifffile.imread(folder / "chart.developed.tiff").shape == (480, 720, 3)
    from probraw.chart.detection import (
        detect_chart_from_corners_array,
        draw_detection_overlay_array,
    )
    from probraw.core.recipe import load_recipe
    from probraw.core.models import write_json
    from probraw.core.utils import write_tiff16
    from probraw.raw.pipeline import develop_image_array
    from PIL import ImageCms

    recipe = load_recipe(folder / "manual_recipe.json")
    arr = develop_image_array(folder / "profile.dng", recipe)
    detection = detect_chart_from_corners_array(
        arr,
        corners=[(0.0, 0.0), (719.0, 0.0), (719.0, 479.0), (0.0, 479.0)],
        chart_type="colorchecker24",
    )
    write_tiff16(folder / "oracle.developed.tiff", arr)
    write_json(folder / "oracle.json", detection)
    draw_detection_overlay_array(arr, detection, folder / "oracle.overlay.png")
    manual = {}
    for ext in (".developed.tiff", ".json", ".overlay.png"):
        manual[ext] = {
            name: hashlib.sha256((folder / (name + ext)).read_bytes()).hexdigest()
            for name in ("oracle", "chart")
        }
    profile_name = ImageCms.getProfileDescription(
        ImageCms.getOpenProfile(str(folder / "test.icm"))
    ).strip()
    assert profile_name == "Prueba de museo"
    detail = read(folder, "chart")
    assert detail["detection_mode"] == "manual", detail.get("detection_mode")
    work = folder / "test.mediciones"
    options = read(work, "receta")["argyll_colprof_args"]
    assert options == ["-ql", "-al", "-D", "Prueba de museo", "-u", "-R"], options
    profile = read(work, "control")
    assert profile["training_accepted"] and profile["independent_validation"] is False
    assert (
        hashlib.sha256((folder / "test.icm").read_bytes()).hexdigest()
        == profile["icc_sha256"]
    )
    assert not (folder / "test.icc").exists()
    assert (
        hashlib.sha256((folder / "profile.dng").read_bytes()).hexdigest()
        == profile["source_sha256"]
    )
    evidence = {
        "options": options,
        "mode": detail["detection_mode"],
        "manual": manual,
        "description": profile_name,
        "mean_delta_e2000": profile["mean_delta_e2000"],
        "max_delta_e2000": profile["max_delta_e2000"],
        "icc_sha256": profile["icc_sha256"],
        "training_accepted": True,
        "independent_validation": False,
    }
    from probraw.sidecar import load_raw_sidecar

    stored = load_raw_sidecar(source)
    assert len(stored["color_samples"]["samples"]) == 5
    assert "recipe" not in stored
    from probraw.chart.sampling import ReferenceCatalog

    catalogue = read(folder, "catalogue")
    ReferenceCatalog(catalogue, strict=True)
    assert len(catalogue["patches"]) == 24
    assert catalogue["patches"][0]["reference_lab"][0] == 46.125
    assert catalogue["patches"][0]["patch_name"] == "Piel en sombra"
    assert catalogue["patches"][1]["patch_name"] == "Piel iluminada"
    assert read(folder, "python_swatches") == read(folder, "swatches")
    status = {name: read(folder, name + "_picker")["status"] for name in ("python", "native")}
    assert status["python"] == status["native"], status
    progress = {"python": reference_progress(), "native": read(folder, "native_progress")}
    assert progress["python"] == progress["native"], progress
    updated = read(folder, "python_refreshed")
    assert updated["table"] == read(folder, "native_refreshed")["table"]
    assert updated["summary"] == read(folder, "native_refreshed")["summary"]
    report = {
        "actions": True,
        "decode": True,
        "profile": evidence,
        "catalogue": {"swatches": 24, "saved": True, "reopened": True},
        "after_reference_refresh": True,
        "picker_status": status,
        "load_progress": progress,
        "measurements": {},
        "visual": {},
        "differences": [],
        "probe_sha256": hashlib.sha256(PROBE.read_bytes()).hexdigest(),
    }
    for phase in checkpoints:
        a, b = (read(folder, p + "_" + phase) for p in ("python", "native"))
        assert a["message"] == b["message"], (phase, a["message"], b["message"])
        for k in (
            "schema",
            "schema_version",
            "groups",
            "active_group",
            "group_reference",
        ):
            assert a["data"][k] == b["data"][k], (phase, k)
        for k in ("summary", "table"):
            assert len(a[k]) == len(b[k])
            for i, (u, v) in enumerate(zip(a[k], b[k], strict=True)):
                for j, (x, y) in enumerate(zip(u, v, strict=True)):
                    if x != y:
                        report["differences"].append([phase, k, i, j, x, y])
        for i, (u, v) in enumerate(
            zip(a["data"]["samples"], b["data"]["samples"], strict=True)
        ):
            for k in sorted(u.keys() | v.keys()):
                x, y = u.get(k), v.get(k)
                if (
                    k in ("source_path", "source_profile", "monitor_profile")
                    and x
                    and y
                ):
                    x, y = [
                        hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in (x, y)
                    ]
                if x != y:
                    report["differences"].append([phase, "samples", i, k, x, y])
        report["measurements"][phase] = dict(
            table=a["table"],
            summary=a["summary"],
            message=a["message"],
            native_message=b["message"],
            native_table=b["table"],
            native_summary=b["summary"],
        )
    for key in ("undo", "reopen"):
        for k in ("table", "summary", "data"):
            assert (
                read(folder, "native_" + key)[k] == read(folder, "native_refreshed")[k]
            ), (key, k)
    for key in ("ab", "curve", "empty", "table", "cards"):
        a, b = (
            np.asarray(Image.open(folder / f"{p}samples_{key}.png").convert("RGB"))
            for p in ("python", "native")
        )
        report["visual"][key] = {
            "pixels": a.shape[0] * a.shape[1],
            "changed": int(np.any(a != b, axis=2).sum()),
        }
    write(folder, "lab", report)
    print(
        "Functional differences",
        len(report["differences"]),
        report["visual"],
        flush=True,
    )
    failures.extend(
        (size, "manual", ext)
        for ext, pair in manual.items()
        if pair["oracle"] != pair["chart"]
    )
    failures.extend((size, *v) for v in report["differences"])
    # The next viewport uses the same demo. Isolate both trials without
    # discarding either program's saved file or touching the source TIFF.
    shutil.move(sidecar, folder / "native.probraw.json")


if __name__ == "__main__":
    layout.reference = reference
    layout.compare = compare
    if not __debug__:
        raise SystemExit("Ejecutar sin -O")
    layout.main()
    if failures:
        print("Diferencias pendientes", len(failures), failures[:3], file=sys.stderr)
        raise SystemExit(1)
