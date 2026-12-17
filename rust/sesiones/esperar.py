"""Capture the picker only after the reference clears its transient progress indicator."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "revelado"))
import check

inspect = check.inspect_controls


def observe(window, folder, label):
    if label == "py_b":
        initial = window.global_status_label.text()
        clock = check.QtCore.QElapsedTimer()
        clock.start()
        while window._global_progress_owner is not None and clock.elapsed() < 8000:
            check.QtTest.QTest.qWait(20)
        assert window._global_progress_owner is None
        check.QtWidgets.QApplication.processEvents()
        assert window.global_status_label.text() == window.tr("Listo")
        check.write(
            folder,
            "settled",
            {
                "before": initial,
                "after": window.global_status_label.text(),
                "wait_ms": clock.elapsed(),
            },
        )
    return inspect(window, folder, label)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O")
    check.inspect_controls = observe
    check.layout.reference = check.reference
    check.layout.compare = check.compare
    check.layout.main()
    if check.failures:
        raise SystemExit(str(check.failures[:3]))
