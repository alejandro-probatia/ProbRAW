# ProbRAW · Color de los marcadores y medición de muestras

17 de diciembre de 2026 · Windows x64 y Ubuntu 22.04 amd64 en WSL2

[Cobertura de los 34 grupos](cobertura.html) · [Paquetes](../README.md) · [Comparar las tres pestañas](../target/marcadores-lab-moweh6s6/ProbRAW-comparacion.html) · [Cambios de referencia](../lecturas_lab/lecturas.html) · [Huellas](paquetes.sha256) · [Pendientes](../HANDOFF.md)

**La revisión está pendiente de aceptación.** La beta permite elegir un color en la tabla y en las fichas de Muestras, tal como indica el [manual](../../docs/MANUAL_USUARIO.es.md). Al cambiar el espacio de comparación se perdía esa elección. Editar una nota a continuación guardaba el color automático en la mochila. La compilación anterior de Rust reproducía el defecto. La validación de macOS se aplaza y queda fuera de este recuento.

## Cómo reproducir la pérdida de color

1. Abrir la imagen y crear tres muestras. Situar las dos primeras sobre el mismo punto para poder comparar el color manual con el automático.
2. Elegir magenta para la primera en la tabla y amarillo claro para la tercera en las fichas. Cancelar otra elección. En el TIFF, deshacer y rehacer el cambio.
3. Cambiar el conjunto de referencia a Patrón, pulsar F5, añadir una cuarta lectura y cambiar el espacio B de sRGB a Adobe RGB (1998).
4. En el TIFF aplicar −1 EV. Escribir una nota, cambiar de foto, volver y abrir en otro proceso.

| Momento en el TIFF | Beta y Rust anterior | Rust en revisión |
| --- | --- | --- |
| Tras elegir los colores | #ff00ff y #ffff80 | #ff00ff y #ffff80 |
| Tras cambiar el espacio B | #003299 y #ff7a00 | #ff00ff y #ffff80 |
| Al volver a abrir | #003299 y #ff7a00 | #ff00ff y #ffff80 |

En el escritorio de prueba se conservan los dos colores y el contraste del texto tras el cambio de espacio, el cambio de imagen y el reinicio. El segundo marcador sigue siendo automático y pasa de #003299 a #001854 con −1 EV. Los colores personalizados se conservan también en el NEF. La prueba unitaria del [editor](../desktop/src/editor/samples.rs) fallaba antes del cambio y pasa ahora en los dos sistemas.

**Decisión de formato pendiente.** Esta compilación añade el booleano opcional `marker_manual` con valor `true` a la muestra personalizada en `color_samples.samples` del archivo `.probraw.json`. Se mantiene el esquema v1. Si la marca está ausente, la muestra sigue el cálculo automático. Las mochilas antiguas carecen de información para distinguir el origen de cada color. Para fijarlo hay que volver a elegirlo en esta compilación. No se han convertido archivos del usuario. No se garantiza que una beta que vuelva a escribir la mochila conserve la nueva propiedad.

## Comprobaciones de color

Se compararon la [beta](referencia.py), la compilación anterior y la nueva mediante [acciones Qt](ensayo.inc) en perfiles de usuario temporales. Los ejecutables instrumentados están separados de los paquetes. Se comprobaron 15 estados del TIFF y 12 del NEF, con una segunda apertura en un proceso nuevo en cada caso. Se verificaron las huellas de los originales, el contenido de las mochilas y su estabilidad tras volver a abrir.

| Por sistema | TIFF RGB de 16 bits | NEF de 8288 × 5520 |
| --- | --- | --- |
| Lecturas repetidas entre estados | 48 | 38 |
| Píxeles de las tres zonas | 81, 25, 1 | 289, 25, 1 |
| Celdas de ΔE76, ΔE00 y ΔC* comprobadas en Rust | 144 de 144 | 114 de 114 |
| Celdas desactualizadas en la beta | 18 | 18 |

