# Ventanas bajas y acceso a los controles

ProbRAW 0.4.4 · 16 de diciembre de 2026 · Windows x64 y Ubuntu 22.04 amd64 en WSL2

[Paquetes y fuentes](../README.md) · [Galería de ventanas bajas](../target/altura-y1k4g6w4/ProbRAW-compacto.html) · [Comparador a igual tamaño](../target/altura-y1k4g6w4/ProbRAW-altura.html) · [Huellas](paquetes.sha256)

**El escritorio cabe ahora en una ventana de 1280 × 700 o 1366 × 768.** En estas pruebas se conservan las tres pestañas, la fotografía y el acceso a los campos inferiores. Python y la [versión Rust anterior](../panel_mtf/RESULTADO.md) superaban la altura solicitada. Se mantiene abierta la revisión de los cambios de diseño.

## Altura solicitada y altura obtenida

Se comprobó la geometría de Qt y se leyeron las dimensiones de los PNG guardados por el programa. Las columnas de Windows y de Ubuntu recogen la altura efectiva anterior. En cada plataforma coincidían la beta y la versión previa de Rust.

| Solicitud | Windows anterior | Ubuntu anterior | Rust actual en ambos sistemas |
| --- | --- | --- | --- |
| 1280 × 700 | 1280 × 890 | 1280 × 858 | 1280 × 700 |
| 1366 × 768 | 1366 × 890 | 1366 × 858 | 1366 × 768 |
| 1440 × 900 | 1440 × 900 | 1440 × 900 | 1440 × 900 |

El tamaño de 1366 × 768 que figura en la [comparación anterior](../panel_mtf/RESULTADO.md) es el solicitado. Las imágenes comparadas entonces medían 1366 × 890 y 1366 × 858 respectivamente. La coincidencia de las dos aplicaciones en aquellas capturas no demostraba que la ventana cupiera en 768 píxeles de alto.

El formulario de Sesión imponía una altura mínima incluso con otra pestaña activa. Al reducir ese límite también intervenían Nitidez y Muestras. La altura mínima de la ventana pasó de 890 a 552 píxeles en Windows y de 858 a 540 en Ubuntu en el entorno de prueba. La menor altura comprobada de principio a fin fue 700 píxeles.

- **Sesión.** El [formulario desplazable](../desktop/src/layout.h) permite ir desde la raíz de la sesión hasta la ruta de derivados y volver al principio. Al cambiar el foco se mantiene visible el control completo, incluido el contorno del campo de texto.
- **Nitidez.** El [panel](../desktop/src/panels.h) mantiene fijas las gráficas cuando caben junto a los ajustes. En ventanas bajas integra la cabecera y los mandos en una única zona desplazable. Los gráficos conservan los 320 píxeles de alto. Se comprobó el paso de la vista compacta a la amplia.
- **Muestras.** La beta permitía hacer clic en «Limpiar tomas», aunque comprimía la etiqueta. En Windows el botón medía 74 píxeles de ancho y el estilo pedía 114. En Ubuntu medía 75 y pedía 127. Rust reserva 133 y 144 píxeles respectivamente. Se puede desplazar el panel para llegar al extremo derecho y regresar a «Cuentagotas Lab». Este cambio altera la posición de tablas y fichas también a gran altura cuando el panel sigue siendo estrecho.
- **Inicio.** Sin geometría guardada recuperable, la [ventana](../desktop/src/startup.inc) solicita empezar maximizada cuando los 1800 × 1020 iniciales superan la zona disponible. La prueba de alturas fuerza tamaños de ventana concretos. Queda por comprobar el primer inicio y el cambio entre monitores físicos, con sus marcos, escalas y barras del sistema.

## Qué se probó

En cada sistema, el [control del escritorio](dialog.inc) envió 102 pulsaciones de Tab en tres tamaños. En cada tamaño necesitó 15 para ir de la raíz a la última ruta de la sesión, 10 para pasar de «Seleccionar borde» al tamaño de píxel y 9 para llegar desde allí a la última acción de perfiles de Nitidez. También se probaron cambios directos de foco. En 36 puntos por sistema se comprobó que el control tenía el foco, que su rectángulo era visible completo y que el centro correspondía al propio control o a uno de sus hijos. El ensayo de «Limpiar tomas» comprueba su acceso sin borrar datos.

La [galería](../target/altura-y1k4g6w4/ProbRAW-compacto.html) contiene 56 capturas sin recortes, con opción de visualización 1:1. En cada combinación de plataforma y altura hay siete imágenes del ejecutable distribuido y siete de una copia instrumentada para las pruebas de teclado. Las rutas de carpetas temporales pueden aparecer en pantalla. El [comparador](../target/altura-y1k4g6w4/ProbRAW-altura.html) conserva por separado 122 pares al mismo tamaño. Se recorrieron las 56 imágenes y los 122 pares con Playwright en un navegador sin interfaz y se comprobaron sus dimensiones.

| Comparación por plataforma | Windows | Ubuntu |
| --- | --- | --- |
| Ventanas idénticas a 1800 × 1020 | 8/12 | 8/12 |
| Ventanas idénticas a 1440 × 900 | 8/12 | 8/12 |
| Ventanas idénticas a 1366 de ancho y la altura real de la beta | 8/12 | 8/12 |
| Ventanas idénticas a 1280 de ancho y la altura real de la beta | 2/12 | 2/12 |
| Superposiciones de cartas idénticas | 13/13 | 13/13 |
| Planos de color idénticos en los cuatro tamaños comunes y los dos compactos | 12/12 | 12/12 |

