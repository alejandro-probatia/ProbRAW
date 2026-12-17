# Encuadre, nitidez a escala real y comparación A/B

**16 de diciembre de 2026. Migración en validación.** En Windows x64 y Ubuntu 22.04 amd64 en WSL2 coinciden las 218 imágenes visibles del nuevo ensayo. También coinciden los 16 TIFF de 16 bits y sus 16 informes de revelado. Las ventanas completas y los documentos fechados siguen teniendo diferencias.

[Paquetes](../README.md) · [Comparador sin conexión](../target/encuadre-1ezyy5rg/ProbRAW-encuadre.html) · [Huellas](paquetes.sha256) · [Matriz de funciones](../migration/matriz.html) · [Etapa anterior](../detalle/RESULTADO.md)

## Qué se ha corregido

En «Ajustar / Aplicar» abrir el DNG, ampliar al 100 %, desplazar el encuadre y arrastrar la nitidez. Activar la comparación A/B, mover cada imagen, ampliar con la rueda y volver a «Encajar». Comprobar también el TIFF seleccionado al salir del RAW. El trabajo sigue la secuencia de [Craft Anything](../functional/INFORME.md) de contrastar el objetivo, conservar una medición previa, implementar y repetir el recorrido.

- En «Antes» faltaba la transformación de exposición y gamma al preparar los datos del sensor. Ahora [Rust](../desktop/src/screen.rs) aplica la receta de lectura antes de la transferencia de pantalla. Se conservan las rutas independientes del TIFF y las muestras originales.
- El [visor de Qt](../desktop/src/viewport.inc) delimita la región visible con 32 píxeles de margen en coordenadas de la fuente. El [editor en Rust](../desktop/src/editor/tone_histogram.rs) recorta antes de ejecutar los filtros. La actualización parcial se limita a la vista individual sin rotación y sin herramientas incompatibles. Al ampliar en A/B se utiliza la imagen completa. Los cambios de encuadre no crean operaciones de edición.
- El [controlador](../desktop/src/widgets.cpp) distingue la carga inicial a escala real, los desplazamientos y la caché. Al volver a encajar durante un arrastre utiliza 720 × 480 y recupera 1440 × 960 en reposo. Se comprueba el paso entre RAW y TIFF sin perder la profundidad de lectura.

## Medición de las imágenes

La referencia usa los [controles Python](referencia.py) y la aplicación migrada usa un [controlador de prueba](dialog.inc) compilado en una copia separada. Los ensayos se ejecutan sin mostrar ventanas en el escritorio. El [lector RGB](paneles.py) compara cada píxel de la fotografía que pinta el visor y registra la diferencia máxima por canal. Las ventanas completas se cotejan aparte sin ocultar la barra inferior. El ensayo comprueba las huellas de los siete archivos de entrada y utiliza claves temporales y una dirección local de sellado.

| Recorrido por plataforma | Pasos | Imágenes idénticas en Windows | Imágenes idénticas en Ubuntu |
| --- | ---: | ---: | ---: |
| 1:1 anterior | 22 | [21/22](results/windows/solo0-visor.json) | [21/22](results/linux/solo0-visor.json) |
| A/B anterior | 18 | [16/32](results/windows/dual0-visor.json) | [16/32](results/linux/dual0-visor.json) |
| 1:1 actual | 22 | [22/22](results/windows/rapida-visor.json) | [22/22](results/linux/rapida-visor.json) |
| 1:1 con espera | 23 | [23/23](results/windows/pausa-visor.json) | [23/23](results/linux/pausa-visor.json) |
| A/B actual | 18 | [32/32](results/windows/doble-visor.json) | [32/32](results/linux/doble-visor.json) |
| A/B con espera | 18 | [32/32](results/windows/doblepausa-visor.json) | [32/32](results/linux/doblepausa-visor.json) |

En la versión anterior diferían hasta 53 niveles por canal en «Antes», 161 en «Después» al arrastrar y 109 en el TIFF al cambiar de archivo. A/B cuenta por separado los dos lados de los catorce pasos en que aparecen juntos. Los otros cuatro pasos muestran una sola fotografía. Los cuatro recorridos actuales por sistema suman 81 pasos y 109 imágenes. La ventana se mide a 1440 × 900 con Qt 6.11.0, escala 1 y 96 ppp.

