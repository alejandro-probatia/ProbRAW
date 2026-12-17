"""Assemble the offline comparison from captured PNGs and verify their RGB differences."""

import argparse
import base64
import hashlib
import io
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
RELEASE = "carpetas-tux5baj7"
VIEWER = "ProbRAW-carpetas.html"
PANEL_LABELS = {
    "origen": "Abrir el DNG de origen",
    "guardar-luz": "Guardar color y contraste",
    "copiar-luz": "Copiar color y contraste",
    "guardar-radio": "Guardar nitidez",
    "copiar-radio": "Copiar nitidez",
    "guardar-raw": "Guardar exportación RAW",
    "copiar-raw": "Copiar exportación RAW",
    "destino": "Abrir el segundo DNG",
    "pegar-luz": "Pegar color y contraste",
    "pegar-radio": "Pegar nitidez",
    "pegar-raw": "Pegar exportación RAW",
    "elegir-luz": "Seleccionar Luz y color",
    "activar-luz": "Aplicar color a los controles",
    "asignar-luz": "Asignar color a los dos DNG",
    "elegir-radio": "Seleccionar Óptica 85",
    "activar-radio": "Aplicar nitidez a los controles",
    "asignar-radio": "Asignar nitidez a los dos DNG",
    "elegir-raw": "Seleccionar RAW de sesión",
    "activar-raw": "Aplicar RAW a los controles",
    "asignar-raw": "Asignar RAW a los dos DNG",
    "volver": "Volver al panel de nitidez",
    "exportar": "Revelar los dos DNG con Ctrl+R",
    "cola": "Comprobar la cola de la sesión",
}
LOADED_LABELS = {
    "abierta": "Abrir el DNG con recorte y giro",
    "revelada": "Revelar la fotografía abierta con Ctrl+R",
    "nitidez": "Detalle y nitidez tras el revelado",
    "cola": "Trabajos pendientes",
    "reabrir": "Volver al visor y abrir la misma fotografía",
}
APPLY = [
    "inicio",
    "vacia",
    "invalida",
    "sinimagenes",
    "derivados",
    "seleccion",
    "seleccionreposo",
    "atajo",
    "atajoreposo",
    "carpeta",
    "monitor",
    "volver",
]
APPLY_OLD = [
    s for s in APPLY if s not in {"derivados", "seleccionreposo", "atajoreposo"}
]
APPLY_LABELS = {
    "inicio": "Panel RAW y miniaturas iniciales",
    "vacia": "Sin selección",
    "invalida": "Directorio inválido",
    "sinimagenes": "Carpeta sin imágenes compatibles",
    "derivados": "Panel de exportación de derivados",
    "seleccion": "Aplicar a la selección",
    "seleccionreposo": "Selección tras el aviso",
    "atajo": "Acción de Ctrl+R",
    "atajoreposo": "Atajo tras el aviso",
    "carpeta": "Aplicar a carpeta con un archivo dañado",
    "monitor": "Cola después de aplicar",
    "volver": "Sesión reabierta",
}
GROUPS = ["inicio", "procesar", "reposo", "volver"]
SCREENS = ["abrir", "lista", "guardar", "recuperar", "cola"]
QUEUE = [
    "inicio",
    "mixta",
    "reposo",
    "recuperada",
    "reintento",
    "invalida",
    "limpia",
    "vacia",
]
SIZES = ["1800x1020", "1440x900", "1366x768"]
LABELS = {
    "inicio": "Cola inicial",
    "procesar": "Ocho DNG revelados",
    "volver": "Sesión reabierta",
    "mixta": "Una salida y tres incidencias",
    "reposo": "Fin del aviso de tarea",
    "recuperada": "Reabrir la sesión",
    "reintento": "Imagen recuperada",
    "invalida": "Archivo incompatible",
    "limpia": "Limpiar la cola",
    "vacia": "Procesar una cola vacía",
    "abrir": "Sesión recuperada",
    "lista": "Añadir a la cola dos veces",
    "guardar": "Guardar ajustes y metadatos",
    "recuperar": "Volver a abrir la sesión",
    "cola": "Cola restaurada",
    "0": "Sesión",
    "1": "Ajustar sin imagen",
    "2": "Cola de Revelado",
    "3": "Ajustar / Aplicar",
    "5": "Color y contraste",
    "6": "Nitidez",
    "7": "RAW y exportación",
    "ab": "Comparación A/B",
    "empty": "Sin muestras",
    "table": "Tabla de muestras",
    "cards": "Fichas",
    "curve": "Curva",
    "general": "General",
    "signature": "Firma / C2PA",
    "monitor": "Vista previa / monitor",
    "manual": "Perfil manual",
    "system": "Volver al perfil del sistema",
    "sesion": "Sesión",
    "ajustar": "Revelado",
    "menu-configuracion": "Menú Configuración",
    "menu-editar": "Menú Editar",
    "menu-icc": "Menú Perfil ICC",
    "menu-imagen": "Menú Ajustes de imagen",
    "menu-archivo": "Menú Archivo",
    "menu-vista": "Menú Vista",
    "menu-ayuda": "Menú Ayuda",
}


