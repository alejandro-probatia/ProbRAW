# ProbRAW 0.4.4 · Ampliación y desplazamiento del visor

**16 de diciembre de 2026. Migración en validación.** En Windows x64 y Ubuntu 22.04 amd64 en WSL2 coinciden las 88 parejas de imágenes del visor y los 80 estados de interacción. Antes de corregirlo, en cada sistema coincidían 7 de 44 imágenes y ninguno de los 40 estados completos. Arrastrar con Espacio llegaba a marcar una región de medida.

[Paquetes y fuentes](../README.md) · [Comparador sin conexión](../target/aumento-qr4nws2w/ProbRAW-aumento.html) · [Huellas](paquetes.sha256) · [Revisión anterior](../reinicio/RESULTADO.md) · [Pendientes](../HANDOFF.md)

## Resultados de la compilación

| Prueba | Windows | Ubuntu |
| --- | ---: | ---: |
| Pruebas del escritorio Rust | 88/88 | 89/89 |
| Consola, incluidos 20 errores esperados | 40/40 | 40/40 |
| Estados de interacción con el visor | 40/40 | 40/40 |
| Píxeles de los paneles del visor, pares idénticos | 44/44 | 44/44 |
| Vistas del escritorio en tres tamaños | 36/36 | 36/36 |
| Reapertura, tres pestañas en diez escenarios | 30/30 | 30/30 |
| Archivos de preferencias INI idénticos en bytes | 10/10 | 10/10 |
| Vistas generales y Ctrl+R en X11 privado | Sin X11 | 46/46 |
| Ventanas completas del visor con duración real, X11 | Sin X11 | 1/11 |
| Selección, carpeta y cola en dos órdenes | 28/28 | 28/28 |
| TIFF nuevos del lote mixto idénticos en bytes | 4/4 | 4/4 |
| Informes del panel de lote idénticos | 2/2 | 2/2 |

El comparador incluye **311 de 333 pares directos con RGB idéntico** y **56 de 56 controles idénticos** al reproducir los tiempos del lote. En conjunto son 367 de 389. En las 22 ventanas que difieren, las diferencias se limitan a la duración del último ajuste. Se conservan las ventanas completas, sin excluir los píxeles de los tiempos ni aplicar un umbral de color. La aceptación exige revisar los resultados directos.

### Cómo se midió el visor

Se siguió el [método de trabajo de Craft Anything adaptado al proyecto](../functional/INFORME.md) con una línea base, cambios en producción y repetición de las pruebas. [Los gestos](gestos.py) se envían a dos procesos Qt 6.11.0 con perfiles temporales. Se utiliza un patrón de 707 × 503 píxeles para detectar el desplazamiento de una sola fila. La [referencia](referencia.py) y la [sonda de la compilación Rust](prueba.inc) inyectan ese patrón directamente en el visor. Se comparan el zoom indicado, el cursor, el estado de selección y texto, el tamaño, el rectángulo y los píxeles de cada panel. Las coordenadas se registran en millonésimas de píxel. Las capturas se comparan sin redimensionar. Las cuatro vistas dobles aportan ocho pares por sistema.

| Sistema | Antes | Después |
| --- | --- | --- |
| Windows | [Medición inicial](results/windows/anterior.json) | [Cuarenta pasos](results/windows/zoom.json) |
| Ubuntu | [Medición inicial](results/linux/anterior.json) | [Cuarenta pasos](results/linux/zoom.json) |

La [geometría en Rust](../desktop/src/viewport.rs) aplica el aumento relativo al encaje de cada panel. El intervalo es de 0,05 a 64 veces el encaje. Los botones y los atajos cambian por un factor de 1,25 y la rueda por 1,15. El [adaptador de Qt](../desktop/src/viewport.inc) conserva el centro en coordenadas de la imagen al girar y ampliar. Cada panel A/B conserva su desplazamiento. La cuadrícula comienza en ocho píxeles de pantalla por píxel de origen y cambia su opacidad al alcanzar dieciséis. La barra espaciadora suspende la selección al arrastrar y permite escribir un espacio en un campo de texto.

Se corrigieron dos supuestos del autodiagnóstico de escritorio. Los paneles A/B pueden tener anchos distintos y por ello comparten el factor relativo. Además, el resultado binario de multiplicar el encaje de 318/720 por su inverso queda una unidad de precisión por debajo de uno. Se comprueba exactamente la misma operación de la referencia y el texto del porcentaje. Las pruebas externas conservan la comparación directa de los píxeles.

### Prueba con la aplicación distribuida

La [prueba X11](pantalla.py) abre el ejecutable extraído del DEB en un servidor Xvfb privado a escala 1 y 96 ppp, con una copia de la [carta TIFF sintética](../../testdata/charts/synthetic_colorchecker.tiff). En el proceso Rust se comprueba la ruta del ejecutable y la ausencia de Python y PySide en los módulos cargados. Se recorre la tira de miniaturas, se cambia el zoom con teclado y rueda, se desplaza la foto con y sin Espacio, se pulsa 1:1, se reduce la vista, se alcanza la cuadrícula, se abre A/B, se gira la rueda en el panel izquierdo y se vuelve al visor único.

La [prueba inicial](results/linux/pantalla_anterior.json) detectó diferencias en la propia carta al ampliar. Durante la interacción, el [trabajador Rust](../desktop/src/editor/tone_histogram.rs) remuestrea en coma flotante por área para producir la vista rápida de 560 píxeles de lado mayor cuando procede. Se mantiene la imagen de origen. Se verifican la huella RGB de la vista de 560 × 373, la vuelta a 720 × 480, la cancelación de resultados anteriores y el retorno a la fuente al activar MTF. El [registro del ejecutable entregado](results/linux/pantalla.json) muestra coincidencia en la ventana inicial y diferencias en las diez siguientes. Todos los píxeles distintos están entre x = 1378 y 1392 e y = 885 y 894, dentro de las cifras de los milisegundos.

