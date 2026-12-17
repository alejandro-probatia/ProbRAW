# ProbRAW 0.4.4 · Zoom 1:1 e histogramas

16 de diciembre de 2026 · [Aplicaciones e instaladores](../README.md) · [Comparador de capturas](../target/transiciones-pqxihanc/ProbRAW-zoom.html) · [Fuentes y pruebas](../target/probraw-0.4.4-rust-fuentes-pqxihanc.zip) · [SHA-256](paquetes.sha256)

## Qué significa el 100 %

El [manual de ProbRAW](../../docs/MANUAL_USUARIO.md) describe la lupa 1:1 como la vista a tamaño real. La [guía de color](../../docs/COLOR_PIPELINE.es.md) exige la resolución completa cuando se necesitan coordenadas reales. En la prueba, la escala del sistema es 1. Cada píxel de la fotografía corresponde a un píxel del visor. Si la foto es mayor, se ve su parte central.

La [regla de migración](../RULES.md) mantiene la beta como referencia para las funciones, los formatos y el diseño. Si contradice el propósito de un control, se mide el comportamiento previsto de forma independiente. Las divergencias se conservan para su revisión. La corrección de un defecto y la coincidencia literal se registran por separado.

## Fallos reproducidos

| Acción | Antes | Resultado de Rust |
| --- | --- | --- |
| Ajustar color y pulsar la lupa en un DNG de 720 × 480 | Rust indicaba 100 % y dibujaba al 77,78 %. Hacía falta pulsar dos veces. | Escala 1 al primer clic. El segundo conserva todos los píxeles. |
| Repetir con un DNG de 1440 × 960 | Rust indicaba 100 % y dibujaba al 38,89 %. | Escala 1 al primer clic, con el mismo encuadre que la referencia. |
| Repetir con un TIFF de 1147 × 773 | Tanto Python como Rust ampliaban hasta el 100 % una copia de 560 × 377. Repetir el clic mantenía esa copia. | La vista usa los 1147 × 773 píxeles de la foto ajustada. La diferencia con la beta queda registrada. |
| Editar a tamaño real y ampliar un paso | En el DNG pequeño se volvía a reducir la vista y el indicador llegaba al 161 %. | El ajuste conserva la escala 1 y el siguiente paso marca el 125 %. |
| Pulsar «Encajar» y volver a editar un RAW que cabe a tamaño real | Se volvía a reducir una foto ya cargada a tamaño real. | Se conserva la imagen de 720 × 480 para el nuevo ajuste. |
| Consultar el histograma tras el cambio a 1:1 | El gráfico tonal seguía contando 208.880 muestras por canal en una foto de 345.600. | Las frecuencias coinciden con la vista completa en los 64 intervalos de luminancia y de cada canal. Se actualiza también el histograma RGB. |

El [visor](../desktop/src/widgets.cpp) recupera la imagen completa antes de calcular el aumento. El [motor](../desktop/src/editor.rs) reserva el muestreo reducido para la interacción que lo necesita. Un recorte de pantalla no sustituye al histograma de la fotografía. La [prueba del motor](../desktop/src/tests.rs) conserva la comprobación de la vista rápida y añade la comparación del histograma completo.

## Verificación independiente del TIFF

La comprobación usa un TIFF sintético de 16 bits con filas y columnas impares. El [cálculo independiente](pixeles.py) parte del RGB ajustado de tamaño completo anterior al dibujo de Qt. Calcula el área central a escala 1, combina los testigos de luces y sombras mediante aritmética entera y dibuja el marco de un píxel. Compara los tres canales de cada posición, sin tolerancia ni zonas excluidas. Así se comprueba la presentación de la imagen. Los píxeles revelados y los bytes del fichero se comprueban aparte mediante las exportaciones.

En cuatro vistas por sistema coinciden los 1.591.056 píxeles en Windows y los 1.615.440 en Ubuntu. El área disponible es de 762 × 522 y 762 × 530 respectivamente. El [comparador](../target/transiciones-pqxihanc/ProbRAW-zoom.html) muestra las ventanas completas. Para ver la discrepancia con la beta, elegir «TIFF 1147 × 773» y «Primer clic en 1:1». El [antes en Windows](results/windows/antes-raster.json), el [resultado en Windows](results/windows/raster.json), el [antes en Ubuntu](results/linux/antes-raster.json) y el [resultado en Ubuntu](results/linux/raster.json) incluyen dimensiones, escala, huellas y diferencias.

