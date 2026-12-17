# Migración del escritorio de ProbRAW

Estudio inicial de la referencia Python. Consultar [el mapa de implementación](../MAP.md) para conocer las funciones ya integradas y sus límites.

Revisión del 14 de diciembre de 2026 sobre `ec38bcf`. La propuesta deja abierta la elección del adaptador. Las pruebas posteriores ejercitan PySide6 en modo sin pantalla. La interfaz nativa en Rust sigue pendiente.

## Decisión propuesta

Mantener `probraw-ui` en PySide6 mientras se trasladan los cálculos y la persistencia a Rust. En cada paso, comparar las dos implementaciones con la misma sesión de prueba. A continuación, probar **Qt 6 Widgets con CXX-Qt** en un visor aislado. El objetivo sería retirar Python del escritorio conservando Qt, los controles, los atajos y la gestión del color.

El [punto de entrada](../../src/probraw/gui.py) compone una ventana Qt Widgets a partir de [módulos por tarea](../../src/probraw/ui/window/) y [controles personalizados](../../src/probraw/ui/widgets.py). Entre ellos hay un visor derivado de `QLabel`, editor de curvas, histograma RGB, gamut y gráficas MTF. El [mapa de arquitectura](../../docs/ARCHITECTURE.es.md) separa los controles de la gestión de sesiones y del procesado.

