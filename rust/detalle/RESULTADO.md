# Nitidez, reducción de ruido y aberración cromática

**16 de diciembre de 2026. Migración en validación.** En Windows x64 y Ubuntu 22.04 amd64 en WSL2 se han comprobado la consola y el escritorio autónomos. La lógica de estos ajustes está escrita en Rust. El adaptador gráfico utiliza Qt 6 y C++. Se conserva [Python](../../src/probraw) para contrastar el comportamiento.

[Aplicaciones](../README.md) · [Comparador de 780 parejas](../target/detalle-4zxq_5bl/ProbRAW-detalle.html) · [Huellas](paquetes.sha256) · [Funciones declaradas](../migration/matriz.html) · [Etapa anterior](../gradacion/RESULTADO.md)

## Comportamiento del panel

En «Ajustar / Aplicar», abrir «Nitidez». En la versión anterior faltaban opciones y explicaciones en los campos de receta. Al activar la precisión no se conservaba la preferencia. Había diferencias en el encuadre, los valores guardados y las muestras de los TIFF. La [captura de resultados anterior](results/windows/anterior.json) permite contrastar esos fallos con el [recorrido actual](results/windows/final.json).

- Los seis controles modifican la imagen. Los campos de receta conservan las cuatro opciones y las ayudas de la referencia. Son de consulta.
- «Restablecer» deshace los cambios de nitidez, ruido y aberración en una sola operación y conserva los demás grupos. Un arrastre con varios valores intermedios se puede deshacer de una vez.
- La casilla de precisión conserva el ajuste en `preview/precision_detail_1to1`. Al activarla con el RAW a la vista se mantiene el encuadre. Se comprueban el texto de estado, el estado guardado y la escala.
- Con la imagen completa de 1.440 × 960 ajustada al visor, el arrastre usa una vista de 720 × 480. La reducción continúa brevemente tras soltar el control. En las muestras tomadas a los 2,45 segundos se recuperan los 1.440 × 960. El ensayo se repite con la casilla desactivada y activada.

El [editor](../desktop/src/editor/white.rs) conserva los ajustes y el historial de cada foto. La [interfaz](../desktop/src/widgets.cpp) gestiona el arrastre y la solicitud de la vista final. La [transformación](../desktop/src/adjustments/detail.rs) reproduce el orden de las operaciones del filtro gaussiano, la conversión de color y los pesos de interpolación de rojo y azul. Se han comprobado las rutas de cálculo de estos dos equipos x86-64. Otras combinaciones de procesador, compilador y biblioteca de referencia requieren sus propias pruebas.

## Ensayos numéricos

La [prueba de precisión](precision.py) compila una copia temporal de los módulos del programa mediante un [ejecutable de prueba](precision.rs). Compara las muestras y sus huellas con la [referencia](../../src/probraw/raw/preview.py). Se usaron NumPy 2.4.6 y OpenCV 4.13.0.

En los dos sistemas, las 20 combinaciones sobre ocho tamaños dan 160 comparaciones coincidentes en cada una de las tres representaciones, coma flotante de 32 bits, 8 bits y 16 bits. Se incluyen anchos impares, una única fila y una única columna. En la medición anterior diferían 705 muestras de 16 bits con corrección lateral y 779 con el conjunto de ajustes.

Se ensayan además todas las posiciones enteras de los seis controles por separado, con valores complementarios fijos y siete anchuras entre 9 y 720. Las 985 posiciones por anchura dan **6.895 ensayos coincidentes por sistema** en coma flotante. No se ha recorrido el producto cartesiano de los seis controles.

[Precisión en Windows](results/windows/precision.json) · [Precisión en Ubuntu](results/linux/precision.json) · [Antes en Windows](results/windows/precision_anterior.json) · [Antes en Ubuntu](results/linux/precision_anterior.json)

## Recorrido desde la apertura hasta la exportación

El [ensayo](color.py) crea una sesión temporal con dos tamaños de DNG Bayer, probados por separado. En cada ejecución comprueba la integridad de siete archivos, incluido un derivado previo, y registra los pasos de la [interfaz Python](referencia.py) y del [controlador de prueba para Qt](dialog.inc). Este último se compila aparte. Las claves, la configuración y las carpetas de trabajo son temporales. Las pruebas de firma utilizan una dirección de sellado local.

