# Nitidez, medición MTF y exportación de datos

16 de diciembre de 2026 · ProbRAW 0.4.4 · Windows x64 y Ubuntu 22.04 amd64 en WSL2

[Paquetes y fuentes](../README.md) · [Comparador local, 212 pares](../target/panel-mtf-zicg5wz0/ProbRAW-MTF.html) · [Pruebas de Windows](results/windows/) · [Pruebas de Ubuntu](results/linux/) · [Huellas](paquetes.sha256)

**Resultado provisional.** Rust mantiene el original, impide exportar la medición de la foto anterior y produce un CSV legible sin filas vacías. La región medida coincide con el borde señalado en los dos tamaños de prueba. Cambia la distribución de los botones para poder leerlos. Queda abierta la revisión de las diferencias funcionales y visuales. La referencia Python sigue disponible sin cambios.

## Cómo se distinguió un defecto de una diferencia

Se compararon la beta, la [versión Rust anterior](../vista_png/RESULTADO.md) y la nueva. Se registraron las acciones, las dimensiones, los textos, los valores y las huellas de los originales y derivados de cada ejecución. El [ensayo](probar.py) genera TIFF RGB de 16 bits desechables. Las únicas sobrescrituras provocadas durante la prueba afectaron a ficheros sintéticos de carpetas temporales. En cada sistema se reprodujeron cinco recorridos con 57 estados y 28 pulsaciones de los siete botones de Nitidez.

| Operación | Resultado observado | Comprobación en la versión actual |
| --- | --- | --- |
| Elegir el TIFF abierto como destino CSV y confirmar | Python y Rust anterior sustituyeron el TIFF por texto. | Rust avisa y conserva la huella del TIFF. También protege archivos existentes de la carpeta de originales de la sesión. |
| Cambiar a Otra.tiff y exportar de inmediato | Rust anterior guardó un CSV con datos de Borde.tiff. | Se indica que falta la medición. No se crea el archivo. Al volver se recuperan las curvas de Borde.tiff. |
| Cancelar, rechazar o confirmar una sustitución | Se usó un CSV con contenido conocido. | Solo la confirmación reemplaza el archivo. Se comprueba de nuevo el contenido antes de publicar la salida temporal. |
| Leer el CSV en Windows | En la beta y Rust anterior cada registro terminaba en CR CR LF. Un lector CSV encontraba 1.613 filas vacías adicionales. | El archivo contiene 1.613 registros, sin filas vacías, tanto en Windows como en Ubuntu. |
| Marcar un borde a escala 1:1 en 720 × 480 | Python informó de contraste insuficiente. Analizó una zona uniforme de 77 × 77 en (241, 148). | Rust midió la zona de 99 × 99 en (310, 190). Se comprobó con otra imagen sin reducción. |
| Leer los mandos de Nitidez | En el panel de 370 píxeles, los siete botones tenían 47 o 48 píxeles de ancho. Todos quedaban por debajo del tamaño solicitado por Qt. | Se conserva el orden. Las etiquetas y los iconos caben entre 280 y 930 píxeles en los siete anchos probados. |

El [destino compartido por CSV y PNG](../desktop/src/editor/output_target.rs) verifica la selección y el contenido del archivo existente. El [diálogo](../desktop/src/mtf_tools.inc) vuelve a comprobar la identidad de la medición tras cada confirmación. Se ha probado un cambio de destino antes del guardado. No se ha simulado una modificación simultánea en el intervalo entre la última comprobación y el reemplazo.

## Comprobación de la medición

Las imágenes de 480 × 320 y 720 × 480 contienen el mismo borde sintético inclinado en el centro. A escala 1:1 se arrastró el mismo rectángulo sobre ese borde. En el primer TIFF, la región correcta comienza en (190, 110). Al ampliar el lienzo 240 píxeles en horizontal y 160 en vertical su origen se desplaza exactamente (120, 80). En la beta, las coordenadas del segundo TIFF siguen la proporción de la vista reducida de 560 píxeles. La región efectivamente analizada tiene mínimo y máximo idénticos. En Rust se obtiene la traslación esperada y las seis curvas son idénticas a las de Python en el TIFF pequeño. Los cuatro campos geométricos del resumen reflejan el cambio de tamaño. El ensayo valida estas dos geometrías con un borde conocido. Falta extenderlo a otras orientaciones, recortes y cámaras.

