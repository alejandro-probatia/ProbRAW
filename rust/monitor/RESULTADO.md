# Navegación, selección, perfiles de cámara, visor y cola

La [revisión posterior del explorador](../explorador/RESULTADO.md) corrige la altura de las rutas largas y recupera el menú de carpetas. Los datos de este informe corresponden a la [compilación anterior](../target/probraw-0.4.4-rust-fuentes-tux5baj7.zip).

**15 y 16 de diciembre de 2026. Migración en validación.** En Windows x64 y Ubuntu 22.04 amd64 bajo WSL2 se han corregido la repetición de trabajos terminados, el tratamiento de imágenes ya reveladas y la recuperación de errores de la cola. Las aplicaciones de prueba funcionan sin delegar en el intérprete Python en los recorridos ensayados. La interfaz mantiene los controles Qt 6 mediante el adaptador C++ y el estado y procesamiento en Rust. Python sigue disponible para reproducir la referencia.

[Paquetes locales](../README.md) · [Comparador sin conexión](../target/carpetas-tux5baj7/ProbRAW-carpetas.html) · [Cómo reproducirlo](REPRODUCIR.md) · [Huellas](paquetes.sha256)

## Navegación y selección de fotografías

En el primer [ensayo de Windows](results/windows/carpetas_inicio.json) y el [de Ubuntu](results/linux/carpetas_inicio.json), al pasar del DNG a una selección que terminaba en un TIFF, Rust seguía usando el perfil B y perdía la segunda fila. El informe de Python usaba los ajustes visibles. Los dos TIFF diferían. Se han separado la actualización de unidades y la recarga de la carpeta, y se ha corregido qué foto gobierna el lote. Al cambiar de directorio se desvincula el documento, se invalidan las tareas antiguas del visor y se conserva la última vista. La caché comprueba el contenido del original, la receta y el espacio de color antes de reutilizar la imagen.

En el recorrido de 13 estados se abre una fotografía, se actualizan las unidades y se recarga la carpeta. Se pasa por una carpeta vacía, se prueba Ctrl+R sin selección, se entra en una subcarpeta y se vuelve por la raíz del proyecto. Se comprueba la caché, se cambia la selección, se revelan dos fotos y se abre la cola. En el de 15 estados se invierte el orden de selección y se retira temporalmente una copia de prueba para comprobar el aviso y la reposición de la miniatura. Los dos trabajos que ya estaban en la cola siguen pendientes.

| Prueba | Estados con los mismos valores | Ventanas idénticas | Ventanas idénticas con horas y duración comunes cuando se registró el tiempo | TIFF idénticos |
| --- | ---: | ---: | ---: | ---: |
| Windows con [TIFF activo](results/windows/carpetas.json) y [DNG activo](results/windows/carpetas_inversa.json) | 28/28 | 22/28 | 28/28 | 4/4 |
| Ubuntu con [TIFF activo](results/linux/carpetas.json) y [DNG activo](results/linux/carpetas_inversa.json) | 28/28 | 22/28 | 28/28 | 4/4 |
| Windows con ruta larga, [TIFF activo](results/windows/carpetas_larga.json) y [DNG activo](results/windows/carpetas_larga_inversa.json) | 28/28 | 18/28 | 18/28 | 4/4 |

En las seis pruebas coinciden los seis informes de lote del panel, los bytes completos de los doce TIFF, las muestras y los perfiles. Las pruebas verifican las firmas y la conservación del TIFF anterior, los originales y las mediciones de nitidez. Con los relojes de cada proceso cambian los doce Proof y las seis mochilas por sus fechas y los campos de firma derivados. Al repetir Python con las mismas horas coinciden los 18 archivos. Los estados de la tabla incluyen selección, filas, mensajes, destinos, cola e informe. La última duración se compara por separado y siempre se conserva la imagen de la ventana completa.

**Pendiente de revisión.** En cuatro capturas de la subcarpeta de Windows, la referencia recorta el final de la ruta tras la tercera línea. Rust muestra una cuarta línea y desplaza el árbol 16 píxeles. En otras seis capturas de esta serie, Python muestra «Ultimo ajuste: -- ms» y Rust muestra 20 o 24 ms. La segunda ejecución de referencia también carece de medición. La coincidencia de las rutas cortas queda registrada por separado. Estas observaciones no determinan la causa de la falta de medición.

