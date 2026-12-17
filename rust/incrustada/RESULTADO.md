# ProbRAW en Rust · Vista provisional y miniatura de cámara

16 de diciembre de 2026 · Windows x64 y Ubuntu 22.04 amd64 en WSL2

[Portátiles e instaladores](../README.md) · [Comparador de 362 parejas](../target/incrustada-s7p3807f/ProbRAW-incrustada.html) · [56 capturas compactas](../target/incrustada-s7p3807f/ProbRAW-compacto.html) · [Fuentes y pruebas](../target/probraw-0.4.4-rust-fuentes-s7p3807f.zip) · [SHA-256](paquetes.sha256)

**Resultado comprobado con un NEF.** Al elegir la fotografía, el visor muestra la imagen incrustada mientras se revela el sensor. En los dos sistemas coinciden con la beta los píxeles de la vista provisional antes del dibujo, la miniatura de la tira y los datos del revelado a tamaño real. La [prueba anterior](../navegacion/RESULTADO.md) esperaba al revelado completo para presentar la fotografía. Se mantiene pendiente la fase intermedia de edición reducida. La validación de macOS se aplaza y queda fuera del recuento.

## Qué se comprobó

El [manual](../../docs/MANUAL_USUARIO.es.md) pide rapidez al recorrer fotografías y detalle para comparar o trabajar con precisión. Se contrastaron las funciones de la [beta](../../src/probraw/raw/preview.py) con el [lector aislado](../app/src/embedded.rs) y con el [visor](../desktop/src/widgets.cpp). Cada comparación usa las dimensiones y el SHA-256 de los canales RGB consecutivos. Los [registros de Windows](results/windows/camera.json) y de [Ubuntu](results/linux/camera.json) conservan las huellas. Se excluyen la fotografía y sus vistas de cámara del material entregado.

| Cotejo de píxeles | Windows | Ubuntu |
| --- | --- | --- |
| Vista provisional, antes del ajuste al panel | 1620 × 1080 | 2600 × 1733 |
| Miniatura extraída, máximo de 220 píxeles | 220 × 146 | 220 × 147 |
| Miniatura del control de la tira | 132 × 88 | 132 × 88 |
| Vista revelada inicial, beta | 1800 × 1199 | 1800 × 1199 |
| Vista revelada inicial, Rust | 8288 × 5520 | 8288 × 5520 |
| Revelado a 1:1, monitor y sRGB | 8288 × 5520 | 8288 × 5520 |

La beta de Windows carece de extract_thumb en la versión de rawpy utilizada. Se sigue el orden de búsqueda de ExifTool de esa instalación para conservar el resultado. Si falta ExifTool, el programa de Windows recurre a LibRaw. Con el entorno de búsqueda vacío y una ruta con tilde se obtuvieron en Windows las mismas dos imágenes que en Ubuntu con LibRaw. El lector rechazó entregar píxeles para una ruta ausente, un NEF truncado y un sensor DNG sintético sin imagen incrustada. La ausencia de miniatura deja libre la vía de revelado. Queda por ampliar la muestra a otras cámaras y formatos, incluidas vistas de mapa de bits. El lector de etiquetas adicional admite JPEG.

La copia provisional pasa por el perfil de monitor y se pinta en una superficie independiente. Se verificó que permanecieran intactos el resultado y el búfer colorimétrico mientras se mostraba. El JPEG nunca se asigna al documento, a los histogramas ni al exportador. El control de generación descarta resultados tardíos. Se eligieron otras imágenes a los 95, 550 y 1050 ms, se pulsaron tres miniaturas seguidas y se volvió a la fotografía anterior. En ambos sistemas la tira y el visor acabaron en la última selección y el RGB coincidió con la apertura individual de cada TIFF. El recorrido a los 1050 ms incluye el cambio con el JPEG ya visible. Todos los originales se volvieron a cotejar.