En la imagen pequeña se compararon los 20 renglones de resultados, las cuatro pestañas del diálogo ampliado, la selección, la actualización, la optimización automática, los ajustes de ruido y de aberración cromática y el borrado. En cada sistema se obtuvieron las mismas seis curvas que en Python en tres momentos. La MTF50 pasó de 0,076573 a 0,100885 ciclos por píxel con la nitidez automática y a 0,099710 tras la edición. Los valores aquí se redondean para su lectura. La comparación de datos usa las huellas completas, por plataforma.

El [lector de la prueba](auditar.py) reconstruye las curvas a partir de los CSV de antes y después de la edición y las compara con los JSON copiados. Cada archivo incluye una cabecera, 36 filas de resumen y 1.576 muestras. Hay 437 de ESF, 437 de LSF, 55 de MTF, 110 de MTF extendida, 437 de aberración cromática y 100 de sus píxeles. Para un paso de 4 µm se comprueba la conversión multiplicando los ciclos por píxel por 250. En la MTF extendida, el CSV almacena el indicador de frecuencia superior a 0,5 ciclos por píxel y la frecuencia física se deduce del paso.

Se comprobaron los 34 campos de contenido y la huella de la ruta de origen. Se conserva la hora real de cada medición. Los tres JSON y los dos CSV de cada plataforma difieren en bytes de los de la beta. El análisis adicional identifica el cambio de hora en ambos sistemas y el de los finales de línea en Windows. Las huellas originales permanecen en los registros. La comprobación de igualdad literal sigue abierta.

## Interfaz

En la prueba del árbol se dio a los dos programas la misma raíz temporal de sesión. El [control de Python](referencia.py) antes usaba el directorio de inicio privado. Con la misma raíz, antes de redistribuir los botones, coincidían ocho de las nueve capturas del recorrido de anchuras. A 930 píxeles persiste una diferencia en la barra superior del visor. Las capturas anteriores de otros recorridos mantienen su configuración original.

El [cálculo en Rust](../desktop/src/viewport.rs) utiliza los anchos solicitados por Qt para repartir los botones del [panel](../desktop/src/panels.h) sin solaparlos. A 370 píxeles se forman dos filas en Windows y tres en Ubuntu. A 930 píxeles vuelven a una. Se conserva la altura de 320 píxeles del gráfico. En los 26 estados de medición coinciden la posición y el tamaño del gráfico.

| Comparación a la misma escala | Windows | Ubuntu |
| --- | --- | --- |
| Vistas generales idénticas en 1366 × 768, 1440 × 900 y 1800 × 1020 | 33/36 | 33/36 |
| Controles con idéntica geometría por resolución | 23/25 | 23/25 |
| Desplazamiento vertical del paso de píxel y del control de nitidez | +40 px | +80 px |
| Planos RGB de pantalla y sRGB idénticos | 6/6 | 6/6 |
| Superposiciones de cartas idénticas | 13/13 | 13/13 |
| Ventanas completas idénticas en los recorridos específicos de Nitidez | 0/57 | 0/57 |

De las vistas generales de las tres pestañas, solo difiere la captura 6 en cada resolución. En los recorridos específicos también difieren estados transitorios, el texto de estado al optimizar, la limpieza en Windows, la vuelta a la foto en Ubuntu, el inicio sin imagen y los casos con comportamiento corregido. El [comparador](../target/panel-mtf-zicg5wz0/ProbRAW-MTF.html) conserva las ventanas completas. La herramienta de [geometría](../desktop/tests/layout.py) sigue siendo estricta por defecto. La opción `--collect` registra los desplazamientos para que [el verificador](comprobar.py) compruebe su alcance. Esta opción mantiene los controles de color.

## Regresión y límites

