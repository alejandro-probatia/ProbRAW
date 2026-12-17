# Guardar la vista previa y cambiar de fotografía

**16 de diciembre de 2026 · ProbRAW 0.4.4 · Windows x64 y Ubuntu 22.04 amd64 en WSL2.** [Aplicaciones](../README.md) · [Comparador local](../target/vista-png-zgjoapml/ProbRAW-PNG.html) · [Fuentes y pruebas](../target/probraw-0.4.4-rust-fuentes-zgjoapml.zip) · [Huellas](paquetes.sha256)

La [regla de migración](../RULES.md) trata Python como referencia beta. El [manual](../../docs/MANUAL_USUARIO.es.md) atribuye a Ctrl+S la acción «Guardar vista previa PNG» y a la lupa 1:1 la visualización a tamaño de píxel. Para comprobar ambas se midieron los archivos escritos y las imágenes dibujadas. El mensaje de éxito, por sí solo, podía ocultar la sustitución de un original o el guardado de otra foto.

Si se guardó una vista sobre la fotografía original con una versión anterior, conservar ambos archivos si se dispone de una copia. Antes de utilizarla como original, contrastar su huella con la del archivo de partida.

## Resultados de guardado

Se prepararon por separado una sesión sintética con un DNG, un TIFF pequeño y un PNG, y una variante con un TIFF de 1440 × 960. Las pruebas usaron el menú y eventos de teclado de Qt. En los dos sistemas se comprobaron los mismos 24 intentos, dentro de 33 estados de la ventana por sistema.

| Comprobación por sistema | Windows | Ubuntu |
| --- | ---: | ---: |
| Acciones con los mismos archivos, diálogos, mensajes de estado y líneas de guardado en los dos registros | 16/24 | 16/24 |
| PNG de Rust idénticos a los de Python en el destino solicitado | 14/17 | 14/17 |
| PNG de Rust con el RGB correcto de la vista sRGB y los mismos bytes al recodificarlos con OpenCV | 17/17 | 17/17 |
| Acciones sin escritura en Rust, verificadas en disco | 7/7 | 7/7 |
| Originales modificados por Rust | 0 | 0 |
| Áreas del visor idénticas a la beta | 27/33 | 26/33 |
| Ventanas completas idénticas durante estos recorridos | 0/33 | 0/33 |
| Casos de consola con igualdad estricta | 87/91 | 87/91 |
| Pruebas nativas del escritorio superadas | 110 | 111 |

Los 17 archivos guardados y las 7 acciones sin escritura forman los 24 intentos. El recuento de 16 coincidencias incluye el historial completo de las líneas de guardado hasta cada acción. En «error» se muestra el mismo aviso al intentar escribir sobre una carpeta, pero en la beta sigue constando la sustitución previa. En «elegida» coincide el PNG final y la beta conserva una anotación adicional del intento interrumpido. Las métricas visuales se calculan aparte, sin excluir regiones.

## Defectos reproducidos y decisiones para revisión

| Acción | Qué se observó antes | Qué se ha comprobado en Rust |
| --- | --- | --- |
| Elegir la fotografía PNG abierta como destino | Python y la entrega anterior de Rust sustituyeron el original de prueba al confirmar. | Se rechaza sustituir la foto activa o un archivo existente en el directorio de originales de la sesión. Se conserva la huella inicial. |
| Escribir «protegido.dat» cuando ya existe «protegido.png» | Python cambió la extensión y sobrescribió el PNG sin preguntar. Rust escribía un PNG bajo el nombre .dat. | La confirmación identifica «protegido.png». Rechazarla mantiene el archivo intacto y no se crea el .dat. |
| Elegir un destino y modificarlo antes de completar la escritura | Una confirmación anterior ya no describe el contenido actual. | Una prueba de Rust crea o modifica el destino entre la elección y el guardado. La aplicación conserva el archivo más reciente. También rechaza dimensiones, filas y búferes incompatibles. |
| Elegir un TIFF y pulsar Ctrl+S durante la espera | Rust guardaba el DNG anterior. En Python se reprodujo el fallo en ambos sistemas y el resultado varió según el momento de la carga. | La aplicación espera por la selección. Los bytes coinciden con el guardado posterior del TIFF de 138 × 102. Una nueva selección anula la solicitud anterior. |
| Guardar «Cámara ñ.PNG» en Windows | La beta anunció el nombre solicitado pero en disco apareció otro nombre con los caracteres mal codificados. | El nombre, las mayúsculas y todos los bytes se conservan. |
| Ajustar color sobre un DNG con recorte | La beta guardó la copia temporal de 560 × 373. | La vista usada para el recorte conserva 720 × 480. Los bytes coinciden con la beta después de pulsar 1:1. |
| Ajustar el TIFF grande y activar 1:1 | La beta mantuvo la copia temporal de 560 × 373. | La vista interactiva a 560 × 373 se guarda igual en ambos. Tras pulsar 1:1, Rust guarda 1440 × 960 con el mismo RGB completo calculado antes de reducir. |