La ventana de 17 × 17 en la esquina del TIFF contiene 9 × 9 píxeles válidos. Se cotejaron las medianas con los valores conocidos del [patrón](probar.py). Para el NEF se invirtió la codificación de gamma 1,8 de cada lectura y se comprobó el valor entero de 16 bits en el [TIFF lineal](lineal.py). Las 86 observaciones incluyen repeticiones de las mismas posiciones. Respecto a la versión anterior de Rust coinciden todas las celdas de la tabla y todos los datos de las lecturas salvo las propiedades del marcador.

En el TIFF, la beta siguió dando los valores anteriores al aplicar −1 EV. En Rust las mediciones cambian con la exposición. La mochila guardó la lectura obtenida al editar la nota y, al reabrir sin esa receta, el visor midió el original de nuevo. La prueba comprueba ambos estados por separado.

**Conjunto de referencia.** El [recálculo independiente](contraste.py) parte de las coordenadas Lab de las muestras y usa la media del conjunto activo, la distancia euclídea, CIEDE2000 de Little CMS y la diferencia de cromas. Tras cambiar el conjunto y después de F5, la beta mostraba 0,00 en la primera diferencia ΔE76 del TIFF. El cálculo dio 191,56. En Rust coincidieron las 258 cifras a la precisión de la tabla. Se mantiene pendiente la revisión del [cambio de referencia y del conjunto vacío](../lecturas_lab/RESULTADO.md).

**Segundo motor de color.** También se transformaron las entradas RGB a Lab con Little CMS 2.12 en Ubuntu usando el perfil ProPhoto de cada paquete. Frente a Argyll, la mayor diferencia absoluta por componente Lab fue 0,009823 redondeada hacia arriba. Al repetir las comparaciones sobre esas coordenadas distintas cambian 46 de 258 valores mostrados, hasta 0,02. Se registra el resultado por separado. Se conserva Argyll y no se ha aplicado una tolerancia para declarar equivalencia. Los perfiles de la prueba son genéricos y la comparación no acredita exactitud instrumental.

**NEF y ProPhoto.** Se usó balance de blancos de la cámara, salida lineal ProPhoto, curva lineal y modo de creación de perfil desactivado. El TIFF en espacio de cámara coincidió en las cuatro ejecuciones. En la beta de Windows con rawpy 0.10.1 y LibRaw 0.18.7, la salida solicitada en ProPhoto fue idéntica a la de cámara. En Rust en los dos sistemas coincidió byte a byte con la salida ProPhoto de la beta de Ubuntu con LibRaw 0.22.2. Véanse la [prueba de color anterior](../color_nef/RESULTADO.md) y las huellas completas de [Windows](results/windows/conversion.json) y [Ubuntu](results/linux/conversion.json). El ensayo cubre un archivo NEF.

## Pruebas del escritorio y la consola

- El único cambio de producción está en el editor de muestras. En ambos paquetes se conserva la consola y solo cambia la huella del ejecutable gráfico. Pasaron 150 pruebas de escritorio en Windows y 152 en Linux, más dos de NEF por sistema, el formateo y Clippy.
- La compilación autónoma cotejó 40 casos de consola por sistema, incluidos 20 errores esperados, 10 series de cuatro archivos, cinco informes de inspección, seis recorridos de sesión y los TIFF de referencia DNG y NEF. Ver [Windows](results/windows/autonomia.json) y [Ubuntu](results/linux/autonomia.json).
- Se repitió la [selección de dos imágenes](../archivo_visor/RESULTADO.md) y en X11 se comprobó con el paquete que la edición solo se aplica a la toma restante. Se analizaron el ZIP y el contenido del instalador de Windows sin instalarlo en el equipo. En Ubuntu se cotejaron TAR.GZ y DEB y se ejecutaron dos ciclos de instalación, reinstalación, retirada y purga en raíces aisladas.
- En cada plataforma se cotejaron 12 escenas en cuatro tamaños. Coinciden 8 de 48 ventanas completas por sistema y el área medida del visor en las 48. Frente a la beta coinciden las posiciones de 22 de los 25 controles por tamaño. Los tres restantes corresponden al método de interpolación RAW, su calidad de borde y la ruta de receta. Las 25 posiciones coinciden con el Rust anterior. Las alturas mínimas difieren entre plataformas. Se conservan tamaños pedidos y efectivos en [Windows](results/windows/parejas.json) y [Ubuntu](results/linux/parejas.json).
- En el recorrido visual de Lab hay 19 diferencias directas por tamaño. Las 17 anteriores siguen presentes y se añaden dos apariciones de la propiedad opcional durante edición y refresco. Se comprobaron las 96 parejas del comparador ajustadas y a escala real en 1440 × 900 y 390 × 844 [sin errores de navegador](results/navegador.json).