## Resultados de los siete recorridos

Se ensayaron dos tamaños de DNG Bayer, tres copias por sesión y un TIFF sintético. Se conservaron los originales y un derivado previo. Se utilizaron perfiles, carpetas e identidades de prueba aislados. El sellado de prueba se dirigió al equipo local. La referencia y el escritorio instrumentado se ejecutaron fuera de pantalla en ventanas de 1440 × 960. Los controles se comprobaron también al reabrir la sesión en un segundo proceso.

| Comprobación | Windows x64 | Ubuntu 22.04 x64 en WSL2 |
| --- | ---: | ---: |
| Acciones de zoom 1:1 con escala, dimensiones e histograma correctos | 16/16 | 16/16 |
| Pasos con los mismos 26 controles | 85/85 | 85/85 |
| Vistas con imagen idéntica en la zona del visor | 67/83 | 66/83 |
| Ventanas completas idénticas en estos recorridos | 11/85 | 8/85 |
| TIFF de 16 bits idénticos al de Python | 9/9 | 9/9 |
| Informes de revelado idénticos | 9/9 | 9/9 |
| Firmas Proof verificadas contra original y derivado por implementación | 9/9 | 9/9 |
| Capturas estables de las tres pestañas a tres tamaños | 36/36 | 36/36 |
| Cartas y coordenadas | 13/13 | 13/13 |
| Consola con cotejo estricto de códigos, mensajes y archivos | [87/91](results/windows/diferencias.json) | [87/91](results/linux/diferencias.json) |
| Pruebas nativas de escritorio, consola, cartas y Proof | 107 + 51 + 5 + 6 | 108 + 51 + 5 + 6 |

Las dos ventanas sin imagen corresponden a abrir y reabrir la sesión. La escala del visor, el RGB, la imagen visible, la ventana completa y el archivo de salida son mediciones distintas. El comparador contiene 268 parejas de ventanas y cartas, de las que coinciden 117. Se mantienen los mensajes de carga, los tiempos y el resto de la interfaz en la comparación.

| Registro por recorrido | Windows | Ubuntu |
| --- | --- | --- |
| Alternar fotos con y sin ajustes | [7 pasos](results/windows/limpias.json) | [7 pasos](results/linux/limpias.json) |
| Guardar, reiniciar y revelar tres fotos | [14 pasos](results/windows/sesion.json) | [14 pasos](results/linux/sesion.json) |
| Editar, esperar y comprobar dos exportaciones | [20 pasos](results/windows/ajustes.json) | [20 pasos](results/linux/ajustes.json) |
| Zoom en DNG de 720 × 480 | [10 pasos](results/windows/zoom.json) | [10 pasos](results/linux/zoom.json) |
| Zoom en DNG de 1440 × 960 | [10 pasos](results/windows/grande.json) | [10 pasos](results/linux/grande.json) |
| Seguir editando tras ampliar | [12 pasos](results/windows/detalle.json) | [12 pasos](results/linux/detalle.json) |
| Ampliar, encajar y revelar TIFF | [12 pasos](results/windows/raster.json) | [12 pasos](results/linux/raster.json) |

## Diferencias y alcance

