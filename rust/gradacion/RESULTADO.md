# Gradación de color, tono y contraste en ProbRAW

**16 de diciembre de 2026. Migración en validación.** Las pruebas cubren Windows x64 y Ubuntu 22.04 amd64 en WSL2. La consola y el programa de escritorio funcionan sin delegar en Python. El adaptador gráfico utiliza Qt 6 y C++. Mantener [Python](../../src/probraw) como referencia temporal.

[Paquetes](../README.md) · [Comparador de 511 parejas](../target/gradacion-hzlrua69/ProbRAW-gradacion.html) · [Huellas](paquetes.sha256) · [Matriz de funciones](../migration/matriz.html) · [Etapa anterior](../blanco/RESULTADO.md)

## Qué ha cambiado

En «Ajustar / Aplicar», desplegar «Gradacion de color». El botón «Restablecer gradacion» recupera los ocho valores en un único paso del historial. «Restablecer tono» conserva la gradación, la intensidad y el balance de blancos. Al cambiar una foto, los controles se guardan en la mochila de ajustes con el tipo numérico que utiliza la referencia. Al deshacer se restaura también la hoja de muestras. Las rutas de las muestras usan el separador del sistema.

El [cálculo compartido](../desktop/src/adjustments.rs) conserva la precisión de las operaciones escalares antes de convertir sus resultados a la precisión de los píxeles. La conversión afecta a la anchura de las transiciones, el matiz de cada región, la intensidad y la saturación. En Windows con MinGW, la potencia de precisión simple usa la misma función de la biblioteca de ejecución universal de Windows que NumPy. Los exponentes 2 y 0,5 se resuelven mediante producto y raíz cuadrada.

## Resultados de la prueba de color

El [recorrido](color.py) crea una sesión temporal con un DNG Bayer de 720 × 480, un TIFF, otros archivos de prueba y un derivado previo que se debe conservar. Registra el hash de los siete archivos antes y después de cada ejecución. El [controlador de prueba](dialog.inc) se compila aparte. La [referencia](referencia.py) ejecuta las acciones en los controles de Python. El perfil, la carpeta de ajustes y la identidad de firma son temporales. Las pruebas utilizan una dirección local de sellado, sin acudir a servicios de sellado externos.

En cada sistema se comparan 24 pasos. Se abre la sección, se cambia el matiz por teclado, se restablece, se deshace, se rehace, se vuelve a graduar, se espera, se combinan los ajustes de luz y color, se restablecen los dos grupos por separado y se cambia de foto antes de volver al RAW. La tabla indica cuántas muestras individuales de canal diferían en los TIFF RGB de 16 bits. El verificador comprueba además la igualdad del archivo completo por SHA-256 y del texto de los informes.

| Derivado | Operación | Windows anterior | Ubuntu anterior | Windows actual | Ubuntu actual |
| --- | --- | ---: | ---: | ---: | ---: |
| v002 | Gradación | 55 | 57 | 0 | 0 |
| v003 | Gradación, luz e intensidad | 171 | 171 | 0 | 0 |
| v004 | Restablecer tono y gradación, conservar intensidad | 1.036.799 | 1.036.799 | 0 | 0 |
| v005 | Reaplicar y volver del TIFF al DNG | 171 | 171 | 0 | 0 |

Los cuatro informes coinciden en cada sistema. Las versiones v003 y v005 son idénticas. Las firmas de ambos programas se verifican con el RAW y el derivado. Con relojes independientes difieren las fechas de la mochila, la fecha de emisión y los campos firmados que dependen de ella. El control separado repite Python con las fechas de emisión de Rust y las duraciones de ajuste registradas. En él coinciden los cuatro documentos firmados. Los resultados directos permanecen en el mismo registro.

La [prueba numérica](precision.py) utiliza una rampa de grises y una permutación de color que recorre los 65.536 niveles de cada canal. Comprueba 393.216 componentes por combinación. De las 20 combinaciones, las 20 coinciden bit a bit en coma flotante de 32 bits y tras cuantizar a 8 y 16 bits en ambos sistemas. La versión anterior discrepaba en 342 componentes de 16 bits con la gradación sola y en 468 en Windows y 467 en Ubuntu al combinar los ajustes.

[Recorrido en Windows](results/windows/final.json) · [Recorrido en Ubuntu](results/linux/final.json) · [Valores de Windows](results/windows/precision.json) · [Valores de Ubuntu](results/linux/precision.json)

## Diferencia para revisar

En el comparador, elegir la serie «Color con tiempo común · gradación» y revisar `rehacer`, `gradacion`, `reposo` y `guardarcolor`. Los 19 controles, el panel, la resolución y la escala coinciden durante todo el recorrido. Con tiempos comunes coinciden 22 de las 24 ventanas completas en cada sistema.

En `gradacion` y `reposo` la referencia mantiene el RGB de `rehacer`, incluso tras la pausa de 9,2 segundos. Rust presenta el RGB que se ve en los dos programas al exportar en `guardarcolor`. Las huellas del búfer de imagen se calculan sin los bytes de relleno de Qt. La comparación de ventanas utiliza todos los píxeles, incluido el cronómetro. La discrepancia permanece abierta, sin exención ni aprobación implícita.