def read(p):
    return json.loads(p.read_bytes())


HISTORY = [
    ("DNG inicial", "antes", "inicial_perfiles"),
    ("Lectura de perfiles", "grupos1", "lectura_perfiles"),
    ("Precisión de color", "grupos2", "precision"),
    ("Primera ejecución simultánea", "doble1", "primer_paralelo"),
]


CAMERA_LABELS = {
    "abierta": "Abrir la foto",
    "calibracion": "Perfil ICC y estado",
    "activada": "Activar el ICC de sesión",
    "estandar": "Volver a ProPhoto RGB",
    "revelada": "Procesar con Ctrl+R",
    "nitidez": "Comprobar el detalle",
    "cola": "Comprobar la cola",
    "reabrir": "Volver a abrir el RAW",
    "recuperada": "Comprobar el ICC recuperado",
}


def camera_records():
    for name, label in [
        ("camara", "Perfil vinculado"),
        ("camara_manual", "Ajustes propios"),
        ("camara_activar", "Asignar ICC"),
        ("camara_vincular", "Aplicar ICC con revelado"),
        ("camara_generico", "Volver a ProPhoto"),
        ("camara_intermitente", "Asignación con carga simultánea"),
        ("camara_carga", "Asignación con carga en la edición anterior"),
    ]:
        for platform, system, prefix in [
            ("Windows", "windows", ""),
            ("Ubuntu", "linux", "evidence_linux/"),
        ]:
            if name in ("camara_carga", "camara_intermitente") and system != "windows":
                continue
            folder = name
            if system == "windows":
                folder = {
                    "camara_vincular": "camara_repetida",
                    "camara_intermitente": "camara_sola",
                }.get(name, name)
            doc = read(HERE / "results" / system / (name + ".json"))
            for table, mark in [
                ("screens", "ICC"),
                ("aligned", "ICC con tiempo común"),
                ("buffers", "RGB de cámara"),
            ]:
                if table == "aligned" and name not in (
                    "camara_vincular",
                    "camara_carga",
                    "camara_intermitente",
                ):
                    continue
                group = f"{platform} · {mark} · {label}"
                for key, row in doc[table].items():
                    size = "720x480" if table == "buffers" else "1440x900"
                    yield (
                        group,
                        size,
                        key,
                        prefix + folder + "/{}-" + key + ".png",
                        row["python"],
                        row["rust"],
                        row["pixels"],
                    )


def caption(key):
    for suffix, label in [("-srgb", "Histograma sRGB"), ("-screen", "Monitor")]:
        if key.endswith(suffix):
            return CAMERA_LABELS[key.removesuffix(suffix)] + " · " + label
    return CAMERA_LABELS[key]


FOLDER_LABELS = {
    "larga": "Entrar en una subcarpeta al abrir la sesión",
    "originales": "Regresar a los originales",
    "menu-elegida": "Abrir una carpeta con espacios y ñ",
    "menu-cancelar": "Cerrar el menú sin elegir la acción",
    "menu-fallida": "Abrir el directorio actual desde una zona vacía",
    "menu-retirada": "Retirar una carpeta con el menú abierto",
    "menu-ausente": "Mostrar la acción desactivada",
    "abierta": "Abrir una foto con ajustes propios",
    "unidades": "Actualizar las unidades",
    "recarga": "Recargar la carpeta",
    "vacia": "Cambiar a una carpeta vacía",
    "sinseleccion": "Pulsar Ctrl+R sin selección",
    "subcarpeta": "Entrar en una subcarpeta",
    "retirada": "Seleccionar una foto que ha desaparecido",
    "repuesta": "Recargar tras reponer la foto",
    "raiz": "Abrir la raíz de la sesión",
    "retorno": "Volver a los originales",
    "reabierta": "Recuperar la vista previa",
    "misma": "Volver a pulsar la carpeta activa",
    "grupo": "Ampliar la selección",
    "revelada": "Revelar las dos fotos",
    "cola": "Comprobar la cola pendiente",
}