Cada recorrido acciona dos veces la exportación y contrasta los TIFF v002 y v003, el informe de cada operación y la verificación de la firma. Los originales y el primer derivado se conservan. Se comprueban los estados del zoom, la posición, el cursor, el ajuste fino, el historial y los seis deslizadores. Al deshacer la corrección del azul se conserva la del rojo. Todos los paneles de controles coinciden en los 162 pasos. En este tamaño de ventana los dos programas muestran parte de los textos de algunos botones de MTF recortada. La coincidencia visual conserva esta limitación.

## Diferencias observadas

En la prueba rápida se esperan como mínimo 680 ms después de pulsar «Zoom 1:1». El segundo recorrido amplía la espera a 2500 ms y comprueba también la caducidad de los mensajes. Los tiempos se miden por separado. El control repite Python con el tiempo de Rust cuando Python tiene una medición. Mantiene el indicador vacío si la referencia sigue mostrando `-- ms`.

| Ventana completa | Windows | Ubuntu |
| --- | ---: | ---: |
| Capturas idénticas con tiempos independientes | 8/81 | 8/81 |
| Capturas idénticas en la repetición de control | 76/81 | 79/81 |
| Estados idénticos sin el contador de duración | 80/81 | 78/81 |

- En [Windows](results/windows/pausa.json) al ampliar queda el marcador de tiempo vacío en Python en los cuatro recorridos. En Rust ya hay una duración. En la primera [navegación por carpetas](results/windows/carga.json) ocurrió también en tres pasos. Se conserva esa ejecución junto a la [repetición](results/windows/normal.json). Con [el RAW seleccionado](results/windows/reves.json) el indicador vacío se ve en la comparación directa y la repetición sí muestra un tiempo.
- En [Ubuntu](results/linux/rapida.json) dos pasos rápidos, `real` y `encuadre`, muestran una huella distinta del búfer completo. La zona que se ve coincide. En una segunda ejecución de Python cambia de nuevo la huella al desplazar y expira un mensaje en `ruido`. Al [esperar](results/linux/pausa.json) coinciden todos los estados y las 23 ventanas de control.
- Al soltar el deslizador en A/B con espera, «Vista previa cargada» ya ha caducado en Rust y sigue en Python. En el siguiente paso ambas barras coinciden. Se conserva el instante de la diferencia en [Windows](results/windows/doblepausa.json) y [Ubuntu](results/linux/doblepausa.json). La expiración está configurada a ocho segundos en ambos programas. El instante de finalización de la carga varía.
- Las fechas en los archivos de edición y las fechas, huellas del contenido firmado y firmas en los justificantes cambian entre ejecuciones. Todas las firmas se verifican y los justificantes coinciden al repetir con la misma hora y clave de prueba. Las diferencias directas se mantienen abiertas.

## Resto de la aplicación

El [comparador](comparar.py) recoge **1.607 pares, 1.250 idénticos**. Incluye la línea de partida, capturas de la aplicación, imágenes individuales y repeticiones de control. El total describe la colección de imágenes y no mide un porcentaje de funcionalidades completadas. Las tres pestañas coinciden en 72 comparaciones de escritorio a 1366 × 768, 1440 × 900 y 1800 × 1020. En X11 coinciden las 43 capturas de aplicación y tres de teclado. De las once del [visor X11](results/linux/pantalla.json), ocho difieren en los dígitos de duración.

Se han repetido los recorridos de [nitidez](results/windows/final.json), [arrastre](results/linux/amplia.json), [balance de blancos](results/windows/blanco.json), [gradación](results/linux/gradacion.json) y selección. Sigue pendiente la imagen anterior que retiene Python tras rehacer y volver a graduar. Los TIFF y los informes de esas cuatro exportaciones coinciden en cada sistema.

Los [resultados de Windows](results/windows/checks.json) y [Ubuntu](results/linux/checks.json) incluyen 100 y 101 pruebas de escritorio, 46 de la aplicación y 5 de cartas en cada sistema. Las comprobaciones de compilación registran 40 casos de consola y dos revelados NEF a 8288 × 5520 con cuatro archivos idénticos en cada uno. Los paquetes contienen el motor Rust, la interfaz con su adaptador Qt 6 en C++ y sus bibliotecas. El ZIP de Windows y el TAR.GZ de Ubuntu contienen 678 y 208 archivos de aplicación respectivamente, además del manifiesto. El DEB se ha probado dos veces en entornos aislados.

