# ProbRAW · Identidad de la imagen y teclado del panel RAW

17 de diciembre de 2026 · Windows x64 y Ubuntu 22.04 amd64 en WSL2 · **En validación**

[Paquetes y fuentes](../README.md) · [Comparar las tres pestañas](../target/teclado-raw-9pc8kxdq/ProbRAW-comparacion.html) · [Revisión anterior](../formulario_raw/RESULTADO.md) · [Pendientes](../HANDOFF.md)

Se mantiene el soporte previsto para macOS. Su validación queda aplazada por decisión del usuario y se excluye del balance de esta fase.

## Identidad del original

Al guardar Nitidez o Color antes de la primera exportación, tanto las rutinas de escritura de la beta como el escritorio anterior podían dejar vacía la huella de la imagen. Al sustituir el TIFF por otro del mismo nombre, tamaño y fecha, las mediciones se recuperaban como si siguieran correspondiendo a la foto.

El [escritorio actual](../desktop/src/photo.rs) guarda en `source.sha256` la huella que acaba de contrastar con el original abierto. Conserva en memoria los cambios del usuario y mantiene el historial. También verifica la identidad al recuperar una mochila antigua durante una escritura. Si difiere, se detiene la operación y aparece el mensaje «La mochila pertenece a otro original. Revise la huella SHA-256.».

**Límite de las mochilas antiguas.** Abrir una mochila sin huella sigue siendo posible. El primer guardado vincula los datos al contenido presente en ese momento. Si el archivo ya se había sustituido antes de abrirlo, falta la referencia que permitiría detectarlo. Conviene confirmar el original antes de volver a guardar. El hash acredita coincidencia de contenido con el archivo de referencia. Por sí solo no acredita la procedencia de los datos.

### Ensayo de sustitución

Se generó un TIFF RGB de 16 bits de 144 × 132 píxeles con un borde inclinado. Se midió la nitidez con paso manual de 4,1 µm, se tomó una muestra de 5 × 5 en (63, 42) y se ensayaron ambas operaciones juntas. Se cerró el proceso y se abrió de nuevo para comprobar la recuperación. En otro arranque se usó la imagen reflejada horizontalmente, con idéntica longitud y fecha de modificación en nanosegundos. Las mochilas quedaron intactas tras cada lectura.

| Entorno | Casos | Lecturas del original en Rust actual | Sustituciones admitidas en Rust anterior | Sustituciones rechazadas en Rust actual |
| --- | --- | --- | --- | --- |
| Windows | Nitidez, Color y ambos | 3/3 | 3/3 | 3/3 |
| Ubuntu | Nitidez, Color y ambos | 3/3 | 3/3 | 3/3 |

La [sonda](ensayo.inc) ejercita el editor Rust mediante una copia instrumentada. Comprueba tanto la carga de la imagen como la lectura de la medición guardada. Se usaron las funciones Python de escritura y lectura con los mismos datos de entrada. Conservaban una huella nula y devolvían la misma mochila tras la sustitución. Este control comprueba la persistencia de Python. El cálculo de las mediciones en este ensayo corresponde a Rust.

- [Windows anterior](results/windows/anterior.json) y [actual](results/windows/actual.json)
- [Ubuntu anterior](results/linux/anterior.json) y [actual](results/linux/actual.json)
- Paquete de Ubuntu sin instrumentar bajo X11 con [huella anterior](results/linux/mtfAntes/huella.json) y [actual](results/linux/x11/huella.json). El TIFF de esta prueba es distinto al del ensayo de sustitución. También se verificaron la rueda sin foco, la escala manual y la actualización del informe.

### Comparación de los datos guardados

El [desglose por campo](results/contenido.json) conserva las huellas de los archivos completos, el resultado byte a byte y las diferencias de valores. Se contrastaron todos los campos de las tres mochilas en cada sistema. Por separado se compararon las dos plataformas con la versión actual.