- En 9 vistas del TIFF por sistema, la beta parte de 560 × 377 después de activar el zoom. Rust recupera la foto de 1147 × 773. Se preserva la corrección sujeta a revisión.
- Las otras 7 diferencias en Windows y 8 en Ubuntu aparecen al pasar de una foto con ajustes a otra sin ellos. Python pasa a una copia de 560 píxeles de ancho. Rust presenta la misma foto con 720 o 1440 píxeles. En el ensayo de tres copias se comprueba que la toma sin ajustes conserva el RGB de su primera apertura. El momento en que la beta recupera la vista completa varía. En Windows, el paso «dos» recuperó los 720 píxeles en esta ejecución. En Ubuntu seguía en 560. Los dos TIFF repetidos del recorrido de espera son idénticos.
- Las capturas completas siguen reflejando tiempos de procesamiento, avisos de caché y transiciones. Antes de fijar la ventana al mismo tamaño, el segundo proceso de Windows abrió a 1440 × 922 en Python y 1440 × 900 en Rust. En Ubuntu se observaron 1440 × 900 en ambos. Las sesiones y mochilas siguen teniendo fechas diferentes. Las firmas se verifican y dependen de la hora de emisión.
- En la consola siguen cambiando las rutas de C2PA, la hora de creación de CGATS y la fecha de la política de rendimiento. También cambia el orden de parámetros del manifiesto en Windows y la memoria disponible en Ubuntu. Los 91 códigos de salida y flujos de error coinciden por sistema.
- Los controles de compilación comprueban por separado 40 casos sin Python, dos recetas del NEF de 8288 × 5520, sesiones, color y firmas. Los cuatro grupos nativos pasan Clippy. Windows conserva un aviso del enlazador de chart-pixels. Los paquetes incluyen 678 archivos en Windows y 208 en Ubuntu. El instalador de Windows se comprobó por extracción. El DEB completó dos ciclos aislados de instalación, reinstalación, retirada y purga.
- Quedan pendientes otras cámaras, pantallas físicas y escalas, la validación en macOS, el componente GPL3 de AMaZE en Ubuntu y los recorridos aún abiertos del [inventario de 34 grupos](../estado/cobertura.html). Se mantienen las divergencias para revisión y la referencia Python. No hay publicación ni aceptación general de la migración.

## Comprobación reproducible

Desde la raíz de la entrega, con las dependencias de desarrollo de la referencia y el directorio de paquetes de esta revisión en `rust/target`, ejecutar los siguientes controles.

```text
python rust/transiciones/comprobar.py --packages
python rust/transiciones/comprobar.py --strict
python rust/estado/generar.py --check
```

La primera orden comprueba también el comparador y los paquetes. La segunda devuelve 1 mientras falte la equivalencia completa. La tercera verifica el inventario histórico. Se puede repetir la comprobación de los píxeles del TIFF solo con los datos incluidos en las fuentes, sin recompilar la interfaz, mediante `python rust/transiciones/comprobar.py`.

Para generar las observaciones, seguir la [guía del entorno](../monitor/REPRODUCIR.md). Configurar PROBRAW_NATIVE_GUI y PROBRAW_NATIVE_CLI con las rutas absolutas de la compilación, QT_QPA_PLATFORM=offscreen, PROBRAW_NATIVE_ONLY=1, ICC_DETERMINISTIC=1, PYTHONPATH=src y C2PA_TIMESTAMP_URL=http://127.0.0.1:1/stamp. Usar una carpeta de pruebas privada nueva. Compilar la sonda de forma separada del programa que se distribuye.

```text
python rust/transiciones/compilar.py
python rust/transiciones/probar.py PRUEBA/caso1 limpias
python rust/transiciones/probar.py PRUEBA/caso2 sesion
python rust/transiciones/probar.py PRUEBA/caso3 ajustes
python rust/transiciones/probar.py PRUEBA/caso4 zoom
python rust/transiciones/probar.py PRUEBA/caso5 grande
python rust/transiciones/probar.py PRUEBA/caso6 detalle
python rust/transiciones/probar.py PRUEBA/caso7 raster
python rust/transiciones/auditar.py PRUEBA PRUEBA/revision --solo-actual
```

Para reproducir el antes y el después, usar las [fuentes anteriores](../target/probraw-0.4.4-rust-fuentes-63kq_dq0.zip) en otro directorio, añadir allí la carpeta transiciones de esta revisión y volver a compilar la sonda. Si el contador de histograma aún no existe, la sonda omite esa lectura. Generar los casos 4 a 7 de la misma manera con los nombres base4 a base7. Ejecutar `python rust/transiciones/auditar.py PRUEBA PRUEBA/auditoria` desde la versión nueva, con ambas series dentro de PRUEBA. Las pruebas conservan la comparación directa de archivos, ventanas y vistas. El inventario técnico de Rust Anything se obtiene por separado mediante `rust-anything obligations . --evidence --json`.