[Rust Anything](../contratos/README.md) repitió los 40 casos en la consola autónoma de cada sistema sin recurrir a Python. Las [correspondencias de cobertura](../cobertura/README.md) se mantienen. El inventario de 1.306 entradas tiene 1.213 sin acreditar en [Windows](results/windows/obligaciones.json) y 1.215 en [Ubuntu](results/linux/obligaciones.json). Incluye símbolos internos y se cuenta aparte de la matriz de 34 funciones. Los casos locales privados quedan fuera del archivo de fuentes.

La comprobación estricta mantiene abiertas las diferencias anteriores, la [lectura de rutas y el diagnóstico C2PA](../entradas/RESULTADO.md), la cobertura y la ejecución nativa en macOS. El diagnóstico de AMaZE da resultado positivo en Windows y `missing_gpl3` con código 2 en ambos programas de Ubuntu. Python sigue como referencia temporal. No se ha aprobado ninguna excepción.

## Comprobación reproducible

1. Extraer las [fuentes](../target/probraw-0.4.4-rust-fuentes-1ezyy5rg.zip). Situar los cuatro paquetes y el HTML del [manifiesto](paquetes.sha256) en `rust/target/encuadre-1ezyy5rg/`. Desde la raíz de la copia, ejecutar con Python 3.12 y Pillow, sin optimización.

```text
python rust/encuadre/comprobar.py --packages
python rust/encuadre/comprobar.py --strict
```

La primera orden comprueba el inventario de fuentes, la integridad de la evidencia, los paquetes y las imágenes incrustadas. La segunda devuelve 1 al quedar diferencias o plataformas pendientes. Ambas conservan los resultados desfavorables.

2. Para repetir los ensayos, seguir la [preparación de Windows y Ubuntu](../monitor/REPRODUCIR.md). Definir las rutas del SDK de Qt y las bibliotecas nativas. En Ubuntu añadir `--bundle-qt` a la orden de compilación. Apuntar `PROBRAW_NATIVE_CLI` y `PROBRAW_NATIVE_GUI` a los ejecutables obtenidos. Activar `PROBRAW_NATIVE_ONLY=1`, `QT_QPA_PLATFORM=offscreen`, `PROBRAW_QA_VISOR=1`, `ICC_DETERMINISTIC=1`, `PYTHONPATH=src` y `C2PA_TIMESTAMP_URL=http://127.0.0.1:1/stamp` con perfiles temporales. Usar directorios nuevos.

```text
python rust/build_local.py --standalone --nef
python rust/encuadre/compilar.py
python rust/encuadre/color.py --control rust/target/rapida
python rust/encuadre/color.py --control --settled rust/target/pausa
python rust/encuadre/color.py --control --dual rust/target/doble
python rust/encuadre/color.py --control --dual --settled rust/target/doblepausa
python rust/encuadre/paneles.py rust/target/rapida rust/target/rapida-visor.json
python rust/encuadre/paneles.py rust/target/pausa rust/target/pausa-visor.json
python rust/encuadre/paneles.py rust/target/doble rust/target/doble-visor.json
python rust/encuadre/paneles.py rust/target/doblepausa rust/target/doblepausa-visor.json
python rust/detalle/compilar.py
python rust/detalle/color.py --control rust/target/ensayo-detalle
python rust/detalle/color.py --control --large rust/target/ensayo-amplio
python rust/gradacion/compilar.py
python rust/gradacion/color.py --control rust/target/ensayo-color
python rust/blanco/compilar.py
python rust/blanco/color.py --keyboard rust/target/ensayo-blanco
rust-anything obligations . --check --json
```

Las comparaciones de interfaz guardan los resultados antes de devolver 1 si encuentran diferencias. Ejecutar cada orden por separado. El lector de fotografías devuelve 0 en los cuatro recorridos actuales. Para X11, usar [el ensayo del visor](../aumento/pantalla.py) y el ejecutable extraído del DEB en Xvfb aislado. Para repetir el inventario seguir la [guía de cobertura](../cobertura/README.md) en el entorno local que contiene los casos. Un entorno sin esos casos produce otro recuento. El HTML conserva los PNG originales y se puede consultar sin instalar el programa.
