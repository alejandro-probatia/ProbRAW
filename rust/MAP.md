# ProbRAW en Rust

El estado verificado al 14 de diciembre se recoge en la [matriz de acciones](migration/matriz.html) y el [informe de compilación](migration/RESULTADO.md). Este mapa conserva el desglose anterior de unidades para rastrear el traslado. Las rutas activas y las limitaciones de la nueva compilación se detallan en [HANDOFF](HANDOFF.md).

Referencia de trabajo del 14 de diciembre de 2026, Python 0.4.4 en `ec38bcf8cd220bcbe6ed025a5c147c5bb5ebe0f8`. El objetivo acordado abarca toda la línea de comandos y el escritorio en Windows, Linux y macOS, con equivalencia estricta. Python sirve de referencia temporal.

El alcance sigue abierto. Los 22 subcomandos tienen una entrada en Rust. Se verificaron 73/73 casos sin recurrir al original en Windows y en Linux bajo WSL2. La CLI conserva una vía de retorno por unidad y el escritorio trabaja en modo exclusivamente nativo. Los límites de cada prueba y las plataformas están descritos en [README](README.md).

- [Análisis completo de Rust Anything](analysis.md) y [mapa generado](PORT_MAP.md)
- [Decisiones](DECISIONS.md) y [vocabulario](GLOSSARY.md)
- [Resultados y reproducción](README.md) y [continuación](HANDOFF.md)

## Orden de trabajo

| Fase | Unidad en Python | Estado | Evidencia necesaria |
| --- | --- | --- | --- |
| 0 | `src/probraw/core/` | Parcial, contratos verificados | Normalización y guardas de recetas, utilidades TIFF, SHA-256, versionado, cuantización, métricas de color y errores |
| 0 | `src/probraw/resources/` | Abierta | Catálogos D50, iconos y traducciones disponibles en cada paquete |
| 1 | `src/probraw/chart/` | Parcial, manual y muestreo | Detección automática, manual y de baja confianza, regiones y muestras por parche |
| 2 | `src/probraw/` y submódulos relacionados | Parcial, CLI y escritorio operativos en pruebas | Separar los flujos según el cuadro siguiente, conservar sus dependencias explícitas |
| 3 | `packaging/windows/` | Abierta | Construcción, instalación y prueba de los dos lanzadores en Windows |
| 3 | `packaging/macos/` | Abierta | Construcción y prueba del paquete en macOS |
| 3 | `scripts/` | Abierta | Inventariar lo que seguirá siendo herramienta de desarrollo y comprobar CLI de administración y medición |

El programa también se distribuye para Linux. [El paquete Debian](../packaging/debian/) queda incluido en la validación propuesta aunque el análisis de Python no lo haya agrupado como unidad.

## Unidades conectadas

Los siguientes contratos de Windows están verificados y conectados. Todos pasaron `gate`. La última reproducción integrada fue de 73/73 en ambos entornos. El recuento corresponde al contrato de cada unidad, incluido el adaptador si lo hay. Una fila no implica que todas las combinaciones de la orden estén terminadas.

| Unidad | Punto de entrada de la CLI | Casos exactos |
| --- | --- | ---: |
| [core-rs](core-rs/) | `probraw-local`, `develop` | 488/488 |
| [qa-rs](qa-rs/) | `compare-qa-reports` | 457/457 |
| [raw-rs](raw-rs/) | `raw-info` | 669/669 |
| [calibration-rs](calibration-rs/) | `build-develop-profile` | 247/247 |
| [proof-rs](proof-rs/) | `proof-keygen`, `verify-proof` | 775/775 |
| [chart-rs/pixels](chart-rs/pixels/) | `detect-chart`, `sample-chart` | 329/329 |
| [roi-rs](roi-rs/) | `mtf-roi-worker` | 636/636 |
| [recipe-rs](recipe-rs/) | `batch-develop` | 229/229 |
| [color-rs](color-rs/) | `validate-profile` | 1272/1272 |
| [diagnostics-rs](diagnostics-rs/) | `check-amaze`, `check-c2pa` | 603/603 |
| [cgats-rs](cgats-rs/) | `export-cgats` | 384/384 |
| [metadata-rs](metadata-rs/) | `metadata` | 447/447 |
| [tools-rs](tools-rs/) | `check-tools`, `check-display-profile`, `check-color-environment` | 914/914 |
| [builder-rs](builder-rs/) | `build-profile` | 1285/1285 |
| [performance-rs](performance-rs/) | `tune-performance` | 1109/1109 |
| [workflow-rs](workflow-rs/) | `auto-profile-batch` | 624/624 |
| [c2pa-rs](c2pa-rs/) | `verify-c2pa` | 688/688 |