| Comparación | Campos o valores distintos en Nitidez | En Color | En ambos |
| --- | --- | --- | --- |
| Windows anterior y actual | 7 | 8 | 10 |
| Ubuntu anterior y actual | 7 | 8 | 10 |
| Windows actual y Ubuntu actual | 149 | 7 | 154 |

Ninguno de los nueve pares es idéntico en bytes. Dentro de cada sistema, las diferencias se limitan a la nueva huella, las rutas, la clave de la imagen y las marcas temporales. Se mantienen las curvas, las mediciones y las lecturas de la muestra.

Entre sistemas cambian las rutas y los perfiles de la muestra. En los dos casos que incluyen Nitidez también difieren 43 valores de modulación de la curva principal, 98 de la extendida y cinco del resumen posterior a Nyquist. La mayor diferencia absoluta observada fue 1,1102230246251565 × 10⁻¹⁶. La comprobación estricta mantiene esas diferencias abiertas.

## Selección del método RAW

En Ubuntu la última fila del menú, AMaZE, está desactivada. Con la lista abierta, Fin mantenía el método inicial en la beta y en la revisión anterior. Con la lista cerrada sí llegaba a Lineal. El [control actual](../desktop/src/panels.h) mueve el resaltado al extremo disponible cuando el extremo de la lista está desactivado. Intro confirma la opción y Escape conserva el método anterior.

| Prueba con la lista abierta | Beta de Ubuntu | Rust anterior de Ubuntu | Rust actual de Ubuntu |
| --- | --- | --- | --- |
| Fin desde DCB e Intro | DCB | DCB | Lineal |
| Fin y flecha arriba desde DHT | DCB | DCB | PPG |
| Fin y flecha abajo desde DHT | AHD | AHD | Lineal |

El ensayo de Qt fuera de pantalla registra nueve secuencias con el menú abierto y dos con el campo cerrado por versión y sistema. Se comprueban el foco, el método antes de confirmar, la selección final y la receta efectiva. En Windows la última opción disponible en la beta es AMaZE. Los dos escritorios de Rust ofrecen cinco métodos adicionales y terminan en LMMSE. Se conserva esta diferencia para revisión.

- Qt fuera de pantalla con la beta en [Windows](results/windows/beta.json) y [Ubuntu](results/linux/beta.json).
- Paquetes de Ubuntu sin instrumentar con una carta DNG, capturas de [Fin antes](results/linux/teclasAntes/fin.png) y [Fin ahora](results/linux/teclas/fin.png). Los registros [anterior](results/linux/teclasAntes/lista.json) y [actual](results/linux/teclas/lista.json) incluyen la receta leída del disco y si se conservó la mochila íntegra.
- [Comprobación con ratón](results/linux/raw/x11.json) de la ruta de receta, el método Lineal, el valor de borde 5 tras reabrir, el regreso a DCB y el restablecimiento.

## Alcance y diferencias pendientes

En cuatro tamaños por sistema coinciden 22 de 25 posiciones con la beta. La ruta de receta, el método RAW y el ajuste de borde aún tienen diferencias horizontales. Las dos revisiones de Rust coinciden en las 25 posiciones cuando se prueban juntas. Entre las dos campañas de Windows, tanto Python como Rust desplazan el inicio del árbol 16 px y el campo de exportación 4 px. Se registran estos desplazamientos por separado de la comparación en las mismas rutas.

De las 96 comparaciones de ventana completa, 16 son idénticas. Hay coincidencia en el área de imagen medida en los 96 casos. Los informes conservan las 17 diferencias de lecturas de cada tamaño. [Windows](results/windows/visual.json) · [Ubuntu](results/linux/visual.json) · [Ventanas emparejadas en Windows](results/windows/parejas.json) · [Ventanas emparejadas en Ubuntu](results/linux/parejas.json). El comparador general se reconstruyó con capturas nuevas. Las otras cinco galerías conservan sus capturas históricas.

