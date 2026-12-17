# ProbRAW · Edición con ratón, panel RAW y exportación

16 de diciembre de 2026 · Windows x64 y Ubuntu 22.04 amd64 en WSL2. La validación de macOS queda aplazada. Se mantiene su soporte previsto y se excluye del cómputo de esta fase.

[Comparar el panel RAW](../target/mandos-a_pxntim/ProbRAW-mandos.html) · [Comparar las tres pestañas](../target/mandos-a_pxntim/ProbRAW-comparacion.html) · [Paquetes](../README.md) · [Huellas](paquetes.sha256) · [Windows](results/windows) · [Ubuntu](results/linux) · [Revisión anterior](../miniaturas/RESULTADO.md)

## Qué cambia al editar

- **Rueda del ratón.** Al recorrer un formulario desplazable, pasar la rueda por un campo sin foco podía cambiar los ajustes de la foto. La beta y la versión anterior de Rust lo hicieron en los siete controles ensayados. Ahora se desplaza el formulario. Para ajustar un control con la rueda, se le da el foco con un clic o con Tab. El cambio se limita a campos numéricos, deslizadores y listas desplegables de los formularios. Se conserva el comportamiento del visor y de las listas abiertas.
- **Ancho del panel RAW.** Al estrecharlo se colocan en más filas los campos, las acciones de perfiles y los botones de exportación. Las etiquetas largas se reparten en varias líneas. Los nombres de ruta completos se consultan en sus campos. A 370 píxeles se eliminan 98 píxeles de recorrido horizontal en Windows y 303 en Ubuntu. El recorrido vertical máximo aumenta de 670 a 836 y de 636 a 866 píxeles, respectivamente. El [comparador](../target/mandos-a_pxntim/ProbRAW-mandos.html) conserva 24 capturas originales en dos anchos y dos posiciones, con la beta, el Rust anterior y el actual.
- **Detalle.** La ayuda de un ajuste perdía un píxel de altura en las doce ventanas probadas. El botón ahora cabe en su fila y se mantiene la altura de 320 píxeles de la zona de gráficas.
- **Historial del DNG.** Al exportar, Rust añadía un campo opcional vacío al JSON adjunto. Se corrigió la lectura que lo creaba, se retira el valor nulo heredado al guardar y se preservan los ajustes existentes de la misma receta y la información de cada salida. Una exportación posterior sin registro de ejecución no hereda el de la anterior.

El cambio de interacción y de distribución se presenta para revisión. La referencia de Python se conserva intacta. Se emplea para contrastar las funciones declaradas, junto con pruebas independientes que permiten detectar errores compartidos. Continúa la validación de equivalencia.

## Pruebas del escritorio

| Prueba por sistema | Windows | Ubuntu |
| --- | ---: | ---: |
| Campos que cambiaban sin foco en la beta y en el Rust anterior | 7/7 | 7/7 |
| Campos que cambian sin foco en la versión actual | 0/7 | 0/7 |
| Campos ajustables con foco y rueda | 7/7 | 7/7 |
| Anchos con desbordamiento horizontal en la beta y en el Rust anterior | 7/10 | 8/10 |
| Anchos con desbordamiento horizontal en Rust actual | 0/10 | 0/10 |
| Paradas de Tab completas en RAW, anterior → actual | 237 → 320 de 320 | 186 → 320 de 320 |
| Paradas de Tab completas en Detalle, anterior → actual | 324 → 336 de 336 | 324 → 336 de 336 |
| Ventanas completas idénticas a Python | 8/48 | 8/48 |
| Pruebas Rust del escritorio superadas | 129/129 | 130/130 |
| Casos directos de consola idénticos a Python, con el mismo binario anterior | 86/91 | 87/91 |

Se usaron la misma carta sintética y los mismos tamaños por sistema. Los controladores [Python](referencia.py) y [Rust con Qt](dialog.inc) entregan eventos de rueda a la ventana con el puntero sobre el control. Se registran la clase alcanzada, el foco, el valor y el desplazamiento. En Rust se comprueba además el estado de edición de la foto. En la versión anterior, cinco gestos sin foco también alteraban ese estado. En el programa actual, sin foco los siete gestos desplazan 60 píxeles en el sentido esperado y dejan intacta la edición. Con foco se reproduce el primer incremento original en nitidez, radio, paso de píxel, matiz, iluminante, intensidad y borde de desentramado.

La prueba de Tab en Rust mide el foco, el acceso al centro del control y el rectángulo visible completo. Se ensayan 32 paradas por cada uno de diez anchos de 280 a 930 píxeles en RAW y 28 paradas por cada una de doce alturas de 700 a 1.020 en Detalle. Se comprueban también 45 elementos del formulario por ancho y diez destinos directos de foco por altura. La beta aporta las medidas del panel y los eventos de rueda. Las cifras de Tab corresponden a las dos versiones de Rust.

