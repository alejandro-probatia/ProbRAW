# ProbRAW en Rust · Visor y caché 1:1

16 de diciembre de 2026 · Windows x64 y Ubuntu 22.04 amd64 en WSL2

[Paquetes](../README.md) · [154 parejas a escala real](../target/barra-x7501ddg/ProbRAW-barra.html) · [56 capturas compactas](../target/barra-x7501ddg/ProbRAW-compacto.html) · [Fuentes y pruebas](../target/probraw-0.4.4-rust-fuentes-x7501ddg.zip) · [Huellas](paquetes.sha256)

**Alcance.** Queda aplazada la validación nativa de macOS. Se conserva como tarea futura y se excluye del resultado de esta fase. El control estricto de esta entrega evalúa Windows y Linux. Continúa abierto por diferencias observadas y funciones aún sin comprobar. Las pruebas con herramientas de Python y con la beta se ejecutan en entornos separados de los paquetes autónomos. La interfaz utiliza Rust y un adaptador C++ de Qt 6. Frente a la entrega de altura solo cambia el ejecutable gráfico en cada inventario de archivos de la aplicación. Los binarios de consola y sus dependencias conservan las huellas anteriores.

## Tres problemas reproducidos

### Acceso a las herramientas

A 1280 píxeles de ancho de ventana quedan 602 en el visor. En la referencia beta el extremo derecho de A/B invade 12 píxeles del siguiente botón. El porcentaje también queda cortado. En la [versión anterior de Rust](../altura/RESULTADO.md), el marco reserva 626 × 38 píxeles y el desplazamiento horizontal deja visibles 21 píxeles de alto en los botones.

La [regla de distribución](../desktop/src/viewport.rs) calcula el espacio entre botones después de reservar los anchos mínimos. El [adaptador de Qt](../desktop/src/widgets.cpp) mantiene los mismos controles y su orden al redimensionar. Con las medidas ensayadas hay una fila de 40 píxeles desde 600 de ancho y dos filas de 73 píxeles en total entre 420 y 599. La ruta seleccionada conserva el texto completo en la ayuda emergente. En un visor estrecho solo cabe parte de la ruta. El espacio para el porcentaje se mantiene. En los casos ensayados desde 677 píxeles de ancho coinciden con la beta las posiciones y tamaños de los 14 botones y ambas etiquetas.

Por sistema se ensayaron 40 anchos de 420 a 1122 píxeles y ocho cambios adicionales de ancho, texto y porcentaje. En 35 de los 48 estados de la beta se superponen botones y en 36 se recorta el porcentaje. En Rust hay cero solapamientos y recortes. Se comprobó qué control recibe el puntero en nueve puntos interiores por botón, 6048 en total. Se recorrieron tres secuencias de 14 pulsaciones o asignaciones de foco por Tab. Las mediciones anteriores de Rust abarcan 36 estados. Se mantienen ambos denominadores en la [verificación](revision.py).

### Desbloqueo tras preparar la caché

Al pulsar «Caché 1:1 actual» o «Caché 1:1 carpeta» se desactivaban el menú y la ventana. Si el temporizador estaba detenido, el resultado podía quedar sin recoger. La prueba de los botones reprodujo seis bloqueos por sistema. Una llamada de recuperación en la copia de prueba permitió recoger los resultados tras medir la inmovilización. En la versión corregida se inicia el temporizador y la caché figura como tarea activa hasta recibir el resultado. La prueba falla si interviene la recuperación.

Se enviaron 60 pulsaciones de ratón por sistema al control situado en el centro de cada botón. En 51 se comprobó la comparación, el modo de enfoque, el zoom, el encaje, los giros y la activación o cancelación de herramientas. En otras nueve se esperó a la caché con el bucle normal de eventos. Se comprobó la selección de un TIFF, el uso de uno y de dos DNG y dos pasadas por una carpeta con un DNG válido y otro truncado. En la primera se creó la caché del válido y en la siguiente se reutilizó. Las dos notificaron el error y devolvieron el control al usuario. Las huellas de los seis originales de prueba se conservaron. Se ensayó el inicio de recorte, cuentagotas y nivelación. Esta prueba de botones por sí sola no acredita todos los gestos posteriores sobre la foto.

### Indicación del zoom

El porcentaje se contrasta con la transformación de la imagen y, de manera independiente, con sus 480 × 320 píxeles, el espacio efectivo del visor y el giro. Al activar A/B con 420 píxeles de ancho se dibujan 208 píxeles de anchura en el panel de resultado de Rust. El porcentaje pasa del 100 % que mantenía la compilación intermedia al 43 % correspondiente. La beta emplea su propio encuadre y conserva un porcentaje desactualizado en 12 de 33 estados por sistema. En los mismos 33 estados, el indicador de Rust concuerda con la escala aplicada. Quedan por ampliar las pruebas con vistas transitorias de RAW y cambios de monitor.

## Comparación de la aplicación

