"""Combine the folder, keyboard and overflow tests without editing the production application."""

import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from unidades import compilar


def add(source, marker, section):
    assert source.count(marker) == 1
    return source.replace(marker, section + "\n" + marker)


def build():
    original = compilar.HERE / "dialog.inc"
    text = original.read_text(encoding="utf8")
    text = add(
        text,
        '    QFile file(dir.filePath("rust.json"));',
        (HERE / "barras.inc").read_text(encoding="utf8"),
    )
    text = add(
        text,
        "        sizes.append(row);",
        """        QStyleOptionComboBox opt;
        opt.initFrom(drives);
        opt.rect=drives->rect();
        QRect edit=drives->style()->subControlRect(QStyle::CC_ComboBox,&opt,QStyle::SC_ComboBoxEditField,drives);
        row["edit"]=edit.width()-4;
        row["prefix"]=drives->fontMetrics().horizontalAdvance("W:");
        row["label"]=drives->accessibleName();
        row["caption"]=refresh->text();
        row["icon"]=!refresh->icon().isNull();
        row["fullPath"]=folder->height()>=folder->heightForWidth(folder->width());
        row["focus"]=drives->focusPolicy()!=Qt::NoFocus && refresh->focusPolicy()!=Qt::NoFocus;""",
    )
    # Default splitter width is 282 logical px at the tested desktop sizes.
    original = "for(int n:{215,280,450})"
    assert text.count(original) == 1
    return text.replace(original, "for(int n:{215,280,282,450})")


def compile_probe():
    RUST = HERE.parent
    OUT = compilar.OUT
    with tempfile.TemporaryDirectory(dir=RUST, prefix=".panel-") as name:
        crate = Path(name)
        if sys.argv[1:]:
            if len(sys.argv) != 2 or not __debug__:
                raise SystemExit("Indique solo el ZIP de fuentes anterior, sin -O")
            before = json.loads((RUST / "informes/sources.json").read_bytes())
            with zipfile.ZipFile(sys.argv[1]) as z:
                for name, expected in before.items():
                    if name.startswith("rust/desktop/"):
                        relative = Path(name).relative_to("rust/desktop")
                        if relative.parts[0] not in (
                            "src",
                            "Cargo.toml",
                            "Cargo.lock",
                            "build.rs",
                        ):
                            continue
                        path = crate / relative
                        assert path.resolve().is_relative_to(crate)
                        content = z.read(name)
                        assert hashlib.sha256(content).hexdigest() == expected
                        path.parent.mkdir(parents=True, exist_ok=True)
                        path.write_bytes(content)
        else:
            for f in ("Cargo.toml", "Cargo.lock", "build.rs"):
                shutil.copyfile(RUST / "desktop" / f, crate / f)
            shutil.copytree(RUST / "desktop/src", crate / "src")
        path = crate / "src/widgets.cpp"
        code = path.read_text(encoding="utf-8")
        marker = '        snapshot("0");'
        if code.count(marker) != 1:
            raise RuntimeError("Entrada de prueba desconocida")
        probe = build()
        code = ("#include <QWindow>\n" + code).replace(marker, probe + marker)
        path.write_text(code, encoding="utf-8")
        subprocess.run(
            [
                "cargo",
                "build",
                "--offline",
                "--release",
                "--locked",
                "--manifest-path",
                crate / "Cargo.toml",
                "--target-dir",
                OUT,
            ],
            cwd=RUST.parent,
            check=True,
        )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O")
    compile_probe()