El [historial de Python](../../src/probraw/ui/window/edit_history.py) invalida la [clave de vista previa](../../src/probraw/ui/window/preview_cache.py) al cambiar el estado. El [controlador asíncrono](../../src/probraw/ui/window/preview_render.py) ignora los resultados cuya clave no coincide con la última cargada. En Rust, el siguiente ajuste conserva la resolución completa hasta la siguiente carga. El archivo exportado coincide en los dos programas.

## Comparación visual

El comparador contiene 511 parejas, incluidas las repeticiones de control. Hay 405 pares con coincidencia exacta del RGB. La serie directa conserva 102 diferencias de ventana relacionadas con el indicador de tiempo o con la imagen tras rehacer. Las cuatro restantes son las dos capturas de la imagen tras rehacer por sistema, repetidas a tiempo común. Los paneles y las ventanas completas se contabilizan por separado.

| Serie | Pares | RGB idéntico |
| --- | ---: | ---: |
| Gradación, paneles, ventanas y control temporal | 144 | 96 |
| Balance de blancos, paneles, ventanas y control temporal | 126 | 90 |
| Tres pestañas y ventanas en tres tamaños | 72 | 72 |
| Navegación, selección y controles temporales | 112 | 100 |
| X11, incluyendo teclado, visor y duración | 57 | 47 |

## Comprobaciones de regresión

Los 21 estados del balance de blancos por teclado, sus paneles y el TIFF coinciden en ambos sistemas. Las 21 ventanas coinciden al usar la misma duración. En cada sistema se comprueban las tres pestañas a la misma escala en tres tamaños, con 36 vistas sin diferencias. En X11 se comprueban además 43 vistas y tres acciones por teclado. La navegación del visor en X11 registra por separado el indicador de duración.

Los paquetes de Windows incluyen 678 archivos registrados y los de Ubuntu 208. Los manifiestos incluyen los ejecutables y las dependencias, sin intérprete Python ni claves de prueba. En Ubuntu se comprueba la instalación, reinstalación, retirada, nueva instalación y purga en dos entornos aislados. El instalador de Windows se comprueba mediante la extracción de su contenido. No se instala la aplicación en el sistema del usuario.

Las pruebas de escritorio pasan en Windows (94) y Ubuntu (95), junto con las 46 de la aplicación de consola y las cinco de carta en cada sistema. Se verifican 40 casos de consola por sistema, 20 positivos y 20 errores esperados. La prueba NEF de 8.288 × 5.520 compara los cuatro archivos de salida tanto con el balance inicial como con el modificado. AMaZE da resultado positivo en Windows y devuelve `missing_gpl3` y código 2 en Ubuntu, como la referencia.

### Estado de la migración

La comprobación general de [Rust Anything](../contratos/README.md) devuelve 1 y registra 1.288 entradas sin cubrir en [Windows](results/windows/obligaciones.json) y 1.289 en [Ubuntu](results/linux/obligaciones.json). Este recuento incluye elementos internos del código de referencia. La equivalencia de un recorrido no acredita automáticamente todas las funciones del inventario. Se conserva la separación entre la referencia, las pruebas previas, el cambio de código, la repetición y la discrepancia pendiente que se utiliza en la [revisión funcional con Craft Anything](../functional/INFORME.md). El [informe de entradas](../entradas/RESULTADO.md) registra las diferencias en nombres Unicode de Windows, guiones iniciales, avisos y diagnóstico de C2PA. Falta la ejecución nativa en macOS y la decisión sobre las discrepancias abiertas.

## Comprobación reproducible

1. Extraer las [fuentes](../target/probraw-0.4.4-rust-fuentes-hzlrua69.zip). Situar los cuatro paquetes y el HTML del [manifiesto](paquetes.sha256) en `rust/target/gradacion-hzlrua69/`. Desde la raíz de la copia, ejecutar con Python 3.12 y Pillow, sin optimización.

```text
python rust/gradacion/comprobar.py --packages
python rust/gradacion/comprobar.py --strict
```

La primera orden comprueba el inventario de fuentes, la integridad de la evidencia, los paquetes y las imágenes incrustadas. La segunda devuelve 1 al quedar diferencias o plataformas pendientes. Ambas conservan los resultados desfavorables.

2. Para repetir los ensayos, seguir la [preparación de Windows y Ubuntu](../monitor/REPRODUCIR.md). Definir las rutas del SDK de Qt y las bibliotecas nativas. En Ubuntu añadir `--bundle-qt` a la orden de compilación. Apuntar `PROBRAW_NATIVE_CLI` y `PROBRAW_NATIVE_GUI` a los ejecutables obtenidos. Activar `PROBRAW_NATIVE_ONLY=1`, `QT_QPA_PLATFORM=offscreen`, `PROBRAW_QA_VISOR=1`, `ICC_DETERMINISTIC=1`, `PYTHONPATH=src` y `C2PA_TIMESTAMP_URL=http://127.0.0.1:1/stamp` con perfiles temporales. Usar directorios nuevos.

```text
python rust/build_local.py --standalone --nef
python rust/gradacion/precision.py rust/target/precision-actual.json
python rust/gradacion/compilar.py
python rust/gradacion/color.py --control rust/target/ensayo-color
python rust/blanco/compilar.py
python rust/blanco/color.py --keyboard rust/target/ensayo-blanco
rust-anything obligations . --check --json
```

Las comparaciones de interfaz guardan los resultados antes de devolver 1 si encuentran diferencias. El [comparador](comparar.py) usa las capturas del ensayo registrado en esta carpeta y sus huellas. El HTML local incorpora los PNG y se puede consultar sin instalar el programa.