El [comparador](../target/carpetas-tux5baj7/ProbRAW-carpetas.html) reúne **836 comparaciones RGB y 636 coincidencias**. Incluye los ensayos históricos y las repeticiones de control. Las 196 parejas de navegación se reparten entre 84 ventanas directas, 84 de control y 28 previas a las correcciones. Hay 58 diferencias en este grupo, de las que 26 son anteriores, 12 corresponden al tiempo mostrado en las rutas habituales y 20 a las rutas largas entre las dos pasadas. Las otras 640 parejas corresponden al ICC de cámara y a la regresión general con sus repeticiones e históricos.

## ICC de cámara en una foto recortada

Se comparó una foto DNG de 720 × 480 con un recorte de 540 × 360 y un giro de 90 grados. Se conserva el TIFF que ya existía, se genera la versión `_v002`, se verifica Proof, se cambia de pestaña y se vuelve a abrir la foto. La cola conserva sus dos entradas. El [perfil de prueba](../camara/carta.icc) procede de la carta sintética de la prueba de perfiles con muestras reservadas. Su SHA-256 es `aaa8ac2934985ba5c71a000b8fb82b3b2909d771978c63a5d3ba258aa3367b5d`.

| Recorrido | Windows | Ubuntu en WSL2 | Vistas iguales con tiempos reales por sistema |
| --- | --- | --- | --- |
| Abrir con el revelado B y su ICC | [Datos](results/windows/camara.json) | [Datos](results/linux/camara.json) | 7/7 |
| Abrir con ICC y ajustes propios | [Datos](results/windows/camara_manual.json) | [Datos](results/linux/camara_manual.json) | 7/7 |
| Activar un ICC sin revelado asociado | [Datos](results/windows/camara_activar.json) | [Datos](results/linux/camara_activar.json) | 8/8 |
| Activar el ICC que incorpora el revelado B | [Datos](results/windows/camara_vincular.json) | [Datos](results/linux/camara_vincular.json) | 2/8 |
| Retirar el ICC de entrada y volver a ProPhoto RGB | [Datos](results/windows/camara_generico.json) | [Datos](results/linux/camara_generico.json) | 8/8 |

En los cinco recorridos de cada sistema coinciden los TIFF completos de 360 × 540, sus muestras y perfiles, los valores y mensajes de las 38 vistas y los 26 pares RGB a resolución original del monitor y del histograma. Se comprueba cada huella antes de incluir el PNG en el comparador. El instrumento Qt expresa el ángulo como el número `90` y la referencia como `90.0`. La mochila de ambos conserva el decimal. La comparación de archivos usa los bytes completos.

El catálogo unifica las rutas del mismo ICC. Conserva los vínculos con el revelado, el informe y la receta. Al elegir un perfil de cámara sin revelado se mantiene la receta de la toma hasta procesarla. Al seleccionar un ICC vinculado se recuperan los ajustes de su manifiesto y se conservan el encuadre y el giro. Al volver al espacio estándar, el primer revelado aún emplea la fuente de cámara. Al recargar se emplea la salida estándar. Las dos peticiones de vista previa se distinguen en la caché.

**Diferencias pendientes.** La duración de la aplicación del perfil vinculado se mantiene visible en seis vistas. En Windows se midieron 29 ms en Python y 23 ms en Rust. En Ubuntu se midieron 264 y 25 ms. Son mediciones puntuales de una prueba de interfaz. Con la misma duración en la segunda ejecución de referencia coinciden las 38 ventanas por sistema. En una [repetición de Windows](results/windows/camara_intermitente.json) Python dejó el tiempo sin indicar, Rust mostró 27 ms y el control coincidió. En la [prueba de la edición anterior con carga](results/windows/camara_carga.json) la referencia dejó la duración sin indicar y el escritorio Rust mostró 26 ms. En ese caso se mantienen las seis diferencias en ambas pasadas. Se conservan las imágenes originales, sin ocultar la barra de estado.

Por sistema se cotejaron 26 instantáneas de la sesión y la mochila más 10 documentos finales de exportación. Son 36 comparaciones, con observaciones repetidas de una misma mochila. Coincidieron 5 con tiempos independientes y 36 al reproducir en Python los instantes de Rust. Cambian las fechas de modificación, de renderizado y de emisión y los campos de firma que dependen de ellas. El control de tiempo se aplica solo a la repetición de prueba. Los ejecutables distribuidos usan sus propios relojes.

Coinciden 158 de las 188 parejas relativas al ICC. Se incluyen las diez pruebas de cámara, sus imágenes auxiliares, los controles de duración del perfil vinculado y dos repeticiones de Windows, una de ellas de la [edición previa](results/windows/edicion_camara.json). Las 30 diferencias corresponden al indicador de tiempo.

## Perfiles de ajuste

