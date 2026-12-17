"""Measure the Python RGB buffer and displayed viewport at each session step."""

import hashlib
import itertools
import json
import sys
from dataclasses import asdict
from pathlib import Path

from PySide6 import QtCore, QtGui

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from rust.recuperacion import referencia as original


def actions(window, root, app, snapshot, click, data):
    target = Path(sys.argv[1])

    plan = json.loads((root / ".qa-recovery").read_bytes())
    # The recovery driver already waits on open. Queue the requested button
    # for the first event cycle of that step, after taking the previous image.
    following = {
        left[0]: right[2]
        for left, right in itertools.pairwise(plan)
        if right[1] == "open" and right[2]
    }

    def capture(label):
        snapshot(label)
        state = data[label]

        def record(tag, image):
            rgb = image.convertToFormat(QtGui.QImage.Format_RGB888)
            if rgb.isNull():
                state[tag] = [0, 0, hashlib.sha256(b"").hexdigest()]
                return
            rows = rgb.constBits()
            payload = b"".join(
                rows[y * rgb.bytesPerLine() : y * rgb.bytesPerLine() + 3 * rgb.width()]
                for y in range(rgb.height())
            )
            state[tag] = [
                rgb.width(),
                rgb.height(),
                hashlib.sha256(payload).hexdigest(),
            ]
            assert rgb.save(str(target / f"python-{label}-{tag}.png"))

        frame = window._current_result_display_u8
        if frame is None:
            record("rgb", QtGui.QImage())
        else:
            h, w = frame.shape[:2]
            record(
                "rgb",
                QtGui.QImage(
                    frame.tobytes(), w, h, 3 * w, QtGui.QImage.Format_RGB888
                ).copy(),
            )
            assert state["rgb"][2] == hashlib.sha256(frame.tobytes()).hexdigest()
        panel = window.image_result_single
        record("view", panel.grab().toImage())
        state["zoom"] = window.viewer_zoom_label.text()
        state["duration"] = window._interactive_preview_time_label.text()
        state["recipe"] = asdict(window._build_effective_recipe())
        state["minimum"] = [window.minimumWidth(), window.minimumHeight()]
        if panel._base_pixmap is not None:
            pixmap, rect, scale, *_ = panel._display_geometry()
            state["panel"] = [pixmap.width(), pixmap.height(), scale, rect.getRect()]
            state["scale"] = scale
            state["draw"] = [rect.width(), rect.height()]
        if window._original_linear is not None:
            state["input"] = list(window._original_linear.shape)
        if label in following:
            action = next(
                a
                for a in window.findChildren(QtGui.QAction)
                if a.text() == following[label]
            )
            assert action.isEnabled()
            QtCore.QTimer.singleShot(0, action.trigger)

    original.actions(window, root, app, capture, click, data)


if __name__ == "__main__":
    original.run(Path(sys.argv[1]), actions)
