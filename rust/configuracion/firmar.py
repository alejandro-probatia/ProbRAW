"""Repeat the signed export checks with an encrypted Proof identity from the dialog."""

import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SIGN = HERE.parent / "signing"
sys.path.insert(0, str(SIGN))
import gui


def build():
    template = (HERE.parent / "functional/actions.inc").read_text(encoding="utf-8")
    prefix = template[: template.index("    tabs->setCurrentIndex(1);")]
    # Current desktop debounces single clicks, item activation is immediate.
    assert prefix.count("emit files->itemClicked(item);") == 1
    prefix = prefix.replace(
        "emit files->itemClicked(item);", "emit files->itemActivated(item);"
    )
    dialog = (SIGN / "dialog.inc").read_text(encoding="utf-8")
    marker = "        ok->click();"
    assert dialog.count(marker) == 1
    dialog = dialog.replace(
        marker, (HERE / "proof.inc").read_text(encoding="utf-8") + marker
    )
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / "actions.inc").write_text(prefix + dialog, encoding="utf-8")
        gui.probe.HERE = Path(tmp)
        gui.probe.compile_probe()


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O")
    gui.build = build
    gui.main()