def folder_records():
    for platform, system, prefix in [
        ("Windows", "windows", ""),
        ("Ubuntu", "linux", "evidence_linux/"),
    ]:
        cases = [
            ("carpetas", "navegar", "TIFF activo"),
            ("carpetas_inversa", "inversa", "DNG activo"),
        ]
        if system == "windows":
            cases.extend(
                [
                    ("carpetas_larga", "navegar", "Ruta larga con TIFF activo"),
                    (
                        "carpetas_larga_inversa",
                        "inversa",
                        "Ruta larga con DNG activo",
                    ),
                ]
            )
        cases.append(("carpetas_inicio", "old/base", "Antes de corregir"))
        for file, path, title in cases:
            if system == "windows" and file in ("carpetas", "carpetas_inversa"):
                path = "corta/" + path
            doc = read(HERE / "results" / system / (file + ".json"))
            for table, mark in [
                ("screens", "Carpetas"),
                ("aligned", "Carpetas con tiempo común"),
            ]:
                for key, info in doc.get(table, {}).items():
                    yield (
                        f"{platform} · {mark} · {title}",
                        "1440x900",
                        key,
                        prefix + path + "/{}-" + key + ".png",
                        info["python"],
                        info["rust"],
                        info["pixels"],
                    )
            if "settling" in doc:
                info = doc["settling"]["retorno"]
                yield (
                    f"{platform} · Carpetas · Carga de miniaturas",
                    "1440x900",
                    "retorno",
                    prefix + "old/qa3/{}-retorno.png",
                    info["python"],
                    info["rust"],
                    info["pixels"],
                )


def records():
    yield from folder_records()
    yield from camera_records()
    for group, system, folder, source in [
        *(
            (f"{platform} · {label}", system, prefix + name, source)
            for label, name, source in [
                ("Paneles · Perfiles de ajuste", "final2", "paneles"),
                (
                    "Inicio paneles · Perfiles de ajuste",
                    "paneles_base",
                    "paneles_antes",
                ),
                ("Visor · Perfil guardado", "visor", "visor"),
                ("Visor · Ajustes actuales", "propios", "propios"),
                ("Inicio visor · Perfil guardado", "originalX", "visor_antes"),
                ("Inicio visor · Ajustes actuales", "originalXManual", "manual_antes"),
                ("Aplicar con perfil", "directa", "acciones"),
                ("Aplicar ajustes actuales", "manual", "manual"),
                ("Ensayo · Cola compartida", "inicial", "acciones_antes"),
                ("Ensayo · Cola independiente", "direct1", "acciones_intermedio"),
            ]
            for platform, system, prefix in [
                ("Windows", "windows", ""),
                ("Ubuntu", "linux", "evidence_linux/"),
            ]
        ),
        ("Windows · Perfiles", "windows", "serie", "perfiles"),
        ("Ubuntu · Perfiles", "linux", "evidence_linux/serie", "perfiles"),
        ("Windows · En paralelo", "windows", "doble", "paralelo"),
        (
            "Windows · Aplicar · Orden de carpetas",
            "windows",
            "directa2",
            "acciones_orden",
        ),
        ("Ubuntu · En paralelo", "linux", "evidence_linux/doble", "paralelo"),
        ("Windows · NEF", "windows", "raw", "raw"),
        ("Ubuntu · NEF", "linux", "evidence_linux/raw", "raw"),
        ("Windows · Cola", "windows", "cola", "cola"),
        ("Ubuntu · Cola", "linux", "evidence_linux/cola", "cola"),
        *(
            (f"{platform} · Histórico · {label}", system, prefix + name, source)
            for label, name, source in HISTORY
            for platform, system, prefix in [
                ("Windows", "windows", ""),
                ("Ubuntu", "linux", "evidence_linux/historial/"),
            ]
        ),
        ("Windows · Antes", "windows", "antesCola", "antes"),
        ("Ubuntu · Antes", "linux", "evidence_linux/antes", "antes"),
        ("Windows · Sesión", "windows", "proyecto", "proyecto"),
        ("Ubuntu · Sesión", "linux", "evidence_linux/proyecto", "proyecto"),
    ]:
        data = read(HERE / "results" / system / (source + ".json"))["screens"]
        assert list(data) == (
            list(PANEL_LABELS)
            if source in {"paneles", "paneles_antes"}
            else list(LOADED_LABELS)
            if source in {"visor", "propios", "visor_antes", "manual_antes"}
            else APPLY
            if source in {"acciones", "manual", "acciones_orden"}
            else APPLY_OLD
            if " · Ensayo · " in group
            else SCREENS
            if source == "proyecto"
            else GROUPS
            if source in {"perfiles", "paralelo"} or " · Histórico · " in group
            else QUEUE
        )
        for key, row in data.items():
            yield (
                group,
                "1440x900",
                key,
                folder + "/{}-" + key + ".png",
                row["python"],
                row["rust"],
                row["pixels"],
            )
    for group, system, folder, source in [
        ("Windows · Escritorio", "windows", "win3", "visual"),
        ("Ubuntu · Escritorio", "linux", "linux2", "visual"),
    ]:
        data = read(HERE / "results" / system / (source + ".json"))
        assert set(data) == set(SIZES)
        for size in SIZES:
            for key, row in data[size]["windows"].items():
                yield (
                    group,
                    size,
                    key,
                    folder + "/" + size + "/{}-" + key + ".png",
                    row["python_sha256"],
                    row["rust_sha256"],
                    row["different_pixels"],
                )
    for key, row in read(HERE / "results/linux/teclado.json")["screens"].items():
        yield (
            "Ubuntu X11 · Ctrl+R",
            "1440x900",
            key,
            "teclado/{}-" + key + ".png",
            row["python"],
            row["rust"],
            row["pixels"],
        )
    for size, entries in read(HERE / "results/linux/general.json")["sizes"].items():
        for key, row in entries.items():
            yield (
                "Ubuntu X11 · Aplicación",
                size,
                key,
                "general/" + size + "/{}-" + key + ".png",
                row["python"],
                row["rust"],
                row["pixels"],
            )