## Tiempo de primera presentación y espera de edición

| Medición | Beta Windows | Rust Windows 1 | Rust Windows 2 | Beta Ubuntu | Rust Ubuntu 1 | Rust Ubuntu 2 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Primera imagen tras el clic (ms) | 3 391 | 909 | 952 | 641 | 696 | 690 |
| Fin de la lectura inicial desde el clic (ms) | 4 766 | 20 838 | 21 384 | 1 507 | 7 583 | 6 917 |
| Máximo residente durante la lectura (MiB) | 822 | 1575 | 1574 | 935 | 1585 | 1585 |
| Tiempo adicional tras pulsar 1:1 (ms) | 17 937 | 8 522 | 8 674 | 8 211 | 1 924 | 1 943 |
| Máximo residente al pulsar 1:1 (MiB) | 3364 | 1578 | 1682 | 3477 | 1675 | 1585 |

La primera presentación requiere que el visor se pueda capturar. La lectura inicial termina con resoluciones distintas. El segundo recorrido de Rust se midió después de las compilaciones principales. Las ejecuciones comparten equipo con otras tareas y se incluyen ambas observaciones. No son tiempos garantizados. La memoria suma los procesos de la aplicación con muestreo aproximado cada 30 ms. Puede contar páginas compartidas más de una vez y omitir picos breves. Véanse los tiempos de [Windows](results/windows/tiempos/) y [Ubuntu](results/linux/tiempos/).

Se mantiene abierta la equivalencia del estado intermedio. También ha de evaluarse el dibujo de la vista provisional a distintos tamaños y escalas. El cotejo del JPEG compara el búfer de entrada al panel. Las capturas completas de las tres pestañas pertenecen a los ensayos independientes que se detallan a continuación.

## Comparación con la compilación anterior en Windows

La lectura completa del NEF tardó más que en el registro de la [prueba anterior](../navegacion/RESULTADO.md). Para separar el efecto del cambio de las condiciones del equipo, se recompiló el controlador de observación a partir del ZIP de fuentes anterior verificado. Se usaron cada vez la consola y las dependencias correspondientes, el mismo NEF, las mismas acciones y directorios nuevos. Se alternaron las dos versiones, con las demás pruebas y compilaciones de esta revisión terminadas.

| Orden | Versión | Primera imagen (ms) | Fin de la lectura (ms) | Tiempo adicional para 1:1 (ms) |
| ---: | --- | ---: | ---: | ---: |
| 1 | Anterior | 21775 | 21775 | 8650 |
| 2 | Actual | 910 | 21188 | 8707 |
| 3 | Actual | 907 | 21335 | 8680 |
| 4 | Anterior | 21133 | 21133 | 8703 |

En las dos pruebas de la versión actual apareció una imagen provisional en 907 y 910 ms. La anterior necesitó entre 21,1 y 21,8 segundos para presentar la fotografía. El revelado completo tardó entre 21,1 y 21,8 segundos en las cuatro pasadas. En este control no se observa una penalización clara del revelado completo. Dos mediciones por versión no permiten generalizar el rendimiento a otras cámaras y equipos. Las huellas del revelado final coinciden en las cuatro. Ver los [cuatro registros](results/windows/control/).

## Exportaciones y diseño

En cada sistema se reprodujeron ocho recorridos con 117 acciones y 60 estados, incluyendo arrastres, cambio rápido, selección múltiple, ajustes y exportación. Se comprobaron los ficheros y se mantuvo el derivado preexistente. Los informes de lote y las pruebas de firma se evalúan por separado.

| Comprobación | Windows | Ubuntu |
| --- | ---: | ---: |
| TIFF idénticos byte a byte | 26/26 | 26/26 |
| Informes de lote idénticos | 22/22 | 22/22 |
| Datos RGB internos idénticos | 60/60 | 60/60 |
| Vistas de fotografía idénticas | 59/60 | 59/60 |
| Ventanas completas idénticas durante esos recorridos | 0/60 | 0/60 |
| Ventanas completas idénticas en la comparación de las tres pestañas | 11/48 | 11/48 |
| Superposiciones de cartas idénticas | 13/13 | 13/13 |

