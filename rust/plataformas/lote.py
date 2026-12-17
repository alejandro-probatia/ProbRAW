"""Exercise the existing signed batch test through delayed keyboard selection."""
from pathlib import Path
import sys
import tempfile

RUST = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RUST / "revelado"))
import batch


def compile_batch():
    # Keep prior signed experiment inputs immutable. Send a selection signal
    # and wait for the real 250 ms coalescing timer to start the load.
    prefix = (RUST / "functional/actions.inc").read_text("utf8").split("    tabs->setCurrentIndex(1);", 1)[0]
    click = "            emit files->itemClicked(item);"
    assert prefix.count(click) == 1
    prefix = prefix.replace(click, """
            QElapsedTimer elapsed;
            elapsed.start();
            while(current!=path && pending.isEmpty() && elapsed.elapsed()<3000){
                QCoreApplication::processEvents(QEventLoop::AllEvents,20);
                QThread::msleep(5);
            }""")
    dialog = (RUST / "signing/dialog.inc").read_text("utf8")
    marker = "    colors.ev->setValue(-25);"
    assert dialog.count(marker) == 1
    dialog = dialog.replace(marker, (RUST / "revelado/batch.inc").read_text("utf8"))
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / "actions.inc").write_text(prefix + dialog, encoding="utf8")
        batch.gui.probe.HERE = Path(tmp)
        batch.gui.probe.compile_probe()


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O")
    if "--reuse" not in sys.argv[2:]:
        compile_batch()
    batch.test(Path(sys.argv[1]).resolve())