def render(fetch, entries=None):
    from PIL import Image, ImageChops

    shots = {}
    pairs = []
    for group, size, key, path, a, b, pixels in (
        records() if entries is None else entries
    ):
        dims = []
        values = []
        for side, sha in (("python", a), ("rust", b)):
            branch = (
                "control/python"
                if side == "python" and " con tiempo común · " in group
                else side
            )
            data = fetch(path.format(branch), sha)
            assert hashlib.sha256(data).hexdigest() == sha
            if sha not in shots:
                shots[sha] = base64.b64encode(data).decode("ascii")
            with Image.open(io.BytesIO(data)) as im:
                assert im.format == "PNG"
                dims.append(im.size)
                values.append(im.convert("RGB"))
        assert dims[0] == dims[1]
        r, g, blue = ImageChops.difference(*values).split()
        peak = ImageChops.lighter(r, ImageChops.lighter(g, blue))
        assert sum(peak.histogram()[1:]) == pixels, (group, size, key)
        pairs.append(
            {
                "group": group,
                "requested": size,
                "name": {
                    "sesion": "Sesión",
                    "ajustar": "Ajustar / Aplicar",
                    "cola": "Cola de Revelado",
                }[key]
                if group == "Ubuntu X11 · Ctrl+R"
                else FOLDER_LABELS[key]
                if " · Carpetas" in group
                else caption(key)
                if " · ICC" in group or " · RGB de cámara · " in group
                else PANEL_LABELS[key]
                if "paneles · " in group.lower()
                else LOADED_LABELS[key]
                if "visor · " in group.lower()
                else APPLY_LABELS[key]
                if " · Aplicar " in group or " · Ensayo · " in group
                else LABELS.get(key, key.capitalize()),
                "size": dims[0],
                "python": a,
                "rust": b,
                "count": pixels,
                "bounds": peak.getbbox(),
            }
        )
    html = (HERE.parent / "configuracion" / "visor.html").read_text(encoding="utf-8")
    page = html.replace("__PAIRS__", json.dumps(pairs, ensure_ascii=False)).replace(
        "__SHOTS__", json.dumps(shots)
    )
    return page, pairs, shots


def check(dest, entries=None):
    page = dest.read_text(encoding="utf-8")
    start = "const shots="
    shots = json.loads(
        next(
            line[len(start) : -1]
            for line in page.splitlines()
            if line.startswith(start)
        )
    )
    rebuilt, _, _ = render(
        lambda path, sha: base64.b64decode(shots[sha], validate=True), entries
    )
    assert rebuilt == page


def create(folder, dest, entries=None):
    page, pairs, shots = render(lambda path, sha: (folder / path).read_bytes(), entries)
    with dest.open("x", encoding="utf-8", newline="\n") as f:
        f.write(page)
    print(
        len(pairs),
        "pares,",
        sum(r["count"] == 0 for r in pairs),
        "idénticos,",
        len(shots),
        "PNG distintos",
    )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Ejecutar sin -O")
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("folder", type=Path)
    args.add_argument(
        "out", nargs="?", type=Path, default=HERE.parent / "target" / RELEASE / VIEWER
    )
    options = args.parse_args()
    create(options.folder, options.out)
