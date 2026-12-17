# ProbRAW · Formulario RAW y perfiles de la distribución

17 de diciembre de 2026 · Windows x64 y Ubuntu 22.04 amd64 en WSL2 · **En validación**

[Paquetes y fuentes](../README.md) · [Comparar el formulario](../target/formulario-raw-7hcv24j4/ProbRAW-formulario.html) · [Ver las tres pestañas](../target/formulario-raw-7hcv24j4/ProbRAW-comparacion.html) · [Revisión anterior](../consola_rutas/RESULTADO.md) · [Pendientes](../HANDOFF.md)

**Decisión de alcance.** La validación de macOS queda aplazada por indicación del usuario. Se mantiene el soporte previsto. Esta entrega cubre los dos entornos de prueba indicados. Se ha conservado la referencia Python y se han recompilado el escritorio y la consola. Los paquetes son locales.

## Perfiles y guardado

Al abrir una carta DNG sintética en Ubuntu desde el paquete aislado, el visor mostraba la foto. Al editar la receta, el escritorio anterior indicaba que faltaba ProPhoto RGB y se perdía el cambio. El archivo ya estaba en `tools/argyll/ref`. El mismo problema hacía que la consola anterior devolviera 125 al revelar sin indicar el directorio de perfiles. El TIFF inicial usado para explorar el fallo no ejercitaba el guardado automático de los RAW.

El [buscador compartido](../shared/profile.rs) consulta las carpetas indicadas por el usuario y después la que acompaña al ejecutable. Conserva las búsquedas externas y la preferencia del perfil Adobe RGB original sobre ClayRGB. El cambio funciona en una carpeta con espacios y caracteres acentuados, desde otro directorio de trabajo y sin añadir ArgyllCMS al PATH del usuario.

| Revelado sin indicar el directorio ICC | Windows anterior | Windows actual | Ubuntu anterior | Ubuntu actual |
| --- | ---: | ---: | ---: | ---: |
| ProPhoto RGB | 0 | 0 | 125 | 0 |
| sRGB | 0 | 0 | 125 | 0 |
| Adobe RGB | 0 | 0 | 125 | 0 |

En ambos sistemas los tres TIFF y sus tres lineales coinciden por SHA-256 con los obtenidos al indicar el directorio explícitamente, tanto con la versión actual como con la anterior. La prueba coteja el ICC incrustado, el copiado a la salida y la huella registrada en la receta. También verifica el original y ejecuta `verify-proof` sobre cada resultado correcto. Se desactiva C2PA en este ensayo para separar la selección de color de la firma. Los ensayos generales sí incluyen C2PA.

Windows usó el AdobeRGB1998 instalado. Ubuntu usó ClayRGB1998 del paquete. Los perfiles de referencia de los dos entornos tienen huellas distintas. Los lineales de esta carta coinciden entre sistemas. Los TIFF finales se compararon contra el control de su propio entorno. [Datos de Windows](results/windows/perfiles.json) y [datos de Ubuntu](results/linux/perfiles.json).

La [prueba de escritorio con el paquete de Ubuntu](results/linux/raw/x11.json) produce nueve capturas y usa eventos X11 en un servidor privado. Se editó y borró la ruta de receta. Se eligió [Lineal](results/linux/raw/lineal.png) con borde 0, se escribió 5 y se cerró el proceso. Al [volver a abrir el archivo](results/linux/raw/reabrir.png) se recuperó el 5. Al seleccionar DCB se conservó ese valor y al [restablecer](results/linux/raw/restablecer.png) volvió a 0. En los cuatro estados se verificaron el método y el borde en disco, la huella del ICC y el SHA-256 del DNG. La prueba selecciona Lineal con el ratón. En una exploración previa, Fin seguido de Intro con la lista abierta dejó DCB seleccionado en Ubuntu. Esa ruta de teclado queda pendiente. Las pruebas de Inicio y Fin con el control cerrado son independientes.

## Formulario RAW

A 370 px la beta deja fuera del área visible el centro del botón para restablecer y la acción de borrar la ruta. El panel anterior de Rust los adelantaba repartiendo las acciones en varias filas. La revisión conserva la fila a esa anchura, abrevia las etiquetas visibles y mantiene el texto completo para accesibilidad y ayuda. Con menos espacio, el panel apila las acciones y permite desplazarse en vertical.

