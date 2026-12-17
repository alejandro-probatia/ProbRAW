"""Ejecutar las decisiones de la beta antes de iniciar el trabajo de caché."""

import json
import sys
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from probraw.ui.window import preview_load


class Selection:
    def __init__(self):
        self._selected_file = None
        self.visible = [Path("Azul.tiff")]
        self.records = {}

    def tr(self, text):
        return text

    def _resolve_existing_browsable_path(self, path):
        return path if path in self.visible else None

    def _file_list_paths(self):
        return self.visible

    def _start_precache_visible_previews(self, files, full_resolution, scope_label=None):
        assert full_resolution
        self.records[self.step]["start"] = [p.name for p in files]

    def visit(self, step, one, accept=True):
        self.step = step
        row = self.records[step] = {"prompts": [], "start": []}
        box = preview_load.QtWidgets.QMessageBox

        def handle(_sender, title, body, *buttons):
            row["prompts"].append([title, body, accept])
            return box.Yes if accept else box.No

        with patch.object(box, "question", handle), patch.object(box, "information", handle):
            mixin = preview_load.PreviewLoadMixin
            if one:
                mixin._on_precache_selected_preview(self)
            else:
                mixin._on_precache_visible_previews(self, full_resolution=True)


def reference():
    run = Selection()
    run.visit("sin_seleccion", True)
    run._selected_file = run.visible[0]
    run.visit("tiff", True)
    run.visit("sin_raw", False)
    run.visible = list(map(Path, (
        "01_Primera.dng", "02_Segunda.dng", "03_Tercera.dng", "04_Dañada.dng",
        "05_Azul.tiff", "nota.txt",
    )))
    run.visit("rechazar", False, False)
    run.visit("continuar", False)
    run._selected_file = Path("Prueba.dng")
    run.visible = [run._selected_file]
    run.visit("actual", True)
    return {
        "source": sha256(Path(preview_load.__file__).read_bytes()).hexdigest(),
        "steps": run.records,
    }


if __name__ == "__main__":
    target = Path(sys.argv[1])
    target.write_text(json.dumps(reference(), ensure_ascii=False, indent=2) + "\n",
                      encoding="utf8", newline="\n")
