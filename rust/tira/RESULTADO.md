# ProbRAW · Explorador y tira de miniaturas

16 de diciembre de 2026. Windows x64 y Ubuntu 22.04 amd64 en WSL2. macOS queda aplazado. Se conserva el soporte previsto.

[Paquetes de prueba](../README.md) · [Comparar 96 pares de ventanas](../target/tira-9x727q12/ProbRAW-comparacion.html) · [Huellas de los paquetes](paquetes.sha256) · [Datos de Windows](results/windows) · [Datos de Ubuntu](results/linux)

## Resultado

El [manual](../../docs/MANUAL_USUARIO.es.md) describe la exploración de carpetas, la selección múltiple de originales y los ajustes por foto. La prueba construye una lista independiente de archivos que el explorador debe ofrecer. Compara la beta, el [escritorio anterior](../manual_nativo/RESULTADO.md) y el nuevo escritorio con los mismos nombres, píxeles y carpetas. Se registran por separado las correcciones que cambian el comportamiento de la beta. Siguen pendientes de revisión.

| Prueba | Python y Rust anterior | Rust actual |
| --- | --- | --- |
| 0 y 499 fotografías | Se listan todas | Se listan todas |
| 500 fotografías | 500 y un aviso incorrecto de archivos ocultos | 500, sin aviso |
| 501 y 533 fotografías | Faltan 1 y 33 respectivamente | 501 y 533 seleccionables |
| Aumentar de 132 a 220 px en el centro de 499 fotografías | El centro pasa de la foto 250 a la 155 | La foto 250 sigue centrada |
| Abrir otra carpeta después de ampliar | Desplazamiento anterior de 35.051 px | Posición inicial de 0 px |

El límite se aplicaba antes de ordenar. En Ubuntu quedaban fuera incluso fotografías del comienzo de la serie. El [listado de Rust](../desktop/src/browser.rs) ordena todos los archivos compatibles. En carpetas con más de 500 entradas, el [adaptador de Qt](../desktop/src/widgets.cpp) mantiene las filas y carga las miniaturas visibles y un margen de una pantalla por lado. En los recorridos ampliados se observaron entre 7 y 16 imágenes cargadas en las filas de la tira. El total de filas, las colas de trabajo y las cachés internas también consumen memoria. Esta cifra solo mide imágenes asignadas a las filas en los puntos de observación.

Se abrió la foto 533 y se seleccionaron juntas las fotos 1, 501 y 533. Al ampliar se comprobó que la última continuaba visible. Los archivos de control incluyen mayúsculas, caracteres acentuados, una subcarpeta con extensión de imagen y documentos auxiliares. La huella del conjunto principal cubre 2.037 archivos de imagen. Al terminar se comprobaron todos los originales salvo las bajas intencionadas de control.

### Foto equivocada al retirar un archivo

En la versión anterior de Rust, cuando una foto desaparecía tras el cálculo de las miniaturas y antes de aplicar el resultado, la fila siguiente heredaba sus píxeles. Se ha sustituido el número de fila almacenado por un índice persistente del modelo. La entrega se descarta si ha caducado, cambian la ruta, la carpeta o el tamaño, o la fila ya no existe. La imagen se aplica en el hilo de la interfaz. Se usa la misma comprobación en la vía nativa y en el lector auxiliar de Qt.

| Archivo restante | Color esperado | Rust anterior | Rust actual |
| --- | --- | --- | --- |
| B.tiff | `#08ee0d` | `#f40506` de A | `#08ee0d` |
| C.tiff | `#0a0be1` | `#08ee0d` de B | `#0a0be1` |

La prueba retira exclusivamente el archivo sintético A de una carpeta temporal. La secuencia de retirada se ha reproducido en Rust. La prueba de Python mide listado y posición. En otra carpeta se comprobó que una nueva B.tiff mostraba su propio amarillo. La prueba ampliada ejercitó también la lectura alternativa con datos BMP bajo una extensión TIFF.

### Desplazamiento y archivo de cámara

Se realizaron dos pasadas por sistema con 5.001 TIFF y un NEF con cuatro indicadores de ajustes, además de un archivo auxiliar. La prueba incluye siete desplazamientos consecutivos, cinco tamaños sucesivos, retorno al inicio y regreso al extremo final. Se verificó el píxel central de cada miniatura TIFF visible en los puntos medidos. Al abandonar el extremo final se liberaron el icono, la imagen y los indicadores del NEF. Los cuatro indicadores reaparecieron al volver. El conjunto ampliado suma 7.043 archivos de control, contando también las carpetas de la prueba principal y el archivo auxiliar. El NEF se usa mediante copia privada y queda fuera del ZIP de fuentes.