La unidad adicional de [sesiones](session-rs/) superó 786/786 casos y está conectada directamente al escritorio. La suma es de 11.942 casos de 18 contratos.

[PORT_MAP.md](PORT_MAP.md) reconoce directamente tres de los ocho grupos que detectó en el árbol original. Otros dos módulos apuntan a subdirectorios de ese árbol y trece unidades se registraron con adaptadores tipados para funciones con matrices, archivos o efectos. [units.json](units.json) incluye esas 18 referencias. Ningún enlace de Python se ha activado en producción.

## Estado de los flujos

Consultar la [matriz actual de las 34 funciones](functional/closure/matriz.html) junto con las [condiciones de aceptación](functional/closure/RESULTADO.md).

| Área | Ejecutado en Rust | Falta para cerrar |
| --- | --- | --- |
| Revelado y color | TIFF, PNG, NEF con DCB, AHD y balances fijo y de cámara, curvas, exposición, auditoría, cuantización e ICC | Otros RAW, rotación, cachés, JPEG, conversión general de salida y variantes de LibRaw |
| Cartas y perfiles | Carta manual, perspectiva, neutros, medición por parche, CGATS, creación y validación ICC | Detección automática OpenCV, baja confianza, superposiciones y perfiles sin caché con marcas de tiempo |
| Flujo automático | Guardas de receta, reparto de muestras y errores de entrada | Ejecución hasta el informe final con capturas válidas, calibración, reintentos y control de calidad |
| Lotes y trazabilidad | Selección, versión de nombres, lotes TIFF y NEF con Proof, perfil estándar o explícito, dos trabajadores, lectura de Proof y C2PA | Históricos de mochilas RAW en consola, JPEG, caché, firma C2PA de salida y validación de procedencia |
| Análisis y entorno | Trabajador ROI, NPZ, informes QA, lectura de metadatos, herramientas, diagnóstico y ajuste de rendimiento | Análisis MTF completo, gestión ICC de pantalla y variantes con representación inestable |
| Escritorio | Modelo Rust, Qt Widgets mediante CXX, navegación, edición, balance, exportación, historial, inspector, sesión v1, mochilas, cola, selección de esquinas y perfil de carta | Restauración completa, cancelación y reintentos, curvas avanzadas, medición, recorte, traducciones y validación en pantalla |
| Distribución | Dos binarios de prueba por plataforma en Windows y Linux bajo WSL2 | Entorno nativo de macOS, recursos independientes, instaladores y verificación sin entorno Python |

## Dependencias de la fase 2

