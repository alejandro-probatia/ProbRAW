"""Inspect the camera tab and the two unscaled result buffers on the same DNG."""

import json
import shutil
import sys
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from rust.grupos.referencia import run
from rust.visor import referencia


def actions(window, root, app, snapshot, click, data):
    out = Path(sys.argv[1])
    assert (root / ".qa-camara").is_file()

    def next_time(label):
        if out.name != "control":
            return
        from probraw import session

        def time_in(filename, field):
            doc = json.loads((out.parent / f"rust-{label}-{filename}").read_bytes())
            return (doc["metadata"] if filename == "session.json" else doc)[field]

        session_utc = time_in("session.json", "updated_at")
        image_utc = time_in("01_Muestra.dng.probraw.json", "updated_at")
        session._utc_now_iso = lambda: session_utc
        referencia._wall_clock = lambda: image_utc

    next_time("calibracion")
    # Keep the first render untouched. Replay with a shared measurement in
    # the reference only if a real interactive update happened on both sides.
    if out.name == "control" and (root / ".qa-vincular").is_file():
        value = (out.parent / "rust-activada-elapsed.txt").read_text(encoding="utf-8")
        duration = value.split()[-2]
        update = window._update_interactive_preview_time_label

        def measured():
            if duration.isdecimal() and window._interactive_preview_last_ms is not None:
                window._interactive_preview_last_ms = float(duration)
            update()

        window._update_interactive_preview_time_label = measured

    def shot(name):
        snapshot(name)
        (out / f"python-{name}-elapsed.txt").write_text(
            window._interactive_preview_time_label.text(), encoding="utf-8"
        )
        for file in (
            "00_configuraciones/session.json",
            "01_ORG/01_Muestra.dng.probraw.json",
        ):
            shutil.copyfile(root / file, out / f"python-{name}-{Path(file).name}")
        combo = window.icc_profile_combo
        data[name].update(
            options=[combo.itemText(i) for i in range(combo.count())],
            selected=combo.currentText(),
            statusICC=window.icc_profile_status_label.text(),
            availability=window.icc_existing_availability_label.text(),
            selectedFile=window.icc_selected_file_info_label.text(),
            sessionICC=window.icc_session_info_label.text(),
            existing=window.radio_icc_existing.isChecked(),
            standard=window.radio_icc_generic.isChecked(),
            combo=combo.isEnabled(),
            generic=window.combo_generic_icc_space.currentText(),
            active=window.main_tabs.currentIndex(),
            report=window.batch_output.toPlainText(),
        )
        for field, rgb in (
            ("screen", window._current_result_display_u8),
            ("srgb", window._current_result_colorimetric_u8),
        ):
            assert rgb is not None
            Image.fromarray(rgb).save(out / f"python-{name}-{field}.png")

    def camera(label, ready):
        window.right_workflow_tabs.setCurrentIndex(0)
        shot(label)
        if label == "calibracion" and (root / ".qa-activar").exists():
            assert window.icc_profile_combo.count() == 2
            next_time("activada")
            window.radio_icc_existing.click()
            window.icc_profile_combo.setCurrentIndex(1)
            ready()
            shot("activada")
        if label == "calibracion" and (root / ".qa-generico").exists():
            next_time("estandar")
            assert window.radio_icc_existing.isChecked()
            window.radio_icc_generic.click()
            ready()
            shot("estandar")
        if label == "calibracion":
            next_time("recuperada")
        window.right_workflow_tabs.setCurrentIndex(3)

    referencia.actions(window, root, app, snapshot, click, data, inspect_camera=camera)


if __name__ == "__main__":
    run(Path(sys.argv[1]), actions)