En [Windows](results/windows/paneles.json) y [Ubuntu](results/linux/paneles.json) se compararon 23 estados de la misma sesión en cada sistema. La sesión contiene dos DNG sintéticos con valores distintos de brillo, radio, supresión de falso color y MTF, un PNG con el mismo nombre base y un TIFF ya existente. Se abren los RAW desde la tira de miniaturas. Se recorren el selector y los cinco botones de cada uno de los tres paneles. Se aplican ajustes a la selección y se exportan los dos DNG con Ctrl+R. La cola conserva sus dos tareas pendientes. Los originales, las mediciones y el TIFF preexistente se comprueban por separado.

| Prueba | Windows x64 | Ubuntu en WSL2 |
| --- | ---: | ---: |
| Capturas idénticas a 1440 × 900 antes de corregir | 0/23 | 4/23 |
| Capturas y estados de los controles tras corregir | 23/23 | 23/23 |
| TIFF completos, muestras e ICC tras corregir | 2/2 | 2/2 |
| Archivos finales idénticos con relojes independientes | 4/12 | 4/12 |
| Archivos finales idénticos en la repetición con horas comunes | 12/12 | 12/12 |
| Sesión y dos mochilas en los 23 pasos con horas comunes | 69/69 | 69/69 |

La [primera prueba de Windows](results/windows/paneles_antes.json) detectó diferencias en los dos TIFF de la selección. La supresión de falso color devuelve muestras fraccionarias que perdían precisión en el traslado al editor. La consola y el escritorio intercambian internamente esas imágenes lineales en coma flotante de 32 bits. Se comparan los componentes de la ruta para reconocer la caché incluso con separadores mixtos. El TIFF que recibe el usuario sigue siendo de 16 bits. Los dos TIFF de la [primera prueba en Linux](results/linux/paneles_antes.json) ya coincidían. La precarga de una fotografía vecina se identifica por el contenido del original y por los ajustes que emplea la referencia para el visor. La clave en disco y el revelado para exportación mantienen la receta de decodificación completa.

Se igualaron los límites y los pasos del deslizador de exposición, el estado del selector al cambiar de foto, el porcentaje del visor, el historial y los mensajes. El perfil guarda el conjunto de controles de su categoría sin trasladar el recorte de la fotografía. Al pegar se conserva la identidad del perfil de destino. El ICC estándar se materializa en la sesión. La [repetición intermedia de Windows](results/windows/paneles_intermedio.json) y [la de Ubuntu](results/linux/paneles_intermedio.json) dejaron 22 diferencias por sistema. Se corrigieron la inicialización de la sesión, el orden de los campos de la mochila y la escritura repetida de ajustes sin cambios.

Los 12 archivos incluyen el TIFF preexistente, los dos nuevos, una receta YAML, tres perfiles JSON, la sesión, dos mochilas y dos Proof. Los ocho documentos distintos con relojes reales conservan las fechas de creación, actualización, revelado o emisión y los campos de firma derivados. Se validan los Proof contra sus respectivos originales y TIFF. El [control de reloj](../ajustes/referencia.py) solo modifica los proveedores de tiempo del proceso de prueba de Python. La igualdad obtenida al repetir la referencia no sustituye la comparación directa ni autoriza a descartar esas diferencias.

Después de cambiar el cierre de la ventana en la prueba de referencia se repitió la serie completa en [Windows](results/windows/paneles_cierre.json) y [Ubuntu](results/linux/paneles_cierre.json). En cada repetición coincidieron los dos TIFF con los de la serie anterior. Se obtuvieron de nuevo los resultados de la tabla, incluidos los ocho documentos distintos con hora independiente.

## Revelar con la fotografía abierta

Al abrir un RAW, ProbRAW recupera el perfil registrado de esa fotografía. Si el perfil ya no está en la sesión, conserva los ajustes de la imagen. Un TIFF abierto conserva el perfil de la sesión. Al completar la selección, la interfaz vuelve a leer la mochila del RAW y actualiza la imagen y los controles. Las dos entradas que estaban pendientes siguen en la cola.

La [prueba del visor](../visor/abrir.py) usa una sesión cuyo perfil activo es A. Se abre desde la lista un DNG sintético de 720 × 480 con un recorte de 540 × 360 y un giro de 90°. Se comprueban dos casos. En el primero, el perfil B sigue registrado. La vista inicial tiene los ajustes de la fotografía y, al revelar, pasa a Adobe RGB. La exposición del perfil es 0,125 y el control muestra 0,13. El segundo conserva los ajustes propios en ProPhoto RGB, con exposición de −0,25. La segunda ejecución puede reutilizar la imagen lineal de la caché. Los dos casos conservan el TIFF previo, el original y la medición MTF.