En la imagen de 720 × 480 se comprueban 25 pasos. Se ajusta el radio por teclado, se aplican reducción de ruido y corrección lateral, se despliega el panel, se cambia la preferencia de precisión y se arrastra un control. Se exporta en cinco momentos distintos, incluidos el restablecimiento y la vuelta a la foto tras seleccionar un TIFF. La tabla cuenta muestras individuales de canal de 16 bits distintas frente a Python. La comparación del archivo completo se hace por SHA-256.

| Derivado | Ajuste | Windows anterior | Ubuntu anterior | Windows actual | Ubuntu actual |
| --- | --- | ---: | ---: | ---: | ---: |
| v002 | Enfoque y radio | 196 | 198 | 0 | 0 |
| v003 | Con reducción de ruido | 618 | 711 | 0 | 0 |
| v004 | Con corrección lateral | 12.038 | 11.922 | 0 | 0 |
| v005 | Restablecer | 0 | 0 | 0 | 0 |
| v006 | Recuperar al volver a la foto | 12.038 | 11.922 | 0 | 0 |

La imagen de 1.440 × 960 añade 18 pasos y dos exportaciones. Se comprueba que deshacer el segundo arrastre recupera el valor 185 y que rehacer recupera el valor 149, con el mismo RGB que tenía cada ajuste en reposo.

En cada plataforma coinciden los **43 estados, 43 paneles y siete TIFF completos**, además de los siete informes de selección. En las ejecuciones independientes, 41 de los 43 archivos de ajustes difieren en las fechas de actualización o de exportación. Los siete documentos de prueba difieren en la fecha UTC y los campos de firma asociados. Todos se verifican. La repetición de Python con la fecha de firma de Rust reproduce los siete documentos. El comparador conserva también las ventanas con el tiempo realmente medido.

[Windows, foto pequeña](results/windows/final.json) · [Windows, foto grande](results/windows/amplia.json) · [Ubuntu, foto pequeña](results/linux/final.json) · [Ubuntu, foto grande](results/linux/amplia.json)

## Diseño e interacción

Se comparan ventanas completas a la misma escala. Las capturas del panel y las repeticiones de control se cuentan aparte. Se examina todo el RGB, incluida la barra inferior. El [comparador local](../target/detalle-4zxq_5bl/ProbRAW-detalle.html) contiene las imágenes directamente y se puede consultar sin conexión.

| Serie | Parejas | RGB idéntico |
| --- | ---: | ---: |
| Nitidez, ventanas directas | 86 | 29 |
| Nitidez, paneles | 86 | 86 |
| Nitidez, ventanas con duración común | 86 | 86 |
| Gradación, paneles, ventanas y control temporal | 144 | 96 |
| Balance de blancos, paneles, ventanas y control temporal | 126 | 86 |
| Tres pestañas y ventanas en tres tamaños | 72 | 72 |
| Navegación y controles temporales | 112 | 100 |
| Aplicación y atajos de teclado en X11 | 46 | 46 |
| Dos recorridos de aumento y vista A/B en X11 | 22 | 2 |
| **Total** | **780** | **603** |

En la serie de nitidez coinciden directamente 13 de 43 ventanas en Windows y 16 de 43 en Ubuntu. Las otras muestran tiempos de ajuste distintos. El control con la misma duración da 43 de 43 en cada sistema. Las mediciones reales se mantienen en el recuento estricto.

**Vista A/B en X11.** En la [primera ejecución](results/linux/pantalla.json), además de las cifras de duración, Rust conservó el texto «Comparar original / resultado» en `rejilla_ab` y `rueda_ab` tras apartar el puntero. El cambio de texto ocupa el rectángulo de (6, 883) a (182, 896). En la [repetición](results/linux/repeticion.json) con el mismo programa solo cambiaron las cifras de duración. Ambas series se conservan. Falta aislar la causa del mensaje transitorio.

