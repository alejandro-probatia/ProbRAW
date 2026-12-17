"""Build the offscreen QA probe with the same actions as the reference."""

import sys
import tempfile
from pathlib import Path

RUST = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RUST))
from revelado import probe


def build():
    code = (probe.HERE / "controls.inc").read_text(encoding="utf-8")
    # check.reference opens Diagnóstico first and activates the panel button.
    # ventana.py tests the independent toolbar path on unmodified releases.
    for old, new in [
        (
            "pickerIcon->click();settle();",
            "left->setCurrentIndex(1);picker->click();settle();",
        ),
        # The reference probe completes the callback inline. Let the actual
        # result banner expire before the still captures. Never hide a label.
        (
            'snapshot("samples_table");',
            """for(int n=0;n<14 && progress.showingResult();++n)settle();
            require(!progress.showingResult(),"La lectura sigue en curso");
            snapshot("samples_table");""",
        ),
    ]:
        if code.count(old) != 1:
            raise RuntimeError(f"No se reconoce el recorrido de prueba en {old}")
        code = code.replace(old, new)
    original = probe.HERE
    with tempfile.TemporaryDirectory(prefix="lab-controls-") as path:
        try:
            probe.HERE = Path(path)
            (probe.HERE / "controls.inc").write_text(code, encoding="utf-8")
            probe.build()
        finally:
            probe.HERE = original


if __name__ == "__main__":
    build()