| Medición | Windows | Ubuntu |
| --- | ---: | ---: |
| Desbordamiento horizontal de la beta a 370 px | 98 px | 303 px |
| Desbordamiento horizontal de Rust a 370 px | 0 px | 0 px |
| Anchuras de Rust sin desplazamiento horizontal | 13/13 | 13/13 |
| Píxeles RGB distintos de la beta a 370 px, Rust anterior | 130.555 | 163.502 |
| Píxeles RGB distintos de la beta a 370 px, Rust actual | 106.241 | 117.346 |
| Píxeles distintos acumulados en 13 anchos, Rust anterior | 1.067.705 | 1.458.506 |
| Píxeles distintos acumulados en 13 anchos, Rust actual | 795.004 | 1.122.709 |
| Ventanas completas idénticas a la beta | 8/48 | 8/48 |
| Posiciones y tamaños idénticos en cuatro ventanas | 88/100 | 88/100 |

Se midieron 280, 320, 360, 370, 371, 380, 420, 465, 470, 520, 640, 680 y 930 px. El regreso a 370 px produce la misma captura en las tres versiones. Esa repetición queda fuera de la suma. Algunas anchuras individuales tienen más diferencias. En los anchos donde la beta cabe, los ocho campos y tres botones conservan exactamente sus rectángulos. En la ventana de trabajo habitual conservan posición vertical y altura los tres campos con diferencias, la ruta, el método y el borde. Restituir su anchura original reintroduciría el recorte. Se solicita revisión visual de esa adaptación. Los planos RGB del visor comparados sí son idénticos.

La [galería del formulario](../target/formulario-raw-7hcv24j4/ProbRAW-formulario.html) incluye los PNG sin redimensionar. La opción «Tamaño real» mantiene la relación de un píxel CSS por píxel de imagen. Playwright comprobó 28 cambios por tamaño de navegador, con las tres imágenes tanto ajustadas como a tamaño real, en 1440 × 900 y 390 × 844. Los tamaños del navegador se refieren al informe. Las mediciones de la aplicación se realizaron con Qt.

El menú comienza con DCB, DHT, AHD, AAHD, VNG, PPG, Lineal y AMaZE. En Windows quedan disponibles cinco opciones nativas adicionales al final. En Ubuntu AMaZE aparece desactivado y se identifica la limitación de LibRaw. La sonda probó 13 selecciones activas en Windows y siete en Ubuntu. Comprobó el identificador de receta y la etiqueta. Esto no acredita por sí solo la calidad de cada algoritmo en todas las cámaras.

Cada sistema completó 320 pasos de Tab en RAW y 336 en Nitidez. Se comprobó la rueda en siete controles con y sin foco. En Borde, el paso de rueda sin foco cambia el 0 de la beta a 1. Rust conserva el 0 hasta dar el foco al campo. Se conserva esta diferencia para revisión. [Medidas del panel](results/paneles.json) · [Windows](results/windows/actual.json) · [Ubuntu](results/linux/actual.json).

## Pruebas y límites

| Comprobación repetida con estos ejecutables | Windows | Ubuntu |
| --- | ---: | ---: |
| Casos autónomos, incluidos 20 errores previstos | 40/40 | 40/40 |
| Pruebas Rust de la consola más el NEF adicional | 89 + 1 | 90 + 1 |
| Pruebas Rust del escritorio más dos con NEF | 142 + 2 | 144 + 2 |
| Argumentos y procesos con coincidencia directa | 1.492 + 32 | 1.492 + 32 |
| Casos específicos de consola con coincidencia directa | 60/79 | 62/79 |
| Recorridos generales con coincidencia directa | 86/91 | 87/91 |
| TIFF de los recorridos generales idénticos a Python | 19/19 | 19/19 |

En los 79 casos se mantienen las diferencias justificadas en la [revisión de consola](../consola_rutas/RESULTADO.md), incluidos doce conflictos de salida y la receta con valores no finitos. Los 91 recorridos generales difieren en la política de rendimiento, la fecha de CGATS, las ubicaciones de C2PA y, en Windows, el orden de parámetros en dos acciones de los metadatos firmados. Las comparaciones directas incluyen esos campos. No se han normalizado para mejorar el recuento. Los ensayos de colores, sensores, sesiones y cobertura heredados de revisiones anteriores se identifican por sus huellas. El inventario de 1.306 entradas de Rust Anything identifica el trabajo del proyecto y no mide por sí solo la equivalencia.

