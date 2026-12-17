"""Check the signed JPEG TIFFs at the exact generation instants of each native run."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "fixtures"))
import check_batch

if __name__ == "__main__":
    if sys.flags.optimize:
        raise SystemExit("Ejecutar sin -O")
    check_batch.compare("jpeg", "jpeg")
    check_batch.compare("jpeg-multi", "jpeg", True)
    print("Two JPEG batches matched at the same generation times.")