Se cotejaron ventanas completas a escala 1, con las tres pestañas, en 1800 × 1020, 1440 × 900, 1366 y 1280 píxeles de anchura. Los dos tamaños menores se compararon a la altura común de 890 píxeles en Windows y 858 en Ubuntu. Las capturas adicionales a las alturas solicitadas de 768 y 700 se conservan aparte. La medición de [zonas](zonas.py) usa los PNG completos y comprueba primero las huellas y el número de píxeles distintos.

| Resultado de las 96 parejas a la misma escala | Windows | Ubuntu | Total |
| --- | ---: | ---: | ---: |
| Idénticas en toda la ventana | 11 | 11 | 22 |
| Diferencias limitadas al porcentaje de zoom | 15 | 15 | 30 |
| Cambios solo dentro de la barra a 1280 píxeles | 6 | 6 | 12 |
| Diferencias que alcanzan Nitidez o Muestras | 16 | 16 | 32 |

Las 30 diferencias del porcentaje explican que se pase de las 52 coincidencias de la entrega anterior a 22. Se conserva la comparación estricta, sin excluir píxeles de esos totales. El rectángulo de imagen comprobado presenta cero píxeles distintos en las 96 capturas. Las salidas RGB de monitor y sRGB coinciden en los seis tamaños por sistema. El comparador incorpora además 26 superposiciones de cartas idénticas y 32 parejas de pruebas específicas de la barra, 16 anteriores y 16 actuales. Estas 32 capturas de la ventana completa presentan diferencias y tienen un escenario de prueba propio.

| Comprobación por sistema | Windows | Ubuntu |
| --- | ---: | ---: |
| Pruebas de escritorio de Rust | 113/113 | 114/114 |
| Serie autónoma de compilación | 40/40 | 40/40 |
| Consola con salida completa idéntica | 87/91 | 87/91 |
| Códigos de salida y errores estándar | 91/91 | 91/91 |
| Estados de medición MTF | 57 | 57 |

Las diferencias de la consola afectan al diagnóstico C2PA, la fecha de CGATS y el momento de generación de ajustes. En Windows se observa además el orden de parámetros de un manifiesto firmado. En Ubuntu interviene la memoria disponible en dos pruebas de ajuste. Se contrastaron los TIFF, PNG e ICM de esta serie sin diferencias de contenido. Se conservan por separado los controles de firmas, los informes del inspector, las sesiones y el ensayo con NEF. La comprobación de AMaZE devuelve `missing_gpl3` y código 2 en Ubuntu, como en la referencia.

Dos repeticiones del ciclo del DEB en entornos privados incluyeron instalación, reinstalación, retirada, nueva instalación y purga. Se utilizó X11 virtual privado. El portátil de Windows se probó tras extraerlo y se comprobó la estructura y huella del instalador Inno Setup. Queda pendiente el ciclo completo de instalación en Windows. Las pruebas con Qt fuera de pantalla no cubren los diálogos del sistema, el manejo con monitores físicos ni la aprobación del diseño.

## Comprobación reproducible

Desde la raíz de las fuentes extraídas, colocar los seis archivos de [paquetes.sha256](paquetes.sha256) en `rust/target/barra-x7501ddg` para comprobar los binarios y galerías. El primer comando verifica también los datos de los ensayos y las huellas de los fuentes. El segundo devuelve 1 mientras sigan abiertas las diferencias.

```text
python rust/barra/comprobar.py --packages
python rust/barra/comprobar.py --strict
rust-anything obligations . --evidence --json
```

Para repetir las pruebas con fotografías generadas, seguir la [preparación del entorno](../monitor/REPRODUCIR.md) y el [procedimiento de empaquetado](../distribucion/REPRODUCIR.md). Establecer PROBRAW_NATIVE_GUI y PROBRAW_NATIVE_CLI con rutas absolutas, QT_QPA_PLATFORM=offscreen, PROBRAW_NATIVE_ONLY=1, ICC_DETERMINISTIC=1, PYTHONPATH=src y C2PA_TIMESTAMP_URL=http://127.0.0.1:1/stamp. Usar una carpeta privada nueva como PRUEBA. Ejecutar las pruebas instrumentadas en orden porque comparten una carpeta de compilación.

```text
python rust/barra/compilar.py
python rust/barra/probar.py PRUEBA/caso
```

La sonda se inserta en una copia temporal del escritorio y queda fuera de los paquetes. La prueba genera sus originales y registra tanto la referencia como la aplicación. Las mediciones previas a la corrección están en `anterior.json` y `bloqueo.json`. El registro actual se llama `ahora.json`. Para repetir la comprobación de píxeles, completar los [ensayos de altura](../altura/RESULTADO.md#comprobación-reproducible) y ejecutar `python rust/barra/zonas.py PRUEBA windows` o sustituir windows por linux. Conservar las carpetas de ambos sistemas por separado. El [ensayo de Nitidez](../panel_mtf/RESULTADO.md#comprobación-reproducible) comprueba la medición, el CSV y el tratamiento de originales.

[Registros de Windows](results/windows/) · [Registros de Ubuntu](results/linux/) · [Pendientes de validación](../HANDOFF.md)
