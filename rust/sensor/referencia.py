"""Observe the original panel at each step of the offscreen MTF driver."""

import sys
from pathlib import Path

from PySide6 import QtCore

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from panel_mtf import referencia

original = referencia.actions


def actions(window, root, app, data):
    class Observations(dict):
        def __setitem__(self, key, value):
            value["value"] = window.spin_mtf_pixel_pitch_um.value()
            value["origin"] = window._mtf_pixel_pitch_auto_source or ""
            value["scale"] = window.mtf_pixel_pitch_source_label.text()
            data[key] = value

    original(window, root, app, Observations())


if __name__ == "__main__":
    QtCore.QCoreApplication.setAttribute(QtCore.Qt.AA_DontUseNativeDialogs)
    referencia.actions = actions
    referencia.run(Path(sys.argv[1]))
