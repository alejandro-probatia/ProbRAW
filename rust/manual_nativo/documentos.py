"""Prepare the two native manuals from the beta without modifying the reference."""

import hashlib
import json
import re
from pathlib import Path, PurePosixPath

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
GENERAL = "docs/assets/screenshots/probraw-configuracion-global.png"
MANUALS = ("docs/MANUAL_USUARIO.es.md", "docs/MANUAL_USUARIO.md")
CAPTURES = json.loads((HERE / "capturas.json").read_bytes())


def sha(data):
    return hashlib.sha256(data).hexdigest()


def headings(text, start, end):
    if text.count(start) != 1 or text.count(end) != 1:
        raise ValueError("Han cambiado las secciones del manual")
    return text.index(start) + len(start), text.index(end)


def manual(original, es):
    text = original.decode("utf8").replace("\r\n", "\n")
    heading = "## 1. Instalación y arranque" if es else "## 1. Installation and Startup"
    a, b = headings(text, heading, "## 2. ")
    if es:
        intro = """Esta edición de prueba incluye la consola y el escritorio de ProbRAW 0.4.4 en Rust.
Conserva juntos los programas, las bibliotecas y las carpetas del paquete.

- **Windows x64**. Descomprime el ZIP completo y abre `probraw-ui.exe`. Con el instalador, usa el acceso directo de ProbRAW (Rust).
- **Ubuntu 22.04 amd64**. Desde la carpeta extraída del TAR.GZ ejecuta `./probraw-ui`. Con el DEB instalado puedes abrir ProbRAW desde el menú de aplicaciones o ejecutar `probraw-ui`. El paquete portátil necesita las dependencias del DEB, incluido ExifTool.
- **Consola**. En la carpeta de la aplicación ejecuta `./probraw --help` en PowerShell o en una terminal. Consulta también la [guía de inicio](../LEEME.md).

La aplicación funciona sin Python. Las capturas ilustran el flujo original y pueden variar con el sistema y el ancho de ventana. La de Configuración global corresponde a esta edición."""
        samples = """Al cambiar de referencia o reasignar una toma, la tabla y las fichas actualizan las diferencias. Si el grupo de referencia está vacío, aparece `--`. El botón `Eliminar seleccion` borra todas las filas seleccionadas en una operación y anula la selección. Usa Deshacer para recuperarlas. Cuando aparezca «Color Lab: calculando...», espera a que termine el cálculo y repite la edición."""
        language = "La interfaz está disponible en español. El selector permanece desactivado. Puedes leer este manual en español o en inglés."
    else:
        intro = """This test build includes the ProbRAW 0.4.4 desktop and command-line tools in Rust.
Keep the programs, libraries and folders together.

- **Windows x64**. Extract the complete ZIP and launch `probraw-ui.exe`. If you used the installer, open the ProbRAW (Rust) shortcut.
- **Ubuntu 22.04 amd64**. Run `./probraw-ui` in the extracted TAR.GZ directory. With the DEB installed, use the application menu or run `probraw-ui`. The portable build requires the DEB dependencies, including ExifTool.
- **Command line**. Run `./probraw --help` from the application directory in PowerShell or a terminal. See also the [Spanish quick start](../LEEME.md).

The application runs without Python. The illustrations show the original workflow and may vary by platform and window width. The global settings screenshot comes from this build."""
        samples = """Switching the reference set or moving a sample updates the differences in the table and cards. An empty reference set produces `--`. The `Eliminar seleccion` button removes all selected rows in one operation and clears the selection. Use Undo to restore them. When the status bar shows “Color Lab: calculando...”, wait for the calculation to finish and repeat the edit."""
        language = "The interface is available in Spanish. The language selector is disabled. This manual is available in English and Spanish."
    text = text[:a] + "\n\n" + intro + "\n\n" + text[b:]
    marker = "](assets/screenshots/probraw-muestras-lab-conjuntos.jpeg)"
    if text.count(marker) != 1:
        raise ValueError("Falta la ilustración de Muestras")
    text = text.replace(marker, marker + "\n\n" + samples)
    text, n = re.subn(
        r"^\| `Idioma de la interfaz` \| .*? \|$",
        f"| `Idioma de la interfaz` | {language} |",
        text,
        flags=re.MULTILINE,
    )
    if n != 1:
        raise ValueError("Idioma de interfaz ambiguo")
    text = text.replace("(../CHANGELOG.md)", "(CHANGELOG.md)")
    pipeline = (
        "- [Proceso de color](COLOR_PIPELINE.es.md)"
        if es
        else "- [Color pipeline](COLOR_PIPELINE.md)"
    )
    text, n = re.subn(
        r"^- .*?\(INTEGRACION_LIBRAW_ARGYLL\.md\)$", pipeline, text, flags=re.MULTILINE
    )
    if n != 1:
        raise ValueError("Falta la sección de color")
    text, n = re.subn(
        r"^- .*?\(RELEASE_INSTALLERS\.md\)\n", "", text, flags=re.MULTILINE
    )
    if n != 1:
        raise ValueError("Falta la sección de instalación")
    return text.encode("utf8")


def changes(system):
    entries = {"LEEME.md": (HERE / "LEEME.md").read_bytes()}
    for file in MANUALS:
        entries[file] = manual((ROOT / file).read_bytes(), file.endswith(".es.md"))
    current = HERE / "results" / system
    picture = (current / "rust-general.png").read_bytes()
    if (
        sha(picture)
        != json.loads((current / "report.json").read_bytes())["screens"]["general"][
            "rust"
        ]
    ):
        raise ValueError("La captura no corresponde a esta plataforma")
    entries[GENERAL] = picture
    for file, digest in CAPTURES.items():
        if not re.fullmatch(
            r"docs/assets/screenshots/probraw-[a-z0-9-]+\.(png|jpeg)", file
        ):
            raise ValueError(file)
        src = ROOT / file
        if src.is_symlink() or sha(src.read_bytes()) != digest:
            raise ValueError(f"Captura desconocida {file}")
        entries[file] = src.read_bytes()
    return entries


def links(file, content):
    targets = re.findall(r"\]\(([^)]+)\)", content.decode("utf8"))
    for url in targets:
        if ":" in url or "\\" in url or url.startswith("/"):
            raise ValueError(url)
        parts = list(PurePosixPath(file).parent.parts)
        for piece in PurePosixPath(url).parts:
            if piece == "..":
                if not parts:
                    raise ValueError(url)
                parts.pop()
            else:
                parts.append(piece)
        yield "/".join(parts)


def check(system, manifest):
    edits = changes(system)
    for file, data in edits.items():
        if manifest.get(file) != sha(data):
            raise ValueError(file)
    totals = {}
    for file in (*MANUALS, "LEEME.md"):
        refs = list(links(file, edits[file]))
        missing = [key for key in refs if key not in manifest]
        if missing:
            raise ValueError(missing)
        images = {key for key in refs if key.startswith("docs/assets/")}
        if file in MANUALS and images != set(CAPTURES) | {GENERAL}:
            raise ValueError("Ilustraciones incompletas")
        totals[file] = [len(refs), len(images)]
    return totals