En la primera ejecución Rust aplicaba el perfil A en ambos casos. Diferían los cuatro TIFF y las veinte ventanas. Tras corregir la selección del perfil quedaban diferencias en el giro, el recorte, el porcentaje de zoom, la precarga de las dos fotografías contiguas y la actualización de la vista. En otra ejecución la mochila tenía los mismos valores, pero cambiaba el orden de `crop_rect` y `crop_normalized`. Se corrigió el escritor y se añadió una prueba del orden de los campos.

| Evidencia | Windows | Ubuntu 22.04 en WSL2 |
| --- | --- | --- |
| Primera ejecución | [Con B](results/windows/visor_antes.json) · [Propios](results/windows/manual_antes.json) | [Con B](results/linux/visor_antes.json) · [Propios](results/linux/manual_antes.json) |
| Ejecución actual | [Con B](results/windows/visor.json) · [Propios](results/windows/propios.json) | [Con B](results/linux/visor.json) · [Propios](results/linux/propios.json) |
| Orden de escritura | [Antes](results/windows/orden_antes.json) · [Después](results/windows/orden.json) | [Antes](results/linux/orden_antes.json) · [Después](results/linux/orden.json) |

Por sistema coinciden los dos TIFF de 360 × 540, sus muestras, sus ICC, los dos informes del panel y diez ventanas completas. Se cotejan la apertura, el revelado, Nitidez, la cola y la vuelta a la fotografía. La sonda de Qt serializa el ángulo como `90` y la de Python como `90.0`. La mochila emitida guarda `90.0` en los dos programas. Las capturas y los informes se comparan completos.

En cada recorrido coinciden dos de los cuatro ficheros con relojes independientes. Cambian `generated_at_utc`, la huella y la firma de Proof, así como `updated_at` y `outputs[0].rendered_at` de la mochila. Con una identidad efímera común y reproduciendo los instantes de Rust en Python coinciden los cuatro ficheros, byte a byte. El [control de igualdad](../visor/comprobar.py) conserva ambos resultados y las diferencias siguen abiertas.

## Aplicar a la selección y a la carpeta

El botón **Aplicar a selección** y la acción asignada a **Ctrl+R** revelan las imágenes seleccionadas. **Aplicar a carpeta** procesa los archivos compatibles del directorio indicado, sin recorrer las subcarpetas. Los tres recorridos usan los controles actuales o el perfil de revelado activo, aunque haya otros perfiles asignados en la cola. El [motor de Rust](../desktop/src/editor/batch/direct.rs) toma una copia de esos ajustes antes de iniciar el trabajo y el [adaptador de Qt](../desktop/src/direct.inc) muestra el informe en la pestaña **Ajustar / Aplicar**.

Antes de la corrección, Rust usaba la cola persistente para estas tres acciones. Con dos entradas pendientes, al reabrir la sesión solo quedaba una y coincidían tres de los seis TIFF. Tras separar las acciones, la comparación de las pantallas reveló diferencias en el tamaño de las miniaturas, los indicadores de ajustes, el estado de los botones y el texto de los perfiles. En el ensayo manual también cambiaban la carta de color, los argumentos de Argyll y la geometría guardada. Se corrigieron esas diferencias y se repitieron los recorridos con los nuevos ejecutables.

| Por sistema | Perfil A | Ajustes actuales |
| --- | ---: | ---: |
| Estados de los controles y ventanas completas idénticos | 12 de 12 | 12 de 12 |
| Informes JSON del panel idénticos, comprobados por SHA-256 | 3 de 3 | 3 de 3 |
| TIFF completos, muestras e ICC idénticos | 6 de 6 | 6 de 6 |
| Archivos idénticos con relojes independientes, incluido el TIFF previo | 7 de 14 | 7 de 14 |
| Archivos idénticos al repetir con los mismos instantes | 14 de 14 | 14 de 14 |
| Entradas pendientes con perfil B tras reabrir | 2 de 2 | 2 de 2 |

Se usan un DNG sintético con ajustes propios, un PNG con el mismo nombre base y un TIFF. El destino ya tiene un TIFF que se conserva intacto. Se comprueban los sufijos desde `_v002` hasta `_v005`, un JPEG dañado, una carpeta vacía, una ruta ausente y una selección vacía. La imagen de la subcarpeta y el fichero de texto quedan fuera del lote. La medición MTF previa permanece en la mochila. Se comparan las capturas antes y después de que desaparezca el aviso de tarea, el panel de derivados desplazado hasta el final, el monitor y la reapertura.