El píxel central de la miniatura NEF se repite en su plataforma, con `#2c3030` en Windows y `#292a2c` en Ubuntu. La diferencia queda abierta. Se requiere aislar la decodificación de la miniatura para explicar su origen. La comprobación del color de revelado se documenta en el [ensayo de cámara](../motor_raw/RESULTADO.md).

## Comparación visual y límites

Se repitió la comparación de las tres pestañas y sus paneles a escala 1. Se incluyen 12 estados por tamaño y cuatro tamaños efectivos por sistema. Se registraron 25 coordenadas de controles por tamaño. Persisten las diferencias de posición en el tamaño de píxel y el deslizador de enfoque de Nitidez. La geometría de la pestaña del explorador, las unidades, el árbol, la etiqueta de carpeta y el botón Actualizar coincide entre las tres versiones al probar anchos de 1.800, 1.440, 1.366, 1.280, 1.100 y 1.024 px. En el ancho menor el botón mide 58 px en Windows y 59 en Ubuntu. Sigue pendiente evaluar la legibilidad física.

* Coinciden 8 de 48 ventanas completas por sistema. En 9 la diferencia queda dentro del indicador de zoom. En las 48 coincide la región medida del visor. Coinciden también los planos sRGB y de pantalla de la carta.
* En Muestras se registran 17 diferencias frente a la beta por tamaño. Se utilizaron el mismo panel de entrada y la espera de fin del aviso en ambas interfaces. El recuento de píxeles diferentes en cada una de las cinco vistas de Muestras se mantiene respecto al [ensayo anterior](../lecturas_lab/RESULTADO.md). El diagnóstico de las lecturas obsoletas de la beta sigue disponible en ese ensayo.
* Se ejecutaron los dos escritorios de Rust con el mismo directorio por pareja y en los dos órdenes. Se guardaron 48 pares por orden y sistema, incluidas las alturas compactas y una captura adicional del ensayo. En Windows fueron idénticos 40 y 38. En Ubuntu, 41 y 40. En la tira de la primera foto a 1.800 × 1.020 cambian 1.838 píxeles entre la primera y la segunda ejecución. Al comparar la primera ejecución con la primera del otro orden hay cero píxeles distintos. Ocurre lo mismo entre las segundas. El efecto depende del orden de apertura y se mantiene pendiente de diagnóstico. También quedan diferencias en la barra inferior.
* La beta llegó a finalizar con error en una prueba de cambio rápido de carpeta. En Ubuntu Qt informó de la destrucción de un hilo aún en ejecución. En Windows se obtuvo 3221226505. Se repitió la medición aislando el temporizador y después con la carga activa. La evidencia final incluye dos ejecuciones con carga activa y el mismo control de vida de los hilos que usa el comparador de ventanas. Este control solo afecta a la prueba de Python.

La consola conserva su huella anterior. De los controles directos de ese mismo binario se mantienen 86 de 91 coincidencias en Windows y 87 en Ubuntu. Coinciden los 91 códigos de salida y stderr en cada sistema. No se cuentan esos ensayos históricos como ejecuciones nuevas. En esta revisión se repitieron 40 controles de consola por plataforma, ocho casos del editor con cuatro ficheros iguales byte a byte en cada uno y seis recorridos de sesión. Pasaron Clippy y las 125 pruebas de escritorio de Windows y 126 de Ubuntu, incluidas las dos que requieren el NEF y el perfil ProPhoto.

En las distribuciones solo cambió el ejecutable de escritorio entre los 695 archivos de Windows y 221 de Ubuntu. El ZIP, el instalador extraído, el TAR.GZ y el DEB superaron la prueba de contenido. En Ubuntu se realizaron dos ciclos de instalación, reinstalación y retirada con dpkg aislado y una prueba de ejecución desde otra cuenta. Se conservan los cuatro productos del editor y la discrepancia de Ctrl+R en X11. La instalación completa en Windows y la prueba física de pantallas siguen pendientes. Las galerías de calibración y ventanas compactas son las de la revisión anterior. El comparador general incluye las 96 parejas nuevas. El escritorio usa el adaptador nativo Qt 6 en C++. Las pruebas usan Python y la aplicación autónoma funciona sin delegar en él.

## Comprobación reproducible

Ejecutar desde la raíz con el entorno del proyecto, sin `-O`. Los [datos de prueba](results) y sus [huellas](SHA256SUMS) permiten comprobar el resultado sin abrir sesiones personales. Para verificar también los paquetes, colocar los siete archivos de [paquetes.sha256](paquetes.sha256) en `rust/target/tira-9x727q12/`.

```text
python rust/tira/comprobar.py
python rust/tira/comprobar.py --packages
python rust/tira/comprobar.py --strict
```

Se esperan los códigos 0, 0 y 1, respectivamente. Las comprobaciones de integridad se distinguen de la equivalencia estricta. Rust Anything conserva los contratos y el inventario de funciones. Siguiendo Craft Anything, se reprodujo cada fallo en la versión anterior, se definieron controles independientes de la lista, la posición y los píxeles y se repitieron los recorridos en el candidato.

