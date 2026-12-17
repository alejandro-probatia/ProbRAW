"""Exercise the unmodified beta UI on the same controls as the Qt probe."""

import sys
import time
from pathlib import Path
from unittest.mock import patch

from PySide6 import QtCore, QtWidgets

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from panel_mtf import referencia as beta

from probraw import session


def actions(window, root, app, states):
    def wait():
        limit = time.monotonic() + 45
        start = time.monotonic()
        while time.monotonic() < limit:
            app.processEvents()
            time.sleep(0.02)
            if (
                time.monotonic() - start > 0.74
                and not window._threads
                and not window._selection_load_timer.isActive()
                and not getattr(window, "_preview_prefetch_pending_request", None)
                and not getattr(window, "_preview_prefetch_task_active", False)
            ):
                return
        raise TimeoutError("Revelado")

    window._activate_session(root, session.load_session(root))
    window._set_current_directory(root / "01_ORG")
    window.main_tabs.setCurrentIndex(1)
    window.left_tabs.setCurrentIndex(1)
    window.activateWindow()
    wait()

    def choose(filename):
        items = window.file_list
        row = next(
            i
            for i in range(items.count())
            if Path(items.item(i).data(QtCore.Qt.UserRole)).name == filename
        )
        items.setCurrentRow(row, QtCore.QItemSelectionModel.ClearAndSelect)
        wait()
        assert window._selected_file.name == filename

    photo = "Carta.dng" if (root / "01_ORG/Carta.dng").exists() else "Borde.tiff"
    choose(photo)
    if not window._color_picker_active:
        window.btn_color_picker.click()
    wait()
    window._apply_color_picker_at(20, 21)
    wait()
    assert window.color_samples_table.rowCount() == 1
    window.btn_color_picker.click()
    config = root / "00_configuraciones"

    def shot(key):
        wait()
        recipe = window._build_effective_recipe()
        states[key] = {
            "edge": window.spin_demosaic_edge_quality.value(),
            "undo": window.action_edit_undo.isEnabled(),
            "redo": window.action_edit_redo.isEnabled(),
            "control": window.spin_exposure.value(),
            "method": window.combo_demosaic.currentData(),
            "recipe_edge": recipe.demosaic_edge_quality,
            "recipe_method": recipe.demosaic_algorithm,
            "exposure": recipe.exposure_compensation,
            "samples": window.color_samples_table.rowCount(),
            "file": Path(window.path_recipe.text()).name,
        }
        print(key, states[key], flush=True)

    def step(key, redo=False):
        action = window.action_edit_redo if redo else window.action_edit_undo
        if action.isEnabled():
            action.trigger()
        shot(key)

    def load(name):
        with patch.object(
            QtWidgets.QFileDialog,
            "getOpenFileName",
            return_value=(str(config / name), ""),
        ):
            window._menu_load_recipe()

    shot("original")
    window.spin_demosaic_edge_quality.setValue(4)
    shot("edited")
    load("Acción 1.json")
    shot("loaded")
    step("undo_load")
    step("redo_load", True)
    window._menu_reset_recipe()
    shot("reset")
    step("undo_reset")
    step("undo_load_again")
    step("redo_load_again", True)
    step("redo_reset", True)
    step("undo_reset_again")
    try:
        load("inexistente.yml")
    except FileNotFoundError as error:
        assert Path(error.filename).name == "inexistente.yml"
    else:
        raise AssertionError("Se aceptó una receta ausente")
    shot("failed")
    step("redo_after_error", True)
    with patch.object(
        QtWidgets.QFileDialog,
        "getSaveFileName",
        return_value=(str(config / "Receta de salida_v002.yml"), ""),
    ):
        window._menu_save_recipe()
    step("back")
    window.spin_demosaic_edge_quality.setValue(3)
    shot("branch")
    step("undo_branch")
    step("redo_branch", True)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Sin -O")
    beta.actions = actions
    QtCore.QCoreApplication.setAttribute(QtCore.Qt.AA_DontUseNativeDialogs)
    beta.run(Path(sys.argv[1]))