Cada TIFF nuevo se comprueba junto con su Proof y su original. Con relojes independientes cambian la hora UTC, la huella firmada y la firma de los seis Proof. En la mochila cambian los dos valores `rendered_at` y `updated_at`. Los resultados de la repetición con horas comunes se guardan por separado. El [verificador](../aplicar/comprobar.py) exige que los campos diferentes estén declarados y conserva el código de salida estricto.

| Recorrido | Windows | Ubuntu 22.04 en WSL2 |
| --- | --- | --- |
| Primera ejecución | [Cola compartida](results/windows/acciones_antes.json) | [Cola compartida](results/linux/acciones_antes.json) |
| Antes de corregir las miniaturas | [Primer ajuste](results/windows/acciones_intermedio.json) | [Primer ajuste](results/linux/acciones_intermedio.json) |
| Con perfil activo | [Perfil A](results/windows/acciones.json) | [Perfil A](results/linux/acciones.json) |
| Sin perfil activo | [Manual](results/windows/manual.json) | [Manual](results/linux/manual.json) |

En pruebas independientes de Rust se guarda y recupera un perfil RAW sin imagen abierta y se copia la nitidez entre dos copias temporales del NEF. Se comprueba que la mochila de origen queda intacta y que el destino conserva su medición MTF.

En este recorrido la sonda selecciona las miniaturas sin abrir la imagen en el visor. Activa la acción del menú y verifica que tenga asociado Ctrl+R. En una prueba adicional se pulsó **Ctrl+R** en el ejecutable de Ubuntu, sin selección, desde cada una de las tres pestañas. Se comprobó el aviso y se cerró con **Esc**. La [captura completa de cada estado](results/linux/teclado.json) coincidió en RGB y el cuadro midió 350 × 110 en los seis casos. Se usó un servidor X11 virtual aislado a 1440 × 900. Queda por probar el teclado con otras combinaciones de foco y sistemas, los perfiles de cámara y las interacciones durante el procesamiento.

## Una cola que se puede volver a procesar

La prueba acciona **Revelar cola** con un TIFF de 16 bits, un JPEG dañado, un PNG ausente y una extensión incompatible. Ya existe un fichero con el nombre de salida del TIFF. Se reabre la sesión, se retira el JPEG, se repone el PNG y se vuelve a procesar. Finalmente se prueban una lista sin entradas válidas, la limpieza y una cola vacía.

| Resultado por sistema | Antes | Ahora y referencia |
| --- | ---: | ---: |
| Vistas completas iguales | 1 de 8 | 8 de 8 |
| TIFF nuevos de salida | 5 | 2 |
| Ficheros en el destino, incluido el anterior | 19 | 5 |
| Ficheros previos sobrescritos | 0 | 0 |

El TIFF correcto recibe el sufijo `_v002` una sola vez. Quedan tres errores después del primer intento. Al reabrir, la fila conserva el mensaje y recupera la barra en cero. Después del reintento solo queda la extensión incompatible. Coinciden los 13 eventos de progreso de los dos procesados, los mensajes del monitor y sus porcentajes. El primer trabajo asigna el 50 % del avance global a cada imagen procesable. Las dos entradas que fallan la comprobación previa no alteran ese denominador.

Los [estados de la cola](../desktop/src/session/queue.rs) se guardan por sesión. La [exportación](../desktop/src/delivery.rs) lee directamente TIFF, JPEG y PNG en cola, lo que evita aplicar dos veces la curva de salida. El [informe](../desktop/src/delivery/settings.rs) expresa los ajustes en sus unidades de aplicación. Se conserva la etiqueta histórica de software TIFF según [ADR-005](../DECISIONS.md). Para determinar qué componentes se ejecutaron deben consultarse las huellas y las pruebas de aislamiento.

En un ensayo adicional de Rust se pidió cancelar durante la primera de dos imágenes. Se cerró el proceso y se abrió otro mediante la sesión reciente. Se procesó la única entrada pendiente. Las dos huellas de la primera salida y su Proof se mantuvieron, los dos originales quedaron intactos y los dos TIFF ZIP conservaron las muestras. Es una prueba de recuperación de Rust. No se atribuye ese botón a la referencia.