Coinciden **52 de 96 ventanas completas** y **26 de 26 cartas**. La comparación usa todos los píxeles de cada par de ventanas a igual tamaño. A partir de 1366 píxeles de ancho difieren Nitidez y tres vistas de Muestras. Se mantienen las posiciones y dimensiones de 23 de los 25 controles medidos. En 1280 difiere además la barra de herramientas del visor, que ocupa 626 × 38 frente a 602 × 40. Esto afecta a varias capturas de la pestaña de ajuste. Se mantienen 22 de 25 rectángulos en esa anchura. Los dos planos RGB de la carta, de 1.036.800 valores cada uno, coinciden sin tolerancia. Estos recuentos describen imágenes y controles concretos. El [inventario de 34 grupos](../estado/cobertura.html) es anterior a estos recorridos y la cobertura funcional sigue abierta.

## Pruebas de regresión

Se repitieron los cinco recorridos de [Nitidez y MTF](../panel_mtf/RESULTADO.md) con sus 57 estados por sistema. Las mediciones se contrastaron con la beta y con las curvas de la versión anterior. Se conservan la protección del TIFF, el cambio de selección y los 1.613 registros de los CSV.

Las pruebas de escritorio pasaron en Windows (112) y Ubuntu (113), junto con Clippy. Se verificaron el revelado de TIFF y NEF, las sesiones, los informes del inspector y las dos rutas de prueba de firma. Las dos instalaciones del DEB en espacios privados sin red repitieron las cinco operaciones de instalación, reinstalación y retirada, con 223 entradas y tres pares de capturas de teclado idénticos por repetición. El instalador de Windows se verificó mediante su huella y estructura. No se instaló sobre el equipo de trabajo.

En consola se repitieron los 91 casos por sistema. Coinciden los 91 códigos de salida y flujos de error y 87 resultados completos. En ambos sistemas difieren las rutas y bibliotecas del diagnóstico C2PA, la hora de generación de ajustes y la fecha de CGATS. En Windows también difiere el orden de parámetros de un manifiesto. En Ubuntu interviene la memoria disponible en dos pruebas de ajuste. Los TIFF, PNG e ICM confrontados permanecen iguales. Los registros conservan las diferencias de [Windows](results/windows/diferencias.json) y [Ubuntu](results/linux/diferencias.json). La compilación incluye además una serie separada de 40 casos, los 40 correctos. En Ubuntu, la comprobación de AMaZE continúa devolviendo `missing_gpl3` y código 2.

**Alcance.** Las aplicaciones distribuidas se probaron sin delegar en Python. El escritorio usa Qt 6 con adaptador C++. Python sigue como referencia temporal y herramienta de prueba. Los ensayos principales usan Qt fuera de pantalla a escala 1. La prueba de teclado tras instalar el DEB usa X11 virtual privado. Siguen pendientes macOS, los escritorios físicos, los diálogos nativos, los recorridos funcionales sin cubrir y la revisión explícita de las diferencias. El control estricto permanece abierto.

## Comprobación reproducible

Desde la raíz de las fuentes, sin la opción de optimización de Python, colocar los seis archivos de [paquetes.sha256](paquetes.sha256) en `rust/target/altura-y1k4g6w4` para verificar también el contenido de los paquetes y las galerías. El segundo comando devuelve 1 con las diferencias pendientes.

```text
python rust/altura/comprobar.py --packages
python rust/altura/comprobar.py --strict
rust-anything obligations . --evidence --json
```

Para repetir la prueba con datos nuevos, seguir la [preparación por sistema](../monitor/REPRODUCIR.md) y la [guía de empaquetado](../distribucion/REPRODUCIR.md). Usar una carpeta privada de prueba nueva para PRUEBA y las rutas absolutas de PROBRAW_NATIVE_GUI y PROBRAW_NATIVE_CLI. Usar QT_QPA_PLATFORM=offscreen, PROBRAW_NATIVE_ONLY=1, ICC_DETERMINISTIC=1, PYTHONPATH=src y C2PA_TIMESTAMP_URL=http://127.0.0.1:1/stamp. Las pruebas de interfaz generan imágenes sintéticas. Las copias instrumentadas comparten el destino de compilación, por lo que los comandos deben ejecutarse en orden.

```text
python rust/altura/ventana.py --sizes 1800x1020 1440x900 1366x768 1280x700
python rust/muestras/sonda.py
python rust/sesiones/esperar.py --sizes 1800x1020 1440x900 1366x890 1280x890
python rust/altura/recoger.py VENTANA MUESTRAS PRUEBA/windows
python rust/altura/compilar.py
python rust/altura/probar.py PRUEBA/final
python rust/altura/beta.py PRUEBA/beta
```

VENTANA y MUESTRAS son las carpetas impresas al inicio por `ventana.py` y `esperar.py`. En Ubuntu sustituir 890 por 858 en las dos últimas alturas de `esperar.py` y guardar en PRUEBA/linux. Para obtener una nueva medición de nitidez repetir a continuación el [ensayo de medición y exportación](../panel_mtf/RESULTADO.md#comprobación-reproducible). La prueba de geometría guarda las dos dimensiones de la referencia y la candidata antes de cotejar las imágenes a tamaño común.