**Gradación tras rehacer.** Se repite el [hallazgo de gradación](../gradacion/RESULTADO.md#diferencia-para-revisar) en Windows y Ubuntu. Los 19 controles y las cuatro exportaciones coinciden. Al aplicar otro ajuste tras rehacer, Python muestra la vista anterior incluso tras esperar 9,2 segundos. Rust presenta la imagen que después exportan ambos programas. Se conservan las capturas `gradacion` y `reposo` y sigue pendiente la revisión de la diferencia.

## Paquetes y cobertura

En cada sistema han pasado 40 casos de consola, entre ellos 20 errores esperados. Las dos pruebas con NEF de 8.288 × 5.520 han reproducido los cuatro archivos de cada salida byte a byte. Han pasado 46 pruebas de consola, cinco de carta y 97 de escritorio en Windows o 98 en Ubuntu. También se comprueban Clippy, la firma, los dos sentidos del recorrido de selección, la cola y la recuperación de perfiles.

Los paquetes de Windows contienen 678 archivos registrados y los de Ubuntu 208. Los ejecutables usan bibliotecas nativas. Los paquetes excluyen Python, claves de prueba y originales de cámara. Se ha comprobado el instalador de Windows por extracción. La instalación, reinstalación, retirada, instalación y purga del DEB se ensayaron dos veces en entornos aislados. El equipo anfitrión conserva su instalación.

Se aplica la secuencia de [Craft Anything](../functional/INFORME.md) de contrastar requisitos, medir el comportamiento inicial, cambiar el programa y repetir las pruebas. [Rust Anything](../contratos/README.md) sigue indicando 1.288 entradas sin acreditar en [Windows](results/windows/obligaciones.json) y 1.289 en [Ubuntu](results/linux/obligaciones.json), sin exenciones. Incluye símbolos internos. Es un inventario distinto de la matriz de funciones.

La equivalencia estricta sigue abierta. Quedan la prueba nativa de macOS, la revisión de los avisos y diferencias de [rutas y C2PA](../entradas/RESULTADO.md), la cobertura pendiente y los casos visuales descritos. En Ubuntu AMaZE da `missing_gpl3` y código 2 en ambos programas. En Windows está disponible.

## Comprobación reproducible

1. Extraer las [fuentes](../target/probraw-0.4.4-rust-fuentes-4zxq_5bl.zip). Situar los cuatro paquetes y el HTML del [manifiesto](paquetes.sha256) en `rust/target/detalle-4zxq_5bl/`. Desde la raíz de la copia, ejecutar con Python 3.12 y Pillow, sin optimización.

```text
python rust/detalle/comprobar.py --packages
python rust/detalle/comprobar.py --strict
```

La primera orden comprueba el inventario de fuentes, la integridad de la evidencia, los paquetes y las imágenes incrustadas. La segunda devuelve 1 al quedar diferencias o plataformas pendientes. Ambas conservan los resultados desfavorables.

2. Para repetir los ensayos, seguir la [preparación de Windows y Ubuntu](../monitor/REPRODUCIR.md). Definir las rutas del SDK de Qt y las bibliotecas nativas. En Ubuntu añadir `--bundle-qt` a la orden de compilación. Apuntar `PROBRAW_NATIVE_CLI` y `PROBRAW_NATIVE_GUI` a los ejecutables obtenidos. Activar `PROBRAW_NATIVE_ONLY=1`, `QT_QPA_PLATFORM=offscreen`, `PROBRAW_QA_VISOR=1`, `ICC_DETERMINISTIC=1`, `PYTHONPATH=src` y `C2PA_TIMESTAMP_URL=http://127.0.0.1:1/stamp` con perfiles temporales. Usar directorios nuevos.

```text
python rust/build_local.py --standalone --nef
python rust/detalle/precision.py rust/target/precision-actual.json
python rust/detalle/compilar.py
python rust/detalle/color.py --control rust/target/ensayo-detalle
python rust/detalle/color.py --control --large rust/target/ensayo-amplio
python rust/gradacion/compilar.py
python rust/gradacion/color.py --control rust/target/ensayo-color
python rust/blanco/compilar.py
python rust/blanco/color.py --keyboard rust/target/ensayo-blanco
rust-anything obligations . --check --json
```

Las comparaciones de interfaz guardan los resultados antes de devolver 1 si encuentran diferencias. Para la prueba adicional de X11 repetir el [recorrido del visor](../aumento/pantalla.py) en dos directorios vacíos, cada vez con el ejecutable extraído del DEB y con un servidor Xvfb aislado. El [comparador](comparar.py) usa las capturas del ensayo registrado en esta carpeta y sus huellas. El HTML local incorpora los PNG y se puede consultar sin instalar el programa.