| Evidencia | Windows | Ubuntu |
| --- | --- | --- |
| Antes de corregir la cola | [Antes](results/windows/antes.json) | [Antes](results/linux/antes.json) |
| Misma identidad de ensayo | [Cola](results/windows/cola.json) | [Cola](results/linux/cola.json) |
| Repetición con intervalos UTC | [Emisiones](results/windows/reloj.json) | [Emisiones](results/linux/reloj.json) |
| Cancelar y reabrir en otro proceso | [Reanudar](results/windows/reanudar.json) | [Reanudar](results/linux/reanudar.json) |
| Firmas con autoridad privada local | [Firma](results/windows/firmas.json) | [Firma](results/linux/firmas.json) |
| Compresión y número de hilos | [TIFF](results/windows/tiff.json) | [TIFF](results/linux/tiff.json) |

## Revelado de un NEF de cámara

Se repitió la misma cola sustituyendo el TIFF de entrada por una copia del NEF de prueba y conservando la misma fecha de modificación en ambas ejecuciones. La primera compilación produjo el mismo TIFF final que Python. Sin embargo, guardó vacíos los dos grupos de ajustes de la mochila `.probraw.json`, apuntó al ICC instalado fuera de la sesión y añadió una imagen lineal y un manifiesto que modificaban el contexto firmado del revelado.

La [escritura de ajustes de la cola](../desktop/src/photo/queue.rs) guarda ahora los 6 controles de detalle y los 32 de revelado de esta toma, con el perfil dentro de la sesión. Los ajustes existentes prevalecen sobre los valores iniciales. Se comprueba que al completar valores ausentes se mantienen la geometría, los puntos de curvas desactivadas, las mediciones, el historial y los campos adicionales.

En las dos plataformas coinciden los originales, el perfil ICC, los dos TIFF completos, el recorrido de la interfaz y las ocho capturas de la cola RAW. Con reloj real el archivo auxiliar difiere en `created_at`, `updated_at` y `outputs[0].rendered_at`. Los dos Proof difieren en los tres campos de emisión indicados más abajo. Al repetir Python con las mismas fechas de emisión coinciden el archivo auxiliar y los cinco ficheros del destino, byte por byte. Ambos resultados quedan registrados.

La interfaz genera por defecto la misma lista de ficheros que la referencia. Para conservar la auditoría adicional de las versiones Rust anteriores se puede definir `PROBRAW_BATCH_AUDIT=1` al arrancar el escritorio. Se ha probado por separado. La imagen lineal adicional conserva su huella y se ha verificado el vínculo del manifiesto con el original, el TIFF y el Proof. La consola mantiene sus opciones de auditoría.

| Evidencia RAW | Windows | Ubuntu |
| --- | --- | --- |
| Primera prueba del NEF | [Antes](results/windows/raw0.json) | [Antes](results/linux/raw0.json) |
| Misma toma tras la corrección | [Después](results/windows/raw.json) | [Después](results/linux/raw.json) |
| Auditoría activada expresamente | [Auditoría](results/windows/audit.json) | [Auditoría](results/linux/audit.json) |

## Ocho DNG con distintos perfiles

Se parte de ocho copias del mismo DNG Bayer de 720 × 480, con idéntica fecha de modificación. La prueba asigna perfiles en un orden que obliga a reagrupar las filas. El perfil A procede de la receta del manifiesto. El B usa el YAML explícito aunque el manifiesto incluya otra receta. El C usa la receta calibrada y el D lee el JSON indicado por el manifiesto. Hay una toma con receta propia, otra con una medición MTF sin receta y una última con ajustes manuales. Las mediciones se conservan.

| Prueba | Windows x64 | Ubuntu en WSL2 |
| --- | --- | --- |
| Primera comparación | [1 de 8 TIFF](results/windows/inicial_perfiles.json) | [1 de 8 TIFF](results/linux/inicial_perfiles.json) |
| Tras resolver perfiles y balance de blancos | [4 de 8](results/windows/lectura_perfiles.json) | [4 de 8](results/linux/lectura_perfiles.json) |
| Tras corregir el redondeo del revelado | [8 de 8](results/windows/precision.json) | [8 de 8](results/linux/precision.json) |
| Primera ejecución con dos imágenes y sin ICC previo | [Incidencia en Python](results/windows/primer_paralelo.json) | [8 de 8](results/linux/primer_paralelo.json) |
| Compilación final con una imagen por turno | [Serie](results/windows/perfiles.json) | [Serie](results/linux/perfiles.json) |
| Compilación final con dos imágenes y sRGB ya disponible | [En paralelo](results/windows/paralelo.json) | [En paralelo](results/linux/paralelo.json) |