La prueba comprueba el SHA-256 de los originales y del contenido que se pretendía reemplazar. Para acreditar los 17 resultados se contrastan por separado el nombre en el directorio, el PNG capturado inmediatamente después del diálogo, las dimensiones, el RGB de las filas sin relleno, los bytes al recodificar con OpenCV y las líneas escritas en el visor y el monitor. Se comprueba expresamente que no se guarde el color ya transformado para el monitor cuando este difiere del sRGB.

El [destino y la escritura](../desktop/src/editor/preview_png.rs) residen en Rust. El [adaptador de libpng](../desktop/src/png_codec.cpp) utiliza las bibliotecas nativas de la consola. Se ha sustituido la codificación predeterminada de Qt, que generaba los mismos píxeles con otros bytes. Rust escribe un archivo temporal en el directorio elegido y vuelve a comprobar el contenido previo antes de sustituirlo. La comprobación de una sustitución y el cambio de nombre son operaciones separadas. Queda una ventana breve de concurrencia si otro proceso escribe exactamente entre ambas.

Se conserva el criterio de la [referencia](../../src/probraw/ui/window/preview_export.py) de guardar la vista sRGB sin la transformación de pantalla, el marco de recorte, el giro de visualización ni los testigos. La exportación del derivado TIFF tiene su propio recorrido. Se mantiene la decisión de proteger los originales y recuperar la resolución correcta como diferencia pendiente de revisión.

## Escala y diseño

Al pasar del TIFF de 1440 × 960 al PNG de 138 × 102 después de pulsar 1:1, la compilación intermedia indicaba 100 % y dibujaba al 967 % en Windows y al 982 % en Ubuntu. Tras pedir 1:1 en la foto pequeña y volver a la grande, la escala real era aproximadamente el 10 % en los dos programas. Se estaba trasladando el factor relativo al encaje de una imagen a otra.

El [visor](../desktop/src/widgets.cpp) recupera ahora la escala absoluta cuando la foto anterior estaba a 1:1. En ambos sentidos el rectángulo dibujado mide lo mismo que la imagen. Pulsar 1:1 de nuevo conserva todos los píxeles del visor. La referencia, una vez pulsada la lupa sobre la nueva foto, presenta esa misma imagen. En la prueba adicional de ampliación manual se mantiene el encuadre relativo y se actualiza el indicador con la escala de la foto activa. Antes mostraba el porcentaje de la anterior. Al encajar inicialmente, antes de pedir 1:1, siguen existiendo indicadores de 100 % que corresponden al ajuste relativo de la ventana. Queda por revisar su significado.

El [comparador](../target/vista-png-zgjoapml/ProbRAW-PNG.html) incluye 164 pares. Coinciden los 72 estados estables de las tres pestañas a tres tamaños y las 26 cartas. Las 66 capturas completas del recorrido de guardado se conservan con sus diferencias. Por ejemplo, en «Guardar desde el menú», los 4331 píxeles distintos en Windows y los 4117 en Ubuntu están en el árbol de carpetas. En la sesión aislada, la sonda de Python muestra las carpetas del inicio privado y Rust las de la sesión. En otros estados influyen la elección activa, el porcentaje, la resolución, los mensajes y los tiempos. El panel de nitidez muestra botones con texto cortado en ambos programas. Sigue pendiente resolverlo y comprobar los diálogos propios del sistema. Aquí se usaron diálogos Qt fuera de pantalla.