La compilación autónoma y Clippy pasaron en ambos sistemas. En Windows persiste una advertencia del enlazador en `chart-pixels`. Se extrajeron los paquetes, se verificaron los inventarios de 695 archivos en Windows y 221 en Ubuntu y se reconstruyó el bloque de datos del instalador desde el ZIP. Dos pruebas del DEB instalaron, reinstalaron, retiraron y purgaron en un entorno aislado. Se volvió a comprobar la medición MTF por X11. Quedan pendientes el uso interactivo en Windows con pantallas físicas y las diferencias de interfaz, resultados e informes indicadas en el [registro de continuidad](../HANDOFF.md). La instalación de Windows en una máquina independiente y la publicación quedan fuera de lo verificado.

## Comprobación reproducible

Desde la raíz del proyecto o de las fuentes extraídas, con las dependencias de [compilación y prueba](../README.md) y los diez archivos de [paquetes y galerías](paquetes.sha256) en `rust/target/formulario-raw-7hcv24j4/`, ejecutar sin optimización de Python.

```text
python rust/verify_units.py --sources
python rust/formulario_raw/comprobar.py --packages
python rust/formulario_raw/comprobar.py --strict
```

Se esperan los códigos 0, 0 y 1. El último mantiene abiertas las diferencias. El inventario del código y las huellas de las pruebas están en [sources.json](sources.json) y [SHA256SUMS](SHA256SUMS).

Para repetir las pruebas, trabajar en carpetas privadas nuevas. Preparar el [entorno nativo](../distribucion/REPRODUCIR.md) y compilar con `python rust/build_local.py --standalone`, añadiendo `--bundle-qt` en Ubuntu. Usar el [empaquetado con los manuales](../manual_nativo/RESULTADO.md). ANTERIOR y ACTUAL son las carpetas de cada distribución extraída que contienen los dos ejecutables. Los perfiles se prueban sin exponer los programas del sistema en PATH. El resultado del ejecutable anterior depende de los perfiles de cada equipo.

```text
python rust/formulario_raw/verificar_icc.py ANTERIOR ACTUAL PRIVADO/icc
python rust/formulario_raw/paquete_x11.py ACTUAL/probraw-ui PRIVADO/raw
python rust/barra_mtf/paquete_x11.py ACTUAL/probraw-ui PRIVADO/mtf
```

Las dos últimas órdenes son exclusivas de Linux y usan Xvfb. Para la [prueba de las ventanas](../rutas/RESULTADO.md#comprobación-reproducible) y la del formulario, configurar `QT_QPA_PLATFORM=offscreen`, `PROBRAW_NATIVE_GUI` y `PROBRAW_NATIVE_CLI` con los binarios y bibliotecas de cada revisión. FUENTES_ANTERIORES es el [ZIP anterior](../target/probraw-0.4.4-rust-fuentes-consola-rutas-ausekanw.zip). Las sondas instrumentan copias temporales. Una [segunda compilación de la sonda anterior](results/repetir_sonda.json) reprodujo todas las medidas, acciones y huellas de las capturas en ambos sistemas. Cambió el hash del ejecutable de prueba. Para medir la revisión anterior, seleccionar sus binarios antes de ejecutar la orden correspondiente. Repetir también las [pruebas de consola](../consola_rutas/RESULTADO.md#comprobación-reproducible) usando como anterior la revisión de consola.

```text
python rust/formulario_raw/sonda.py PRIVADO/sonda_anterior FUENTES_ANTERIORES
python rust/formulario_raw/sonda.py PRIVADO/sonda_actual
python rust/formulario_raw/probar.py PRIVADO/beta
python rust/formulario_raw/probar.py PRIVADO/anterior PRIVADO/sonda_anterior
python rust/formulario_raw/probar.py PRIVADO/actual PRIVADO/sonda_actual
```

Para reconstruir la galería con las mismas medidas y los PNG originales de cada sistema, indicar las seis carpetas que contienen `prueba.json`. En otras máquinas, conservar los resultados en una copia independiente para comparar las diferencias de fuentes, Qt y escalado.

```text
python rust/formulario_raw/galeria.py SALIDA.html W/beta W/anterior W/actual L/beta L/anterior L/actual
```

El archivo [navegador.js](navegador.js) se ejecuta con `playwright-cli run-code --filename` sobre la galería abierta en un navegador de prueba sin interfaz visible. El [resultado](results/navegador.json) incluye dimensiones, cambios y errores.