La referencia prioriza la receta propia de la imagen. Si el archivo auxiliar solo contiene mediciones, la toma conserva el perfil de la cola. En el ensayo secuencial se procesaron las filas 1, 3 y 7 del primer grupo, seguidas de la 2, la 4, la 5, la 6 y la 8. Al integrar el revelado se localizó un redondeo prematuro en las cuatro fotos con brillo distinto de cero. Rust mantiene las muestras enteras de la decodificación y aplica exposición, curva y ajustes en coma flotante antes de la cuantización final.

En la primera ejecución simultánea la referencia de Windows registró `WinError 32` en la primera foto y produjo siete TIFF. Rust produjo ocho. La incidencia queda registrada sin atribuirle una causa no comprobada. En la repetición con el ICC sRGB preparado de antemano en ambas sesiones, los dos programas completaron las ocho fotos. El orden de los avisos entre fotos puede variar. Se conservan las secuencias completas y se cotejan además los mensajes y porcentajes de cada toma, el porcentaje global recalculado tras cada señal, el límite de dos fotos simultáneas y la finalización de cada grupo antes de iniciar el siguiente. Los cuatro estados capturados en cada recorrido coinciden en RGB.

Por sistema y modalidad coinciden los ocho TIFF completos, sus muestras y los ICC. Se verifican los Proof contra sus respectivos originales y TIFF. Con tiempos independientes cambian los ocho Proof y los ocho archivos de ajustes. La referencia se repite en serie con los dos instantes de cada foto obtenidos de la ejecución de Rust. En ese control coinciden los 24 archivos por sus huellas. Se mantienen los resultados directos en el [verificador](../grupos/comprobar.py). No se ha modificado el reloj del producto ni se han excluido los campos de fecha o firma.

## Equivalencia y límites de la prueba