### Sesiones, exportación y comprobación estricta

Los [diez escenarios de reinicio](../reinicio/RESULTADO.md) se repitieron con la nueva compilación en [Windows](results/windows/inicio.json) y [Ubuntu](results/linux/inicio.json). Las tres pestañas, las preferencias y las miniaturas coinciden. En ocho sesiones cambia únicamente `metadata.updated_at`. La repetición con hora común da el mismo archivo en las ocho.

Se conservan los ensayos con TIFF activo y DNG activo en [Windows](results/windows/normal.json), en [orden inverso](results/windows/reves.json), en [Ubuntu](results/linux/normal.json) y en [orden inverso de Ubuntu](results/linux/reves.json). Se verifican los originales, el TIFF preexistente, los perfiles ICC, la cola y la huella de cada TIFF creado. Ocho documentos Proof y cuatro archivos auxiliares de revelado difieren en fechas, huellas del contenido fechado o firmas. Al repetir el lote con las mismas horas coinciden los doce. Las pruebas de firma utilizan credenciales temporales y un servicio de sellado local.

El diagnóstico C2PA conserva las diferencias de `module_path` y `native_libraries` en la salida y el archivo, con el mismo código de salida. AMaZE da código 0 en Windows y `missing_gpl3` con código 2 en Ubuntu, igual que la referencia de cada entorno. Rust Anything sigue señalando [1.288 entradas en Windows](results/windows/obligaciones.json) y [1.289 en Ubuntu](results/linux/obligaciones.json). El [análisis del inventario](../HANDOFF.md) incluye recursos de idiomas y herramientas de mantenimiento. No se han introducido exenciones ni se han aceptado diferencias.

El [paquete Windows](results/windows/packages.json) contiene 678 archivos. Se ha comprobado el ZIP y la integridad del instalador Inno Setup sin ejecutarlo en el equipo de trabajo. Los [paquetes de Ubuntu](results/linux/packages.json) contienen 208 archivos. Se han cotejado 223 archivos y enlaces en [dos ciclos](results/linux/deb1/result.json) de [instalación y retirada](results/linux/deb2/result.json) con dpkg aislado. La interfaz utiliza Rust y un adaptador gráfico C++ de Qt 6. La consola y el escritorio empaquetados se han probado sin intérprete Python. Python se mantiene como referencia temporal y como herramienta de ensayo.

La revisión no cubre todavía macOS nativo, el escritorio físico Linux, los monitores reales ni la instalación de Windows. Quedan pendientes otras cámaras y recorridos con RAW grandes, además de la revisión de las diferencias anteriores. Los resultados de la [matriz funcional](../migration/matriz.html) corresponden a sus propias compilaciones.

## Comprobación reproducible

Desde la raíz de la copia de fuentes y con Python sin optimización, ejecutar los comandos siguientes. Para `--packages` se necesitan los cinco archivos del [manifiesto](paquetes.sha256) en `rust/target/aumento-qr4nws2w`. Esta opción vuelve a comparar los píxeles de los PNG integrados en el HTML y coteja los paquetes. La opción estricta devuelve código 1 por las diferencias y la cobertura pendiente.

```text
python rust/aumento/comprobar.py
python rust/aumento/comprobar.py --packages
python rust/aumento/comprobar.py --strict
rust-anything obligations . --check --json
```

Para generar nuevas mediciones, preparar los entornos de [compilación y ejecución](../monitor/REPRODUCIR.md). En Ubuntu se añade `--bundle-qt` a la compilación autónoma. Los ensayos con sonda compilan ejecutables independientes del distribuido.

```text
python rust/build_local.py --standalone
cargo test --manifest-path rust/desktop/Cargo.toml --release --locked --offline --features standalone -- --include-ignored
python rust/aumento/compilar.py
python rust/reinicio/compilar.py
python rust/explorador/compilar.py
```

Usar carpetas privadas nuevas, con `PROBRAW_NATIVE_CLI` y `PROBRAW_NATIVE_GUI` apuntando a los ejecutables por ruta absoluta. Definir `QT_QPA_PLATFORM=offscreen`, `PYTHONPATH` con la ruta de `src`, `PROBRAW_NATIVE_ONLY=1`, `ICC_DETERMINISTIC=1` y `PROBRAW_QA_VISOR=1`. Retirar las rutas de compilación de Qt al usar PySide6 en Linux. Para la prueba X11, usar la ruta absoluta de `probraw-ui` extraído del DEB. La prueba crea su propio servidor privado. Los comandos que detectan diferencias escriben los registros antes de devolver 1.

```text
python rust/aumento/gestos.py PRIVADO/final
python rust/aumento/pantalla.py APLICACION/probraw-ui PRIVADO/pantalla
python rust/reinicio/inicio.py PRIVADO/inicio
python rust/carpetas/recorrido.py PRIVADO/normal
python rust/carpetas/recorrido.py PRIVADO/reves --inversa
python rust/distribucion/diagnostico.py APLICACION PRIVADO/diagnostico.json
```

El [comparador](comparar.py) utiliza las capturas originales de esta revisión, con los directorios de Windows en la raíz y los de Ubuntu en `ubuntu/`. Los registros comprueban los SHA-256 de los PNG. Una nueva ejecución genera sus propios tiempos y huellas. Con los paquetes entregados basta `--packages` para examinar las parejas originales sin recrear esos tiempos.