La herramienta agrupa 40.860 líneas por dependencias circulares. Su único aviso de código dinámico en ese conjunto está en [la detección de versiones](../src/probraw/reporting.py#L662). Es una importación por nombre. Se puede aislar mediante un inventario explícito de bibliotecas y versiones reales en Rust. La métrica automática «0 UI files» omite la interfaz Qt escrita en Python.

| Flujo | Pruebas de aceptación propuestas |
| --- | --- |
| RAW, perfil ICC, metadatos, exposición y color | NEF real, TIFF lineal, balance, demosaico, salidas estándar, matriz de diagnóstico, ΔE del ICC real y CGATS. [Estudio de color](research/color.md) |
| Sesiones, ajustes, cola, caché, QA y exportación | Reabrir proyectos, rutas entre plataformas, preservar originales, nombres y orden de lote con varios trabajadores, reintentos y cancelación |
| Proof y C2PA | Verificación en ambos sentidos, prueba manipulada y ausencia de claves con material sintético. [Estudio de procedencia](research/provenance.md) |
| Análisis y escritorio | MTF, regiones, previsualización, histograma, gamut, edición por archivo, perfil de monitor e idiomas en tres sistemas. [Estudio del escritorio](research/desktop.md) |
| CLI y diagnósticos | Verificar cada orden sin invocación a Python, incluyendo errores, registros y archivos. Comprobar que las versiones comunicadas son verdaderas |

## Cuándo considerar terminada una unidad

Registrar primero sus casos. Anotar aquí módulo, responsable, fecha, archivos y casos antes de editar. Ejecutar `build`, `diff`, `bench`, pruebas de casos nuevos y `gate`. Revisar los hallazgos de forma independiente, conectar el módulo y repetir la CLI completa. Mantener un mecanismo de vuelta al original hasta la retirada de los enlaces temporales. Una prueba con delegación a Python no acredita una implementación en Rust.

## Decisiones

- [ADR-001](DECISIONS.md#adr-001-alcance) define el alcance de la aplicación.
- [ADR-002](DECISIONS.md#adr-002-equivalencia) exige revisar cualquier diferencia antes de aceptarla.
- [ADR-003](DECISIONS.md#adr-003-primera-unidad) establece la transición por unidades y la primera frontera de datos.

- [ADR-004](DECISIONS.md#adr-004-escritorio) describe Qt, CXX y Rust.
- [ADR-005](DECISIONS.md#adr-005-inventario-y-dependencias) identifica las dependencias locales.
- [ADR-006](DECISIONS.md#adr-006-retorno-y-evidencia) documenta las restricciones de la transición.

## Registro de asignaciones del 14 de diciembre de 2026

El trabajo de este punto de control se ha integrado. Las asignaciones se conservan como historial. Los pendientes figuran en la tabla de flujos y [HANDOFF.md](HANDOFF.md).

| Responsable | Archivos en rust/ | Casos |
| --- | --- | --- |
| Codex | `core-rs/`, `app/`, `fixtures/` | Compresión, redondeo, TIFF con ICC, exposición, versionado, integración y reproducción |
| Recetas | `recipe-rs/`, `fixtures/recipe*` | Recetas YAML y JSON, guardas científicas, precedencia y errores |
| Color | `color-rs/`, `fixtures/color*` | ΔE76, ΔE2000 y estadística de color |
| QA | `qa-rs/`, `fixtures/qa*` | Comparación de informes, etiquetas acentuadas, errores, salidas JSON |
| Color, desde las 13:23 | `chart-rs/`, `fixtures/chart*` | Detección manual ColorChecker e IT8, muestreo y errores |
| QA, desde las 13:23 | `proof-rs/`, `fixtures/proof*` | Identidades Ed25519 y comprobación de firmas Proof |
| Recetas, desde las 13:25 | `calibration-rs/`, `fixtures/calibration*` | Perfil de revelado y calibración por neutros, límites y errores |
| Codex, desde las 13:25 | `raw-rs/`, `fixtures/raw*`, `app/src/` | Revelado con LibRaw, metadatos, integración CLI y comprobaciones de reversión |
| Color, desde las 13:35 | `desktop/` | Escritorio Qt sin pantalla, apertura TIFF, previsualización y exportación |
| QA, desde las 13:35 | `json-rs/` | Formato JSON de los informes y firmas |
| Recetas, desde las 13:41 | `cgats-rs/`, `fixtures/cgats*` | Exportación CGATS, valores D50 y rechazos |
| Codex, desde las 13:41 | `app/src/cli.rs`, `app/src/units/`, `app/tests/`, `fixtures/check_native.py` | Conexión de unidades, telemetría sin datos personales, pruebas con Python desactivado y ayuda |
| Codex, desde las 13:44 | `color-rs/src/port.rs`, `app/src/raw.rs`, `roi-rs/`, `fixtures/roi*`, `app/src/roi.rs` | Funciones de la biblioteca matemática del sistema, tipos EXIF y caché de regiones MTF |
| Recetas, desde las 13:44 | `app/src/cgats.rs` | Integración de archivos CGATS |
| QA, desde las 13:44 | `app/src/qa.rs`, `proof-rs/` | Adaptador de QA y firma de prueba en exportación |
| QA, desde las 13:48 | `tools-rs/`, `fixtures/tools*`, `app/src/tools.rs` | Búsqueda de herramientas, estado, versiones y errores |
| Codex, desde las 13:48 | `app/src/npz.rs`, `app/src/profile.rs`, `fixtures/profile*`, `app/src/diagnostics.rs`, `fixtures/diagnostics*`, `diagnostics-rs/` | NPZ, validación con Argyll y diagnóstico de componentes |
| Recetas, desde las 13:51 | `d50-rs/`, `color-rs/` | Compartir la transformación Lab a XYZ con CGATS y volver a comprobar las dos unidades |
| Color, desde las 13:54 | `metadata-rs/`, `fixtures/metadata*`, `app/src/metadata.rs` | Inspección de metadatos y Proof |
| Codex, desde las 13:54 | `app/src/batch.rs`, `app/src/profile.rs`, `fixtures/check_batch.py` | Selección de entradas, precondiciones y directorios de salida del lote, validación de perfiles reales y errores |
| Recetas, desde las 13:59 | `performance-rs/`, `fixtures/performance*`, `app/src/performance.rs` | Medición y configuración en ubicaciones temporales |
| Codex, desde las 14:00 | `app/src/environment.rs`, `app/reference_env.py`, `fixtures/environment*` | Inventario y diagnóstico del entorno de color |
| QA, desde las 14:00 | `c2pa-rs/`, `fixtures/c2pa*`, `app/src/c2pa.rs` | Lector y validación de la procedencia |
| Color, desde las 14:00 | `builder-rs/`, `fixtures/builder*`, `app/src/builder.rs` | Construcción de perfiles con Argyll y cálculo de errores |
| Codex, desde las 14:07 | `workflow-rs/`, `fixtures/workflow*`, `app/src/workflow.rs`, `chart-rs/src/port*` | Normalización de la receta de perfilado, selección y reparto de capturas, comprobación de la carta y proyecciones |
| Color, desde las 14:13 | `chart-rs/`, `app/src/geometry.rs`, `app/src/units/chart_pixels.rs` | Proyección manual sobre cuadriláteros |
| Codex, desde las 14:13 | `verify.py`, `app/tests/`, `fixtures/check_*`, `build_local.py` | Pruebas sin delegación y compilación local de los dos ejecutables |
| Recetas, desde las 14:15 | `desktop/` | Edición no destructiva, guardado de recetas, inspección y exportación desde el escritorio |
| Codex, desde las 14:21 | `app/src/batch.rs`, `app/src/develop.rs`, `app/reference_env.py`, `fixtures/check_batch.py` | Lotes TIFF con ICC de cámara, auditoría y Proof local, nombres, compresión, errores y manifiesto |
| Codex, desde las 14:26 | `app/src/cli.rs`, `app/src/units/`, `app/src/usage.rs`, `app/reference_env.py`, `fixtures/check_usage.py` | Ayuda, opciones obligatorias, errores de sintaxis y literales de los 22 subcomandos |
| Codex, desde las 14:30 | `core-rs/`, `app/src/develop.rs`, `desktop/`, `fixtures/check_formats.py` | Lectura de TIFF monocromo, RGB y RGBA, con y sin compresión, y PNG. Comparar revelado, auditoría y visor |
| Codex, desde las 14:40 | `fixtures/check_release.py`, `verify_units.py`, `build_local.py` | Comprobar los binarios de entrega, el retorno por unidad, la revocación global y la integridad de los informes |
| Codex, desde las 14:43 | `session-rs/`, `desktop/`, `fixtures/session*` | Reapertura de sesiones normales y antiguas, normalización de metadatos y cola, guardado de la receta en el estado, preservación de perfiles |

| Codex, desde las 15:00 | `desktop/` | Restaurar la disposición visual de las tres pestañas de referencia, comparar capturas y probar la navegación sin mostrar ventanas |

La publicación, la firma de instaladores y la retirada del original quedan fuera de esta etapa.