- En las 24 acciones de guardado de vista previa se repitieron los 17 PNG de la versión Rust anterior byte a byte por sistema. Las otras siete acciones no guardaron imágenes. Frente a la beta coincidieron 13/17 en Windows y 14/17 en Ubuntu. En Windows, al guardar inmediatamente tras cambiar de imagen, Python había guardado la nueva en la ejecución anterior y ahora guardó la anterior de 720 × 480. Rust entregó la seleccionada de 138 × 102 en ambas ocasiones. Véanse los registros [anterior](../vista_png/results/windows/edicion.json) y [actual](results/windows/previa/edicion.json).
- En los 91 escenarios ampliados de consola de cada sistema coinciden los códigos de salida y la salida de error. Hay 87 coincidencias completas. Persisten diferencias de C2PA, ajuste, guardado de ajustes y CGATS según el sistema. Se conserva el desglose de [Windows](results/windows/diferencias.json) y [Ubuntu](results/linux/diferencias.json). Las salidas TIFF, PNG e ICM comprobadas siguen siendo iguales. La serie separada de compilación pasa sus 40 casos.
- Pasaron 112 pruebas de escritorio en Windows y 113 en Ubuntu, además de 51 de aplicación, 5 de cartas, 6 de Proof y una del generador CSV en cada sistema. Se comprobó Clippy en los cinco componentes. Se repitieron los controles de los paquetes, las dos pruebas de instalación DEB en entornos aislados y las pruebas de firma local y externa de laboratorio. No se enviaron datos a un servicio público.
- Las ventanas de los recorridos se automatizaron sobre copias instrumentadas, con Qt fuera de pantalla, diálogos de Qt y portapapeles aislado. Las huellas de esas copias se diferencian de las de los binarios de distribución, que funcionan sin intérprete Python en los ensayos. Siguen pendientes los diálogos nativos, pantallas físicas y escalado del sistema, el acceso a la parte inferior en pantallas bajas, macOS y la revisión explícita de las diferencias. Los ensayos de Ubuntu dentro de WSL2 no cubren todos los entornos Linux.

## Comprobación reproducible

Desde la raíz de la entrega, con los archivos del [paquete local](../target/panel-mtf-zicg5wz0/) disponibles en esa ruta, ejecutar sin optimización de Python. El primer control comprueba los resultados, las huellas de las fuentes y los paquetes. El segundo devuelve 1 por las diferencias pendientes. El tercero enumera las obligaciones de migración.

```text
python rust/panel_mtf/comprobar.py --packages
python rust/panel_mtf/comprobar.py --strict
rust-anything obligations . --evidence --json
```

Para generar nuevos datos, seguir la [guía del entorno](../monitor/REPRODUCIR.md) con las rutas absolutas de PROBRAW_NATIVE_GUI y PROBRAW_NATIVE_CLI. Usar QT_QPA_PLATFORM=offscreen, PROBRAW_NATIVE_ONLY=1, PROBRAW_QA_VISOR=1, ICC_DETERMINISTIC=1, PYTHONPATH=src y C2PA_TIMESTAMP_URL=http://127.0.0.1:1/stamp. Utilizar una carpeta privada nueva para PRUEBA, sin fotografías reales. Ejecutar por separado en cada sistema, con la compilación local y su Qt correspondiente.

```text
python rust/panel_mtf/compilar.py
python rust/panel_mtf/probar.py PRUEBA/caso-panel panel
python rust/panel_mtf/probar.py PRUEBA/caso-medida medida
python rust/panel_mtf/probar.py PRUEBA/caso-mapeo mapeo
python rust/panel_mtf/probar.py PRUEBA/caso-destino destino
python rust/panel_mtf/probar.py PRUEBA/caso-cambio cambio
python rust/panel_mtf/auditar.py PRUEBA PRUEBA/revision
```

El [control automatizado](dialog.inc) se compila aparte. Para incorporar la ejecución previa, añadir `--previous ANTES` al último comando con sus cinco carpetas base-panel, base-medida, base-mapeo, base-destino y base-cambio. Para la regresión de PNG, ejecutar después la [secuencia de guardado](../vista_png/RESULTADO.md#comprobación-reproducible) en otra carpeta. Las dos compilaciones de prueba comparten el destino temporal de compilación. Los registros de la entrega usan rutas privadas sustituidas por identificadores y huellas. El comparador local puede mostrar nombres de carpetas temporales en las capturas.