Quedan abiertas la comparación estricta de resultados y diseño, la revisión de las diferencias deliberadas, la instalación real en Windows, las pruebas en escritorio Linux físico y el alcance en más cámaras, perfiles, monitores y escalas. Los paquetes son locales y de prueba.

## Comprobación reproducible

Desde la raíz y con las [dependencias de desarrollo](../distribucion/REPRODUCIR.md), ejecutar en Windows y Ubuntu. Para `--packages` colocar los diez archivos de [paquetes.sha256](paquetes.sha256) en `rust/target/marcadores-lab-moweh6s6`. Sin opciones se verifican las fuentes y los resultados conservados. El modo estricto devuelve 1 por las discrepancias abiertas.

```text
python rust/marcadores_lab/cobertura.py --check
python rust/marcadores_lab/comprobar.py
python rust/marcadores_lab/comprobar.py --packages
python rust/marcadores_lab/comprobar.py --strict
python rust/fixtures/check_native.py EJECUTABLE_CONSOLA
rust-anything obligations . --evidence --json
```

Para repetir la [compilación](../informes_qa/RESULTADO.md#compilación-desde-el-zip) y las [pruebas de selección y diseño](../archivo_visor/RESULTADO.md#comprobación-reproducible), utilizar los ejecutables de la versión anterior y la actual. Para las pruebas del NEF se necesita el original local `testdata/raw/batch/AMG_20190709_TRASIEGO_0004.NEF` con la huella de [la prueba](probar.py). No se incluye en el ZIP. Las pruebas de escritorio usan una carpeta privada nueva, `QT_QPA_PLATFORM=offscreen`, `PROBRAW_QA_VISOR=1`, `PROBRAW_NATIVE_ONLY=1`, `ICC_DETERMINISTIC=1`, `PYTHONPATH` dirigido a `src` y las rutas `PROBRAW_NATIVE_CLI` y `PROBRAW_NATIVE_GUI` de cada compilación. Configurar las rutas de Qt como en la revisión anterior. En Ubuntu, para las pruebas de Cargo, añadir el directorio `qt/lib` a la ruta de bibliotecas del ejecutable de pruebas y copiar las bibliotecas nativas del paquete en `rust/desktop/target/release/deps/native`.

```text
python rust/marcadores_lab/sonda.py PRIVADO/anterior ANTERIOR
python rust/marcadores_lab/sonda.py PRIVADO/actual
python rust/marcadores_lab/probar.py PRIVADO/beta-tiff tiff
python rust/marcadores_lab/probar.py PRIVADO/anterior-tiff tiff PRIVADO/anterior
python rust/marcadores_lab/probar.py PRIVADO/actual-tiff tiff PRIVADO/actual
python rust/marcadores_lab/lineal.py EJECUTABLE_CONSOLA ORIGINAL_NEF PRIVADO/conversion.json
```

ANTERIOR es el [archivo de fuentes anterior](../target/probraw-0.4.4-rust-fuentes-archivo-visor-12tp76sh.zip). Repetir las tres llamadas a `probar.py` usando `nef` en lugar de `tiff` en la carpeta y en el argumento. Cada archivo `resultado.json` se guarda en la carpeta del sistema con el nombre de la prueba, por ejemplo `actual-nef.json`. Para repetir el contraste a partir de las seis capturas, ejecutar la siguiente orden en Ubuntu para cada sistema con su correspondiente perfil `tools/argyll/ref/ProPhoto.icm`. La salida debe ser nueva.

```text
python rust/marcadores_lab/contraste.py CARPETA_DEL_SISTEMA PERFIL PRIVADO/calculo.json
```
