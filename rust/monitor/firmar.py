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
    # Record the actual transition before the application retires the row.
    original = """    batch.process->click();"""
    assert dialog.count(original) == 1
    dialog = dialog.replace(
        original,
        """    QString resultState;
    auto change=connect(queue,&QTableWidget::cellChanged,this,[&](int row,int col){
        if(row==0 && col==2 && queue->item(row,col))resultState=queue->item(row,col)->text();
    });
    batch.process->click();""",
    )
    start = dialog.index("    require(batchRow<0 && queue->rowCount()==1,")
    stop = dialog.index("    tabs->setCurrentIndex(1);", start)
    dialog = (
        dialog[:start]
        + """    disconnect(change);
    require(batchRow<0 && queue->rowCount()==0 && completed.size()==1,"La salida no se retiró de la cola");
    measured["row"]=resultState;
    measured["remaining"]=queue->rowCount();
"""
        + dialog[stop:]
    )
    marker = "        ok->click();"
    assert dialog.count(marker) == 1
    dialog = dialog.replace(
        marker,
        (HERE.parent / "configuracion" / "proof.inc").read_text(encoding="utf-8")
        + marker,
    )
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / "actions.inc").write_text(prefix + dialog, encoding="utf-8")
        gui.probe.HERE = Path(tmp)
        gui.probe.compile_probe()


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O")
    # The historical verification checks a real external manifest on the
    # queued DNG. Request it explicitly in the isolated child environment.
    base_settings = gui.settings

    def audit_settings(folder):
        return {**base_settings(folder), "PROBRAW_BATCH_AUDIT": "1"}

    gui.settings = audit_settings
    gui.build = build
    gui.main()