### Ejecución con las aplicaciones

Preparar el [entorno nativo](../monitor/REPRODUCIR.md), el SDK de Qt y las [dependencias](../color_nef/RESULTADO.md#comprobación-reproducible). Utilizar una carpeta privada por ejecución, `QT_QPA_PLATFORM=offscreen`, `QT_SCALE_FACTOR=1`, `PROBRAW_NATIVE_ONLY=1`, `ICC_DETERMINISTIC=1` y `C2PA_TIMESTAMP_URL=http://127.0.0.1:1/stamp`. Las variables `PROBRAW_NATIVE_CLI` y `PROBRAW_NATIVE_GUI` deben apuntar a los ejecutables que se evalúan. La prueba ampliada usa el NEF indicado en [probar.py](probar.py), SHA-256 `6fcf5d4079368f7a2ac1c4c9b7638b524bcfe83c8209a2a91d3afed5d12e8cc7`. Los nombres en mayúscula de los comandos se sustituyen por rutas o valores locales.

```text
python rust/build_local.py --standalone --cli-source CLI_ANTERIOR --cli-sha256 HUELLA_CLI
cargo test --locked --offline --release --features standalone --manifest-path rust/desktop/Cargo.toml -- --include-ignored
cargo clippy --locked --offline --release --features standalone --manifest-path rust/desktop/Cargo.toml --all-targets -- -D warnings
python rust/manual_nativo/paquete.py COMPILACION PRUEBA/distribucion
python rust/distribucion/probar.py PRUEBA/distribucion PRUEBA/extraer
```

En Linux añadir `--bundle-qt` a la primera orden. Para recompilar también la consola se omiten las dos opciones de reutilización. En esta prueba se usaron las huellas de `probraw` de la [distribución anterior](../manual_nativo/RESULTADO.md). Para Ubuntu se siguió el mismo procedimiento de instalación y cuenta sin privilegios con el DEB nuevo.

En la comparación anterior usar la consola y escritorio anteriores y el [ZIP de fuentes de la fase previa](../target/probraw-0.4.4-rust-fuentes-manual-99iobxqb.zip) como FUENTES_ANTERIORES. Compilar las sondas por orden porque comparten un directorio de destino. Cambiar ambas variables de ejecutables al candidato antes de la segunda compilación.

```text
python rust/tira/probar.py PRUEBA/referencia python
python rust/tira/probar.py PRUEBA/referencia2 python
python rust/tira/compilar.py FUENTES_ANTERIORES
python rust/tira/probar.py PRUEBA/oldanchor rust
python rust/tira/compilar.py
python rust/tira/probar.py PRUEBA/simple rust
python rust/tira/probar.py PRUEBA/larga rust --stress
python rust/tira/probar.py PRUEBA/larga2 rust --stress
python rust/tira/diseno.py GUI_ANTERIOR --sizes 1800x1020 1440x900 1366x768 1280x700
python rust/tira/diseno.py GUI_ANTERIOR --reverse --sizes 1800x1020 1440x900 1366x768 1280x700
python rust/tira/orden.py PRUEBA/pares COMUN INVERSA
```

COMUN e INVERSA son los directorios impresos en las dos ejecuciones de `diseno.py`. Cada ejecución de `probar.py` deja un `prueba.json` con nombres y colores de control. Copiarlo con el nombre de la ejecución para compararlo con los datos publicados. Los tiempos y el orden de enumeración sin clasificar dependen del equipo.

Para los 96 pares, usar los directorios impresos por `ventana.py` y `visual.py` como VENTANAS y MUESTRAS. En Ubuntu sustituir las alturas de 890 por 858 y SISTEMA por `linux`. En Windows usar `windows`. La sonda de zoom abre el mismo panel que la beta. El comparador de Muestras termina con código 1 tras registrar las 68 discrepancias por sistema. Se invoca sin `--collect`, opción exclusiva del comparador básico de geometría.

```text
python rust/altura/ventana.py --sizes 1800x1020 1440x900 1366x768 1280x700
python rust/muestras_panel/sonda_zoom.py
python rust/lecturas_lab/visual.py --sizes 1800x1020 1440x900 1366x890 1280x890
python rust/altura/recoger.py VENTANAS MUESTRAS PRUEBA/SISTEMA
python rust/muestras_panel/zoom.py MUESTRAS PRUEBA/SISTEMA
python rust/barra/zonas.py PRUEBA SISTEMA
```

Los restantes grupos y condiciones de cierre figuran en [cobertura funcional](../estado/cobertura.html) y [continuación](../HANDOFF.md). Esta entrega no certifica la equivalencia funcional y visual completa.