* **Pantallas.** Coinciden en RGB, píxel a píxel, las 290 parejas de la regresión general a escala 1. En una repetición adicional coinciden 11 de 12, con una diferencia inicial en el orden de las carpetas de Windows. Son 72 vistas de las pestañas, ajustes y muestras en tres tamaños, 46 de los ejecutables sin instrumentar en X11 aislado, 10 de sesiones, 16 de cola con TIFF, 16 de cola con NEF, 16 de los recorridos con ocho DNG, 48 de aplicación directa, 20 del visor y 46 de los perfiles de ajuste. El comparador conserva también 150 parejas históricas, entre ellas las 20 ventanas del primer ensayo del visor y 46 de los perfiles de ajuste. De estas últimas diferían 42. En los dos ensayos anteriores de aplicación directa diferían 32 de 36. Diferían 14 de los 16 estados de la primera cola y 3 de las 32 capturas comparadas durante las correcciones de perfiles. Estas tres corresponden a la incidencia de acceso compartido en la primera ejecución simultánea de Windows. La captura se hace en estados concretos. Los ensayos de [nitidez durante la carga](../imagenes/RESULTADO.md) mantienen diferencias de tiempo. Quedan pendientes el monitor físico y otras combinaciones de pantalla.
* **Cola.** Con una identidad efímera común coinciden los dos TIFF completos por sistema, las muestras, el perfil ICC y los ajustes de Proof. Los informes con relojes reales difieren en `generated_at_utc`, `signature.signed_payload_sha256` y `signature.value`. La repetición de control confirma que los instantes pertenecen al intervalo de cada proceso. Si se aportan a Python los mismos instantes de Rust coinciden los cinco ficheros, incluidos ambos Proof. Las ejecuciones originales permanecen en el registro. Con identidades diferentes varían además dos campos de clave pública en la [prueba inicial de Windows](results/windows/individual.json) y la [de Ubuntu](results/linux/individual.json).
* **Regresión.** Por sistema coinciden cinco estados de sesión con cien valores, 30 escrituras TIFF y sus 30 verificaciones de Proof, y 200 errores de RAW ausente en la serie de control. Se han verificado seis salidas firmadas desde el escritorio por sistema. Los ensayos de compresión comparan escritores con las mismas muestras y perfil. La prueba de cola compara el recorrido completo desde el original.
* **Consola y motor.** Pasan 40 casos de compilación por plataforma, 20 válidos y 20 errores esperados. Se repitieron 1.492 comprobaciones de argumentos y 32 entre procesos por sistema. Cargo superó 45 pruebas de consola, nueve de núcleo, cuatro de identidades y 79 de escritorio en Windows y 80 en Ubuntu. Clippy pasó en los tres componentes. Rust Anything verificó las grabaciones de 18 unidades y 11.942 casos. El [inventario de Windows](results/windows/checks.json) mantiene 1.288 entradas sin acreditar y el [de Ubuntu](results/linux/checks.json) 1.289, sin exenciones. El inventario incluye también scripts y catálogos de traducción.
* **Imágenes y lotes.** Con las compilaciones anteriores a la incorporación de herramientas coinciden directamente [36 de 39 en Windows](results/windows/images.json) y [37 de 39 en Ubuntu](results/linux/images.json). Los 38 TIFF por sistema coinciden, al igual que los 48 archivos del editor y las cinco regiones NEF. Los tres lotes de cada plataforma también coinciden con horas comunes. En el [primer intento de la edición anterior](results/windows/contencion_camara.json) Python obtuvo acceso denegado en `lote/_profiles/sRGB.icm` y dejó 17 archivos. Rust generó los 20. La repetición en directorio nuevo completó el lote en las dos aplicaciones.
* **Herramientas del paquete.** Al extraer la distribución coinciden [35 de 39 en Windows](results/windows/images_paquete.json) y [38 de 39 en Ubuntu](results/linux/images_paquete.json). En Windows, al quitar ExifTool del PATH, Rust sigue usando la copia incluida y devuelve las dimensiones de la imagen. Python deja el campo sin valor. [Cambian los campos de los seis Proof, sus firmas y las huellas en el manifiesto](results/windows/exiftool.json). Al dar a ambos programas [la misma herramienta](results/windows/exiftool_comun.json) coinciden 36 de 39 directamente y los tres lotes con horas comunes. El embalaje de Argyll también afecta a la prueba que requiere la ausencia de `colprof` y a la ruta de `xicclu` en los errores. Se conservan las cinco pruebas previas y las dos discrepancias al extraer cada paquete en [Windows](results/windows/battery_paquete.json) y [Ubuntu](results/linux/battery_paquete.json).
* **Errores de RAW ausente.** En cuatro [series de Ubuntu](results/linux/ausente_series.json) Rust mantuvo el mismo mensaje durante 800 procesos de dos rutas inexistentes. Para `falta.NEF` la referencia devolvió una vez `Image too big for processing` y tres veces `Input/output error`. Los códigos de salida fueron 2. En Windows se verificaron 200 procesos.
* **Incidencia del primer lote de Windows.** En la [ejecución anterior del visor](results/windows/contencion.json), Python devolvió 2 al acceder a `_profiles/sRGB.icm` y Rust devolvió 0. Se conserva el [mensaje original](results/windows/contencion_error.json). Faltaban el manifiesto, `carta.tiff` y su Proof. En la [repetición desde otra carpeta](results/windows/repeticion_visor.json) ambos generaron los 20 archivos y devolvieron 0. La incidencia inicial queda incluida en el control estricto.
* **Cierre y orden de carpetas en Windows.** La referencia Python terminó con 0xc0000409 en Qt6Core.dll en dos intentos. El primero sucedió después de registrar las doce imágenes al aplicar a la selección y el segundo tras las cuatro del control de tiempo del lote paralelo. El [registro](results/windows/cierre_referencia.json) conserva las horas, el código, las huellas de los registros locales y la relación con las repeticiones. No se pudo establecer la causa. La sonda ahora solicita el cierre normal de la ventana y procesa las eliminaciones pendientes de Qt. En [una repetición](results/windows/acciones_orden.json) el primer fotograma muestra 01_ORG por encima de 00_configuraciones en Python. En Rust aparecen en orden alfabético. Son 6.782 píxeles distintos en el árbol de carpetas. Coinciden los otros once estados, los seis TIFF y los tres informes del panel. En la [siguiente ejecución](results/windows/acciones.json) coinciden las doce ventanas. Se conserva la diferencia transitoria y los dos fallos en el control estricto.
* **Credenciales.** En la batería independiente de emisión, 9 documentos o firmas C2PA por sistema y 11 Proof en Windows o 5 en Ubuntu difieren. Coinciden los 13 rechazos C2PA y 16 de Proof de cada sistema. El diagnóstico `check-c2pa` identifica el módulo y las bibliotecas realmente presentes y difiere en `module_path` y `native_libraries` en [Windows](results/windows/diagnostics.json) y [Ubuntu](results/linux/diagnostics.json). La [emisión repetida](../lectura/RESULTADO.md) caracteriza la variación del propio firmante.

Quedan por resolver el ajuste de las rutas largas y los avisos durante la carga. Los ensayos incluyen DNG sintéticos y un NEF. Se ha comprobado el [ciclo de instalación del DEB en un entorno desechable](../instalacion/README.md). Siguen pendientes macOS nativo, el escritorio Linux físico y la instalación y desinstalación de Windows en un equipo de prueba. **No se ha aceptado ninguna diferencia ni se ha sustituido la aplicación original.**
