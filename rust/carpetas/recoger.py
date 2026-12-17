"""Preserve original comparisons and a second run with the same wall times."""

import hashlib
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from camara.recoger import images


def write(folder):
    source = folder / "report.json"
    d = json.loads(source.read_bytes())
    views = list(d["screens"])
    d["reverse"] = "retirada" in views
    d["elapsed"] = {
        label: {
            branch.split("/")[0]: (folder / f"{branch}-{label}-ms.txt").read_text(
                encoding="utf-8"
            )
            for branch in ("python", "rust", "control/python")
        }
        for label in views
    }
    d["aligned"] = {key: images(folder, key, "control/python") for key in views}

    # The original comparison is complete before replacing the private
    # temporary path embedded by repr(path) in the Windows Pillow message.
    for branch in ("python", "rust", "control"):
        for state in d[branch]["states"].values():
            raw = state["log"]
            state["log_hash"] = hashlib.sha256(raw.encode()).hexdigest()
            state["log"] = re.sub(
                r"(cannot identify image file ')[^'\n]*?(?=\\\\Ensayo\\\\)",
                r"\1$ROOT",
                raw,
            )
    (folder / "carpetas.json").write_text(
        json.dumps(d, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print("control", {k: v["pixels"] for k, v in d["aligned"].items() if v["pixels"]})
    return d


if __name__ == "__main__":
    write(Path(sys.argv[1]))