| Opción | Ventaja para ProbRAW | Coste que conviene comprobar |
| --- | --- | --- |
| [CXX-Qt](https://kdab.github.io/cxx-qt/book/getting-started/1-qobjects-in-rust.html) y Qt Widgets | Permite implementar objetos Qt en Rust, exponer señales y conectarlos a controles Qt. | Requiere compilador C++ y SDK de Qt. Verificar los controles disponibles y aislar los eventos o el dibujo que requieran un adaptador C++. La [integración con CMake](https://kdab.github.io/cxx-qt/book/getting-started/5-cmake-integration.html) genera cabeceras para estos objetos. |
| [Qt Bridge for Rust](https://doc.qt.io/qtbridge-rust/index.html) con QML | Expone la lógica Rust a una vista declarativa. | Obliga a rehacer las vistas y las interacciones de Widgets. La documentación recomienda CXX-Qt para Widgets. [Qt Bridges](https://doc.qt.io/qtbridges/) describe la versión preliminar, con Qt 6.10 o superior y macOS arm64 experimental. |

En el equipo revisado, el `qmake` del PATH apunta a Qt 6.5.3. También existen el `qmake` y la configuración de CMake de Widgets en `G:\Qt\6.8.3\mingw_64`. El entorno Python declara PySide6 6.11.0. Para el prototipo de Windows conviene fijar el mismo SDK en `QMAKE` y en CMake, usar Rust GNU y MinGW compatibles con ese SDK y registrar las versiones. La [guía de CXX-Qt](https://kdab.github.io/cxx-qt/book/getting-started/index.html) especifica cómo elegir `qmake` y limita su cobertura habitual de CI de escritorio a x86-64. Se necesita una comprobación propia en Apple Silicon.

## Casos de equivalencia que faltan en una prueba de CLI

La [guía de Rust Anything](https://github.com/erkamyaman/rust-anything/blob/main/docs/whole-apps.md) cubre comandos, servicios y bibliotecas. Conviene reproducir además secuencias de eventos de escritorio y comparar estado, señales, píxeles y archivos. [El banco de pruebas Qt actual](../../tests/test_gui_session_paths.py) utiliza `offscreen` y aísla las preferencias. Pasaron las 275 pruebas en Windows. En Ubuntu bajo WSL2 pasaron 274 y se omitió una específica de rutas de Windows.

| Prueba propuesta | Qué cotejar con la versión original |
| --- | --- |
| Abrir sesión, cambiar de imagen y volver | Rutas transferibles y heredadas, perfil por archivo y persistencia de `.probraw.json`. Comprobar que una carga tardía del archivo anterior no modifica la selección. Véanse [sesiones](../../src/probraw/ui/window/session_state.py) y [cargas](../../src/probraw/ui/window/preview_load.py). |
| Cambiar de escala, recortar y marcar una región MTF | Verificar el mismo píxel a escala real, la zona visible, los límites del recorte y la reproyección de coordenadas cuando la imagen reducida se sustituye por la original. Comprobar también pantallas con escalas distintas. Véanse [herramientas](../../src/probraw/ui/window/image_tools.py) y [MTF](../../src/probraw/ui/window/mtf.py). |
| Cambiar el ICC del monitor y repetir la exportación | Comparar el búfer de pantalla por separado. Las muestras Lab deben esperar al píxel real y el histograma completo se calcula antes de la transformación de monitor. El cambio de monitor debe conservar los valores de análisis y el TIFF maestro. Contrastar perfiles manual y del sistema, fallo de conversión y paridad entre regiones y cuadro completo con [las pruebas de color](../../tests/test_display_color.py) y [las de previsualización](../../tests/test_preview.py). |
| Arrastrar una curva, soltar, deshacer y rehacer | Comparar curva por canal, geometría, muestras, actualización al soltar y escrituras. [El historial](../../src/probraw/ui/window/edit_history.py) evita estados consecutivos idénticos y conserva hasta 80 estados. [Las pruebas de interacción](../../tests/test_preview_interaction_performance.py) separan el arrastre del cambio consolidado. |
| Encolar dos archivos, provocar un error y cerrar con tareas pendientes | Contrastar el progreso de cada archivo, la conservación del fallo en cola, el descarte de resultados obsoletos y el cierre acotado de tareas. Solo el hilo principal debe modificar los widgets, según [Qt](https://doc.qt.io/qt-6/threads-qobject.html). Véanse [tareas](../../src/probraw/ui/window/tasks.py) y [cola](../../src/probraw/ui/window/session_queue.py). |

Un primer ensayo útil compara una imagen RGB de ancho impar y una actualización parcial del visor con los mismos datos. `ImagePanel.set_rgb_u8_image` hace una copia en formato RGB888. Al cruzar desde Rust hay que respetar los bytes por fila y mantener el búfer vivo durante todas las copias que [QImage](https://doc.qt.io/qt-6/qimage.html) comparta. Empezar copiando el búfer evita que el visor lea memoria liberada. Verificar que el RGB ya convertido al monitor conserve su tratamiento de color.

## Preferencias, traducción y distribución

- Conservar los identificadores `ProbRAW` de aplicación y organización, el almacenamiento nativo de [QSettings](https://doc.qt.io/qt-6/qsettings.html) y el modo INI cuando se especifica `PROBRAW_SETTINGS_DIR` o la variable heredada `NEXORAW_SETTINGS_DIR`. El [código de inicio](../../src/probraw/ui/window/core.py) establece la precedencia.
- Mantener español como idioma efectivo incluso con configuración `en` o `auto`, según [la resolución actual](../../src/probraw/i18n.py) y [sus pruebas](../../tests/test_i18n.py). Conservar [el catálogo inglés](../../locales/en.ts) y su [recurso compilado](../../src/probraw/resources/locales/en.qm). Si se cambia la compilación a [Qt Linguist y CMake](https://doc.qt.io/qt-6/qtlinguist-cmake-qt-add-translations.html), cotejar textos, contextos y marcadores. Comprobar por separado la extracción de cadenas que vivan en Rust.
- [Windows](../../packaging/windows/probraw.spec) y [macOS](../../packaging/macos/probraw.spec) usan PyInstaller. [Debian](../../packaging/debian/build_deb.sh) y [Arch](../../packaging/arch/PKGBUILD) preparan entornos Python. Para la edición nativa, evaluar el [despliegue Qt mediante CMake](https://doc.qt.io/qt-6/qt-generate-deploy-app-script.html) y probar cada paquete en una máquina limpia, con iconos, perfiles, catálogos, bibliotecas y complementos de plataforma. Comprobar ambos ejecutables y la localización de `probraw mtf-roi-worker` junto al lanzador gráfico, que usa el [flujo MTF empaquetado](../../src/probraw/ui/window/mtf.py).

La revisión visual final en monitores reales sigue pendiente incluso si pasan las pruebas sin pantalla. El cambio de lanzadores se puede posponer hasta que el escritorio instalado reproduzca las secuencias y la comprobación de color en cada plataforma.