En las firmas cambian la hora de generación, la huella del contenido firmado y el valor de firma. Con la misma identidad temporal y la misma hora, los documentos de control coinciden. En la comparación directa se mantienen las diferencias. El ensayo de las tres pestañas tiene escenarios propios. En sus 96 capturas coinciden los rectángulos de imagen. En las ventanas completas difieren el porcentaje, la barra, Nitidez o Muestras.

En el recorrido de arrastre, la única vista de foto distinta por sistema aparece al pasar con 1:1 de un DNG a un TIFF de 138 × 102. Ambos muestran 100 %. Rust representa la fotografía en 138 × 102 y la beta la amplía hasta cubrir el visor con una rejilla. La huella RGB anterior al dibujo es la misma. La comparación conserva toda la vista, incluidos los avisos de recorte. Véase «Imagen · Arrastre y zoom» y el paso «Cambiar» del comparador. El [ensayo independiente de escala](../escala/RESULTADO.md) comprueba el tamaño real sin superposiciones y se ha repetido con 33 mediciones por sistema en TIFF y DNG.

El panel de Nitidez tiene 356 píxeles de ancho. En Windows mide 154 píxeles de alto en la beta y 114 en Rust. En Ubuntu mide 174 y 94. El [comparador de paneles](../navegacion/exportar.py) registra las dimensiones, las diferencias en el área común y todos los píxeles sin correspondencia, sin reescalar. La primera ejecución del comparador anterior se detuvo al detectar tamaños distintos. Las diferencias de diseño permanecen pendientes de revisión.

## Paquetes

Se superaron 41 pruebas unitarias de la consola por sistema y 119 pruebas de escritorio en Windows y 120 en Ubuntu, incluidas las dos que requieren NEF y ProPhoto. La compilación autónoma pasó los 40 casos de cada sistema sin delegar en Python. Los paquetes de ejecución conservan el adaptador de Qt 6 en C++ y bibliotecas nativas. En los inventarios respecto a la entrega anterior solo cambiaron los binarios de consola y de escritorio. Los componentes externos conservan sus huellas. Python interviene como referencia temporal y herramienta de pruebas.

En cada sistema coinciden 87 de 91 salidas completas de consola y los 91 códigos de salida y errores estándar. Coinciden los TIFF, PNG e ICM comprobados. Persisten diferencias en el diagnóstico de C2PA, la fecha CGATS y el momento de generación de ajustes. Se observa también el orden de parámetros de un manifiesto firmado en [Windows](results/windows/diferencias.json) y la memoria disponible en [Ubuntu](results/linux/diferencias.json). AMaZE devuelve `missing_gpl3` y código 2 en Ubuntu en ambos programas.

Se probaron el ZIP, el TAR.GZ y el DEB extraídos. En Ubuntu se repitieron dos ciclos de instalación, reinstalación, retirada, instalación y purga en entornos aislados sin cambios en el estado del gestor de paquetes del anfitrión. Se verificaron la estructura y la huella de Inno Setup. Quedan pendientes la instalación completa de Windows, los diálogos nativos y las comprobaciones de pantallas físicas. Ver [pendientes](../HANDOFF.md).

## Comprobación reproducible

Ejecutar desde la raíz de los fuentes extraídos con Python 3.12 sin optimizaciones y Pillow. Copiar los seis archivos de [paquetes.sha256](paquetes.sha256) a `rust/target/incrustada-s7p3807f` para incluir los ejecutables y las galerías. El modo sin opciones comprueba solo fuentes y registros. El modo estricto devuelve 1 por los pendientes de Windows y Linux. El inventario de Rust Anything comprueba que siguen representadas las obligaciones del proyecto. No mide la aceptación funcional.