Los 96 pares del [comparador general](../target/mandos-a_pxntim/ProbRAW-comparacion.html) incluyen Sesión, Ajustar / Aplicar y Monitor a escala 1. Se conserva el tamaño efectivo de la beta para la comparación directa. A 1.366 × 768 y 1.280 × 700 la beta aumenta la altura a 890 en Windows y 858 en Ubuntu. Rust también se ensaya a la altura solicitada. En cada tamaño coinciden 20 de las 25 geometrías registradas. Cambian las posiciones o tamaños del paso de píxel, la nitidez, la ruta de receta, el método y el borde. La zona medida del visor y los planos RGB coinciden. Persisten 17 diferencias directas de Muestras por tamaño, documentadas en la [revisión de las lecturas](../lecturas_lab/RESULTADO.md). Las galerías compacta y de calibración son anteriores y se conservan por su valor comparativo.

### Carga de la miniatura

Se comparó el escritorio de distribución con el anterior en los dos órdenes. En cada sistema la primera captura mostró la tira definitiva en 2 de 8 aperturas. En las otras seis cambiaron 5.408 píxeles de la tira. Las siguientes cuatro capturas por apertura coinciden entre sí y con el otro orden en los cuatro tamaños, 32 de 32 por sistema.

La [sonda temporal](tiempos.py) demuestra por qué esperar solo a que la cola esté vacía y exista un icono no garantiza que haya terminado la carga. Al abrir la carta se coloca primero la vista previa de 220 × 146. La solicitud del lector de miniaturas se programa con un temporizador de 220 ms. En los 16 ensayos de la sonda el primer control se ejecutó antes de que entrara la solicitud en la cola. La entrega de 132 × 88 llegó entre 280 y 312 ms en Windows y entre 296 y 354 ms en Ubuntu. Son medidas de esta ejecución. El tiempo real varía con el equipo y la carga.

Se guardó la captura inicial y se obtuvo otra después de observar la solicitud, el fin del trabajo y la entrega al hilo de interfaz. El contenido inicial fue diferente exactamente cuando el lector llegó después de la captura. En las ocho aperturas por sistema la tira definitiva coincide con el ejecutable de distribución. Los resultados de la sonda y los del ejecutable se conservan por separado en `tiempos.json` y `tiras.json`. Queda por valorar la transición inicial en una pantalla física.

## Lotes, informes y archivos

Se reprodujeron con el perfil A y con ajustes manuales doce estados de la interfaz por recorrido. Se incluyen una selección vacía, una ruta inexistente, una carpeta sin fotos, selección múltiple, la acción asociada a Ctrl+R, procesamiento de la carpeta, retorno al monitor y comprobación de la cola. Se verifican el error de la imagen dañada, las colisiones de nombres, la conservación del TIFF previo y las huellas de seis originales. En esta prueba se activa la acción de Qt. La pulsación de Ctrl+R se verifica por separado en X11 aislado en Ubuntu con la selección vacía.

En los cuatro recorridos finales, dos por sistema, coinciden con Python los doce estados, los informes registrados y los seis TIFF completos con sus muestras y perfiles ICC. Las firmas de los seis Proof se verifican. En las capturas de cada recorrido coinciden Monitor y el retorno. Las otras diez muestran diferencias. El recuento de esas doce capturas es independiente del comparador general.

| Archivos de cada ejecución | Antes del arreglo del JSON | Después |
| --- | ---: | ---: |
| Comparación directa entre ejecuciones independientes | 7/14 | 7/14 |
| Repetición de Python con las fechas de Rust | 13/14 | 14/14 |

Los siete archivos idénticos directamente son los seis TIFF nuevos y el TIFF conservado. La fecha de generación de los seis Proof cambia y con ella la huella firmada y la firma. En el JSON adjunto cambian las marcas de tiempo de dos salidas y la de actualización. La repetición con las mismas fechas se registra aparte. Las pruebas comparan huellas de archivos completos sin eliminar campos para obtener coincidencias.

En `seleccion.json` y `manual.json` se conserva la ejecución intermedia, con los cambios de interfaz ya incorporados y el defecto del historial aún presente. En el archivo adjunto aparecía además `raw_processing` con valor nulo. La prueba de regresión falló en ambos sistemas y pasó tras la corrección en [photo.rs](../desktop/src/photo.rs). En `lote.json` y `perfil.json` se conserva la repetición corregida. Los ficheros `auxiliar.json` y `regresion.json` registran respectivamente la presencia del campo con las huellas del adjunto y el resultado de la prueba antes y después.

## Límites y distribución

Por plataforma se han superado 40 controles autónomos, incluidos 20 errores previstos, ocho comparaciones de cuatro archivos byte a byte y seis de sesiones guardadas. Clippy termina sin errores. Entre las dos entregas solo cambia el ejecutable de escritorio dentro de la carga útil de cada plataforma. Por identidad SHA-256 de la consola se reutilizan las 91 comparaciones y las pruebas unitarias de consola de la [entrega anterior](../miniaturas/RESULTADO.md). Coinciden los códigos y la salida de error. Siguen pendientes C2PA, la política de rendimiento, su escritura y CGATS, además de los metadatos firmados en Windows.

