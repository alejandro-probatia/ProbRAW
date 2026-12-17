"""Build the monitor probe or repeat prior desktop tests against queue retirement."""

import argparse
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "configuracion"))
import sonda


def build(mode):
    source = HERE if mode == "monitor" else HERE.parent / "sesiones"
    dialog = (source / "dialog.inc").read_text(encoding="utf-8")
    if mode == "sesiones":
        start = dialog.index('                if(queue->item(0,2)->text()!="done")')
        end = dialog.index("                const QString path=", start)
        dialog = (
            dialog[:start]
            + """                require(batchRow<0 && completed.size()==1 && queue->rowCount()==0,"Debe retirarse la fila completada");
"""
            + dialog[end:]
        )
        key = "                const auto key=codec+"
        assert dialog.count(key) == 1
        dialog = dialog.replace(
            key,
            """                if(!queue->rowCount())batch.add->click();
                require(queue->rowCount()==1,"Añadir de nuevo la entrada completada");
"""
            + key,
        )
    with tempfile.TemporaryDirectory() as tmp:
        sonda.HERE = Path(tmp)
        (sonda.HERE / "dialog.inc").write_text(dialog, encoding="utf-8")
        sonda.build()


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O")
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("mode", choices=("monitor", "sesiones"))
    build(args.parse_args().mode)