```text
python rust/incrustada/comprobar.py --packages
python rust/incrustada/comprobar.py --strict
rust-anything obligations . --evidence --json
```

Para reproducir los recorridos reales, preparar el [entorno de Qt](../monitor/REPRODUCIR.md), los [paquetes](../distribucion/REPRODUCIR.md) y psutil 7.2.2 en el entorno de prueba. Definir PROBRAW_NATIVE_GUI y PROBRAW_NATIVE_CLI con rutas absolutas, QT_QPA_PLATFORM=offscreen, PROBRAW_NATIVE_ONLY=1, ICC_DETERMINISTIC=1, PYTHONPATH=src y C2PA_TIMESTAMP_URL=http://127.0.0.1:1/stamp. Crear un directorio PRUEBA nuevo, privado y en una ruta ASCII. El NEF local utilizado en [medir.py](medir.py) se comprueba por SHA-256 y queda fuera del archivo distribuido. El controlador se compila en una copia temporal de los fuentes de escritorio.

```text
python rust/incrustada/camara.py PRUEBA/camera.json
python rust/incrustada/compilar.py
python rust/incrustada/medir.py PRUEBA/beta python control antes durante tarde triple otras volver abrir
python rust/incrustada/medir.py PRUEBA/primera rust abrir durante triple volver
python rust/incrustada/medir.py PRUEBA/actual rust antes durante tarde triple volver otras control abrir
python rust/seleccion/compilar.py
python rust/navegacion/exportar.py PRUEBA/export0 cambio
python rust/navegacion/exportar.py PRUEBA/export1 arrastre
python rust/navegacion/exportar.py PRUEBA/export2 controles --delay 75
python rust/navegacion/exportar.py PRUEBA/export3 grupo --delay 75
python rust/navegacion/exportar.py PRUEBA/export4 controles
python rust/navegacion/exportar.py PRUEBA/export5 cambio --delay 140
python rust/navegacion/exportar.py PRUEBA/export6 grupo
python rust/navegacion/exportar.py PRUEBA/export7 cambio --delay 500
```

Cada orden de exportación registra su resultado en `prueba.json` y devuelve 1 si hay diferencias. Ejecutarlas por separado. Para el control alterno de Windows se usaron los ejecutables de cada directorio de compilación y dos copias instrumentadas. Compilar la de [la versión anterior](../target/probraw-0.4.4-rust-fuentes-0ff322lr.zip) con su propio `python rust/navegacion/compilar.py` en un árbol separado. La huella del programa instrumentado recompilado puede cambiar. El controlador verifica las huellas de ambos programas distribuidos frente a sus respectivos inventarios. Ejecutar `python rust/incrustada/control.py PRUEBA/control BIN_ANTERIOR BIN_ACTUAL SONDA_ANTERIOR`, donde las dos carpetas contienen los binarios locales originales y SONDA_ANTERIOR es la ruta al ejecutable de la prueba anterior.

La [entrega anterior](../navegacion/RESULTADO.md) conserva las mediciones sin la imagen provisional. Las pruebas nuevas usan perfiles privados, escala 1 y Qt fuera de pantalla. La compilación instrumentada se identifica por separado del programa distribuido. Las huellas de la cámara se comprueban también contra la consola autónoma, sin instrumentación.

En Ubuntu, ejecutar el ensamblado del DEB con máscara 022 dentro de una carpeta privada. La prueba de instalación debe usar en su copia aislada de `rust/monitor/results/linux/packages.json` el inventario `proof.json` obtenido de la extracción de ese paquete. El comprobador rechaza cualquier otra huella antes de instalar. Conservar intacta la evidencia histórica del repositorio.

[Registros de Windows](results/windows/) · [Registros de Ubuntu](results/linux/) · [Cobertura funcional](../estado/cobertura.html)