Se han comprobado los contenidos y el funcionamiento de los portátiles y el paquete DEB. En Ubuntu se repitieron dos ciclos de instalación en directorios aislados y una prueba desde otra cuenta sin privilegios. El control de Ctrl+R conserva la diferencia visual de Ajustar. En Windows se generó el instalador y se verificaron la cabecera y la huella. Queda pendiente el ciclo de instalación nativa del instalador de Windows en una máquina limpia.

Las comprobaciones usan Qt fuera de pantalla y X11 aislado. Los controles instrumentados se compilan en copias temporales y sus huellas se registran aparte. Las pruebas con el programa de distribución se hacen sin recurrir a Python para ejecutar sus funciones. Python sigue disponible para la comparación. La verificación de las pruebas y las huellas puede pasar mientras la comparación estricta sigue abierta. No se ha aceptado ninguna diferencia por omisión.

## Comprobación reproducible

Desde la raíz del proyecto, con el entorno de pruebas de Python y sin `-O`, los dos primeros comandos verifican el registro y los paquetes, respectivamente. El tercero devuelve 1 mientras haya discrepancias. La cuarta orden verifica o reconstruye la galería de controles.

```text
python rust/mandos/comprobar.py
python rust/mandos/comprobar.py --packages
python rust/mandos/comprobar.py --strict
python rust/mandos/galeria.py rust/target/mandos-a_pxntim
```

Para repetir los ensayos preparar [el entorno](../monitor/REPRODUCIR.md), las [dependencias](../color_nef/RESULTADO.md#comprobación-reproducible) y directorios privados nuevos. Usar un SDK de Qt y las herramientas de Rust. En Ubuntu añadir `--bundle-qt` al constructor. COMPILACION designa el directorio impreso por el constructor. Definir `PROBRAW_NATIVE_CLI` y `PROBRAW_NATIVE_GUI` con los ejecutables del juego que se esté ensayando. Fijar `QT_QPA_PLATFORM=offscreen`, `QT_SCALE_FACTOR=1`, `PROBRAW_NATIVE_ONLY=1`, `ICC_DETERMINISTIC=1` y `C2PA_TIMESTAMP_URL=http://127.0.0.1:1/stamp`.

```text
python rust/build_local.py --standalone
python rust/manual_nativo/paquete.py COMPILACION PRUEBA/distribucion
python rust/distribucion/probar.py PRUEBA/distribucion PRUEBA/extraidos
cargo test --manifest-path rust/desktop/Cargo.toml --locked --offline --release --features standalone -- --include-ignored
cargo clippy --manifest-path rust/desktop/Cargo.toml --locked --offline --release --features standalone --all-targets -- -D warnings
python rust/mandos/probar.py PRUEBA/beta python
python rust/mandos/compilar.py FUENTES_ANTERIORES.zip
python rust/mandos/probar.py PRUEBA/anterior rust
python rust/mandos/compilar.py
python rust/mandos/probar.py PRUEBA/actual rust
python rust/mandos/compilar.py --strip
python rust/mandos/tiempos.py --sizes 1800x1020 1440x900 1366x768 1280x700
```

Las [fuentes anteriores](../target/probraw-0.4.4-rust-fuentes-miniaturas-c27rvrnw.zip) se cotejan con sus huellas. Seleccionar los ejecutables de la entrega anterior antes de ejecutar la sonda anterior y devolver las variables a la compilación actual antes de ensayar la actual. El parámetro `--strip` prepara la sonda temporal. Las tres compilaciones usan el mismo destino y deben ejecutarse en el orden indicado con sus pruebas intercaladas.

Para los lotes, dejar `PROBRAW_QA_VISOR` sin definir y usar la [prueba de acciones](../aplicar/acciones.py). El comparador conserva `report.json` y señala también las diferencias de fechas y capturas. Para las ventanas usar el escritorio anterior como ANTERIOR, ejecutar en los dos órdenes y pasar sus directorios impresos como COMUN e INVERSA.

```text
python rust/aplicar/compilar.py
python rust/aplicar/acciones.py PRUEBA/lote
python rust/aplicar/acciones.py PRUEBA/perfil --manual
python rust/mandos/diseno.py ANTERIOR --sizes 1800x1020 1440x900 1366x768 1280x700
python rust/mandos/diseno.py ANTERIOR --reverse --sizes 1800x1020 1440x900 1366x768 1280x700
python rust/tira/orden.py PRUEBA/pares COMUN INVERSA
python rust/miniaturas/estables.py PRUEBA/pares COMUN INVERSA
```

Usar COMUN como VENTANAS en el [procedimiento de Muestras y zoom](../tira/RESULTADO.md#comprobación-reproducible). Las sondas de Muestras y de acciones comparten el ejecutable temporal en la configuración predeterminada. Terminar una antes de compilar la siguiente. Para el DEB se mantienen la [prueba de instalación](../panel_icc/debian.py) y la [prueba de usuario](../manual_nativo/usuario.py). Consultar la [cobertura histórica](../estado/cobertura.html) y los [pendientes actuales](../HANDOFF.md).