## Regresión y límites

- Los 91 casos por sistema conservan los códigos de salida y la salida de error. Los cuatro desacuerdos se detallan para [Windows](results/windows/diferencias.json) y [Ubuntu](results/linux/diferencias.json). Cambian rutas de C2PA, fecha de CGATS y política de rendimiento. También cambia el orden de los parámetros del manifiesto en Windows y la memoria disponible en Ubuntu.
- Se comprobaron los 40 contratos de la compilación autónoma, las dos recetas NEF de 8288 × 5520 y las pruebas de sesiones, perfiles y firma con servicios de ensayo locales. Pasaron 51 pruebas de consola, 5 de cartas, 6 de Proof y las pruebas de escritorio indicadas arriba, además de Clippy. En Windows se conserva una advertencia de compilación de chart-pixels.
- Se verificaron 678 archivos en Windows y 208 en Ubuntu. La comprobación del instalador de Windows se hizo por extracción. El DEB completó dos ciclos aislados de instalación, reinstalación, retirada y purga. La aplicación distribuida no necesita el intérprete Python en los recorridos comprobados. Se mantiene Python como referencia y herramienta de control.
- Quedan pendientes macOS, las pruebas con pantallas físicas y otros modelos de cámara, AMaZE GPL3 en Ubuntu, el resto del [inventario funcional](../estado/cobertura.html) y la revisión de las diferencias. Los 34 grupos del inventario y los identificadores técnicos de Rust Anything tienen alcances distintos. Ninguno mide por sí solo el porcentaje de migración. No se han aceptado diferencias ni publicado paquetes.

## Comprobación reproducible

Desde la raíz de las [fuentes de esta revisión](../target/probraw-0.4.4-rust-fuentes-zgjoapml.zip), situar los cuatro paquetes y el comparador en `rust/target/vista-png-zgjoapml/`. El primer control comprueba los resultados, las huellas y el contenido de los archivos. El segundo devuelve 1 mientras siga pendiente la equivalencia estricta.

```text
python rust/vista_png/comprobar.py --packages
python rust/vista_png/comprobar.py --strict
rust-anything obligations . --evidence --json
```

Para generar nuevos datos, seguir la [guía del entorno](../monitor/REPRODUCIR.md). Configurar PROBRAW_NATIVE_GUI y PROBRAW_NATIVE_CLI con las rutas absolutas de la compilación, QT_QPA_PLATFORM=offscreen, PROBRAW_NATIVE_ONLY=1, PROBRAW_QA_VISOR=1, ICC_DETERMINISTIC=1, PYTHONPATH=src y C2PA_TIMESTAMP_URL=http://127.0.0.1:1/stamp. Usar una carpeta de prueba privada nueva. La [sonda](dialog.inc) se compila aparte sobre una copia del escritorio. Las huellas de la sonda y de la aplicación distribuida se conservan por separado.

```text
python rust/vista_png/compilar.py
python rust/vista_png/probar.py PRUEBA/caso-dialogo dialogo
python rust/vista_png/probar.py PRUEBA/caso-edicion edicion
python rust/vista_png/probar.py PRUEBA/caso-destino destino
python rust/vista_png/probar.py PRUEBA/caso-rapida rapida
python rust/vista_png/auditar.py PRUEBA PRUEBA/revision
```

Los [registros de Windows](results/windows/) y [Ubuntu](results/linux/) distinguen los recorridos actuales, los de la [entrega anterior](../transiciones/RESULTADO.md) antes de corregir el guardado y la compilación intermedia antes de corregir la escala. La opción `--previous ANTES` de la auditoría incorpora las tres carpetas previas base-dialogo, base-edicion y base-destino y las dos intermedias escala-rapida y escala-edicion. Los parámetros de la prueba, la ruta relativa elegida y la respuesta a cada confirmación están en el campo `plan` de cada registro. Las capturas del comparador son locales y pueden mostrar la ruta temporal de prueba.
