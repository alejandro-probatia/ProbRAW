"""Compare per-image settings on two temporary copies of the same NEF."""
import argparse
import json
import os
from pathlib import Path
import platform
import shutil
import tempfile

from battery import NEF, sha


def seed(image):
    from probraw.sidecar import write_raw_sidecar, raw_sidecar_path
    from probraw.core.models import Recipe
    write_raw_sidecar(
        image, recipe=Recipe(exposure_compensation=0.85, white_balance_mode="fixed",
                             wb_multipliers=[1.15, 1.0, 0.92, 1.0],
                             output_space="scene_linear_camera_rgb", output_linear=True,
                             tone_curve="linear", profiling_mode=True),
        development_profile={"id": "", "name": "Ajustes actuales", "kind": "manual",
                             "profile_type": "basic"},
        detail_adjustments={"sharpen": 55, "radius": 18, "noise_luma": 12, "noise_color": 9,
                            "ca_red": 25, "ca_blue": -15},
        render_adjustments={"brightness_ev": 0.31, "contrast": 0.22,
                            "black_point": 0.04, "midtone": 1.12},
        session_root=image.parent.parent, status="configured")
    assert raw_sidecar_path(image).is_file()


def reference(demo):
    for key in ("PROBRAW_SETTINGS_DIR", "PROBRAW_HOME", "USERPROFILE", "HOME",
                "XDG_CONFIG_HOME", "XDG_CACHE_HOME"):
        os.environ[key] = str(demo)
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    from PySide6 import QtWidgets, QtCore
    from probraw import gui
    from probraw.session import create_session
    from probraw.sidecar import raw_sidecar_path
    gui.ProbRawMainWindow._default_work_directory = lambda self: demo
    gui.ProbRawMainWindow._detect_storage_roots = lambda self: [demo]
    gui.ProbRawMainWindow._filesystem_model_root = lambda self, folder: str(demo)
    app = QtWidgets.QApplication([])
    assert app.platformName() == "offscreen"
    app.setQuitOnLastWindowClosed(False)
    root = demo / "session"
    raw = root / "01_ORG"
    raw.mkdir(parents=True)
    original = NEF
    files = (raw / "03.NEF", raw / "04.NEF")
    for path in files:
        shutil.copyfile(original, path)
    session = create_session(root, name="Control de función")
    seed(files[0])
    window = gui.ICCRawMainWindow()
    result = {"platform": platform.system(), "input_sha256": sha(original), "selection": []}
    try:
        window._activate_session(root, session)
        window._set_current_directory(raw)
        # Fixed labels of the main menus. Do not collect paths, tooltips,
        # recent session entries or user-entered names.
        result["menus"] = [
            f"{main.text()}/{action.text()}" for main in window.menuBar().actions()
            if main.menu() for action in main.menu().actions()
            if not action.isSeparator() and action.text()
        ]
        items = [window.file_list.item(i) for i in range(window.file_list.count())]
        for image in files:
            item = next(i for i in items if Path(str(i.data(QtCore.Qt.UserRole))) == image)
            window.file_list.setCurrentItem(item)
            window._selection_load_timer.stop()
            window._metadata_timer.stop()
            assert window._selected_file == image and not window.isVisible()
            result["selection"].append(dict(image=image.name, sidecar=raw_sidecar_path(image).is_file(),
                ev=window.spin_exposure.value(), sharpen=window.slider_sharpen.value(),
                brightness=window.slider_brightness.value(), contrast=window.slider_contrast.value(),
                wb=window.combo_wb_mode.currentData(), space=window.combo_output_space.currentText()))
    finally:
        window._shutdown_background_threads()
        window.close()
        window.deleteLater()
        app.processEvents()
    assert all(sha(f) == result["input_sha256"] for f in files)
    assert [v["ev"] for v in result["selection"]] == [0.85, 0.0]
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("private", type=Path)
    out = parser.parse_args().private.resolve()
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out) as temp:
        result = reference(Path(temp))
        (out / "reference.json").write_text(json.dumps(result, indent=2)+"\n", encoding="utf8")
        print(result)