Se recompiló el escritorio. Pasaron las pruebas ordinarias de [Windows](results/windows/escritorio.json) y [Ubuntu](results/linux/escritorio.json), 145 y 147 respectivamente, más dos ensayos con un NEF real por sistema y Clippy. La comprobación autónoma cubre 40 de 40 casos por sistema, con 20 éxitos y 20 errores esperados, ocho juegos de cuatro archivos idénticos en bytes y seis estados de sesión. [Windows](results/windows/autonomia.json) · [Ubuntu](results/linux/autonomia.json).

La consola de cada sistema conserva la huella de la revisión anterior. Se reutiliza su [evidencia de 79 y 91 recorridos](../formulario_raw/RESULTADO.md). Los [paquetes de Windows](results/windows/packages.json) y [Ubuntu](results/linux/packages.json) tienen pruebas de extracción. Se reprodujo el bloque de datos del instalador de Windows y se ensayó el DEB en dos raíces aisladas. Quedan pendientes la prueba interactiva en equipos físicos y la revisión explícita de las diferencias de comportamiento, color, informes, sesiones, protección de archivos y diseño. Las 1.306 entradas inventariadas por Rust Anything describen el alcance y no miden por sí mismas la equivalencia.

## Comprobación reproducible

Desde la raíz de las fuentes, con las dependencias de desarrollo y los [diez archivos de la distribución](paquetes.sha256) en `rust/target/teclado-raw-9pc8kxdq`, ejecutar sin optimización de Python.

```text
python rust/teclado_raw/comprobar.py --packages
python rust/teclado_raw/comprobar.py --strict
python rust/cobertura/comprobar.py
python rust/contratos/comprobar.py
rust-anything obligations . --evidence --json
```

La comprobación de paquetes devuelve 0 si concuerdan fuentes, informes y archivos. El modo estricto devuelve 1 mientras persistan diferencias. El primer resultado acredita la integridad del ensayo. La equivalencia sigue pendiente.

Para generar resultados nuevos, seguir la [compilación y las pruebas visuales previas](../formulario_raw/RESULTADO.md#comprobación-reproducible). Configurar `QT_QPA_PLATFORM=offscreen`, `PROBRAW_NATIVE_GUI`, `PROBRAW_NATIVE_CLI` y las bibliotecas de la compilación correspondiente. Usar directorios de salida nuevos fuera del árbol de fuentes. FUENTES_ANTERIORES corresponde al [ZIP de la revisión anterior](../target/probraw-0.4.4-rust-fuentes-formulario-raw-7hcv24j4.zip). Las sondas se construyen en copias temporales. Seleccionar los binarios anteriores al medir la versión anterior y los actuales para la última orden.

```text
python rust/teclado_raw/sonda.py PRIVADO/sonda_anterior FUENTES_ANTERIORES
python rust/teclado_raw/sonda.py PRIVADO/sonda_actual
python rust/teclado_raw/probar.py PRIVADO/beta
python rust/teclado_raw/probar.py PRIVADO/anterior PRIVADO/sonda_anterior
python rust/teclado_raw/probar.py PRIVADO/actual PRIVADO/sonda_actual
python rust/teclado_raw/contenido.py W/anterior W/actual L/anterior L/actual PRIVADO/contenido.json
```

W y L reúnen los resultados privados de Windows y Ubuntu. La comparación se ejecuta una vez con las cuatro carpetas disponibles. Para probar los dos paquetes de Ubuntu, repetir lo siguiente desde un entorno con Xvfb y xdotool. PAQUETE designa la carpeta extraída que contiene ambos ejecutables.

```sh
python rust/teclado_raw/paquete.py PAQUETE/probraw-ui PRIVADO/teclas
PROBRAW_TEST_MTF=1 python rust/teclado_raw/paquete.py PAQUETE/probraw-ui PRIVADO/mtf
python rust/formulario_raw/paquete_x11.py PAQUETE/probraw-ui PRIVADO/raw
```
