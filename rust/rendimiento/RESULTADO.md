# Rendimiento, lotes e interfaz de ProbRAW

16 de diciembre de 2026 · Windows x64 y Ubuntu 22.04 amd64 en WSL2 · **Pendiente de revisión**

[Aplicaciones y fuentes](../README.md) · [Comparador de 362 pares](../target/rendimiento-z6dg4o6g/ProbRAW-comparacion.html) · [56 capturas compactas](../target/rendimiento-z6dg4o6g/ProbRAW-compacto.html) · [Huellas de distribución](paquetes.sha256) · [Continuación](../HANDOFF.md)

La validación de macOS queda aplazada por decisión del usuario. Se mantiene su soporte en el código. Las cifras se limitan a Windows y Ubuntu en WSL2. Se conserva la beta Python como referencia temporal. No se han aceptado las diferencias ni se ha sustituido ninguna instalación del usuario.

## Defecto reproducido y criterio de revisión

Al pedir un perfil conservador, la [fórmula original](../../src/probraw/performance.py) aplica un techo de seis hilos si el usuario no ha indicado un valor. El texto de ayuda de [tune-performance](../../src/probraw/cli.py) presenta el modo como una recomendación. El [contrato de rendimiento](../../docs/PERFORMANCE.es.md) pide respetar el entorno del usuario y limitar los trabajos según los recursos.

El arranque de la beta rellenaba el entorno con los valores automáticos. Al calcular otro perfil, la aplicación volvía a leer esos valores como si el usuario los hubiera solicitado. El [Rust anterior](../muestras_panel/RESULTADO.md) reproducía el fallo. En las dos máquinas los tres modos guardaban el mismo presupuesto. También se observó el efecto inverso al recalcular con un perfil conservador ya instalado.

| Perfil solicitado al guardar sin ajustes previos | Windows, beta y Rust anterior | Windows, Rust actual | Ubuntu, beta y Rust anterior | Ubuntu, Rust actual |
| --- | ---: | ---: | ---: | ---: |
| Conservador | 12 | 6 | 8 | 6 |
| Equilibrado | 12 | 12 | 8 | 8 |
| Agresivo | 12 | 12 | 8 | 8 |

Los equipos de prueba tienen 32 CPU lógicas disponibles. En Windows la detección histórica devuelve memoria desconocida y en Ubuntu el límite de memoria es determinante. La coincidencia de los presupuestos equilibrado y agresivo es correcta en estos dos entornos. La prueba sintética de 32 CPU y 96 GiB distingue 12 de 16.

### Qué cambia en Rust

- El [cálculo de la aplicación](../app/src/performance.rs) mantiene independientes los valores recibidos, la política activa y la recomendación. Consultar `--mode` no modifica el perfil en uso. Con `--path` o `--write-system` se guarda el perfil recomendado para su utilización posterior. El archivo generado y el informe de escritura se verifican por separado.
- La consola y la cola gráfica utilizan el mismo límite de procesos. La configuración desactivada queda fuera del cálculo. El modo de entorno explícito reemplaza la selección de archivo. Un perfil dañado, incompatible o de otra máquina se ignora completo y se recalcula localmente. Su contenido queda intacto.
- Los valores manuales válidos prevalecen salvo el forzado explícito de la política instalada. Un techo inferior fijado por el administrador se conserva. Si aumenta el presupuesto por trabajo, el límite automático puede bajar. Los valores numéricos admiten dígitos decimales Unicode y separadores válidos. Las cantidades de hilos fuera del rango de enteros de 32 bits se consideran inválidas para las bibliotecas nativas.
- El arranque configura OpenMP y BLAS antes de abrir las bibliotecas y los comandos de cartas configuran OpenCV. El cambio es local al proceso. La [cola de escritorio](../desktop/src/delivery.rs) identifica los revelados de lote ante la consola. El [lanzador](../desktop/src/editor.rs) elimina cualquier marca heredada antes de preparar cada orden.

Se propone conservar estos cambios. El control estricto sigue abierto hasta la revisión de las diferencias. El método aplicado combina el inventario de obligaciones y la comparación directa de Rust Anything con el seguimiento de cada recorrido desde la intención del usuario hasta el archivo y su verificación. Se conserva la regla sobre fallos de la beta recogida en [RULES.md](../RULES.md).

## Resultados de la consola

| Prueba | Windows | Ubuntu |
| --- | ---: | ---: |
| Pruebas unitarias de la consola | 46/46 | 45/45 |
| Pruebas unitarias del escritorio | 123/123 | 124/124 |
| Ejecución autónoma, 20 éxitos y 20 errores esperados | 40/40 | 40/40 |
| Comparación directa de la consola con la beta | 86/91 | 87/91 |
| Códigos de salida y salida de error iguales en esa serie | 91/91 | 91/91 |
| Comparación directa de rendimiento con la beta | 15/39 | 2/39 |
| Comprobaciones de rendimiento con entradas controladas | 39/39 | 39/39 |
| Medición directa en bibliotecas nativas | 10/10 | 10/10 |

Los conjuntos se solapan. Los resultados se presentan por prueba y no se suman para estimar un porcentaje de migración.

En los 39 casos se ejecutan la beta, la entrega anterior de Rust y el ejecutable nuevo. Se conservan las huellas de la salida, los errores y los archivos para cada ejecución. El control usa la fórmula de Python antes de que el arranque rellene el entorno. Valida el equipo con una lectura independiente, acota la memoria disponible y la fecha en su intervalo de observación y verifica los bytes de salida con esa misma instantánea. Los 39 casos incluyen 36 operaciones correctas y tres errores de escritura previstos. Se comprobaron 23 archivos de salida en el conjunto. El control histórico de 23 casos mantiene siete diferencias en cada plataforma.

En los dos sistemas cambian 17 casos de política o tratamiento de errores respecto de la beta. Los demás desacuerdos directos afectan a ejecuciones que toman fechas o lecturas de memoria separadas. En cinco casos Rust anterior devolvía el código 125. Son los dígitos Unicode, la versión no numérica, la raíz JSON de tipo lista, un campo de hilos inválido y la presencia de `PYTHON_CPU_COUNT`. Los cinco se resuelven en Rust. La beta terminaba con código 1 ante una versión no numérica o una lista en la raíz. Se conserva el fallo observado en sus registros.

- Las [diferencias en Windows](results/windows/diferencias.json) corresponden a los datos de instalación de C2PA, al orden de parámetros de un manifiesto firmado, al perfil conservador, a la fecha de escritura y a la fecha de creación de CGATS. El orden también varió entre dos ejecuciones de Python.
- Las [diferencias en Ubuntu](results/linux/diferencias.json) afectan a C2PA, al perfil conservador, al archivo de configuración y a CGATS. En los dos informes de rendimiento cambia además la memoria disponible.
- Véanse las pruebas de rendimiento de [Windows](results/windows/ensayo.json) y [Ubuntu](results/linux/ensayo.json), las comparaciones directas de [Windows](results/windows/actual.json) y [Ubuntu](results/linux/actual.json) y las mediciones de bibliotecas de [Windows](results/windows/medidas.json) y [Ubuntu](results/linux/medidas.json).

## De la configuración al TIFF

Se guardaron, leyeron y recalcularon perfiles en procesos distintos. Cada ejecución reveló seis copias de la misma rampa de prueba y verificó sus archivos Proof con la clave pública efímera. El informe firmado permite comprobar el presupuesto de compresión de cada TIFF. En las 36 salidas de cada sistema hay una única huella para el TIFF final y una única para el lineal, además de 36 informes firmados individualmente.

| Configuración | Límite automático de trabajos en Windows y Ubuntu | Hilos de compresión por TIFF en Windows y Ubuntu |
| --- | --- | --- |
| Conservador guardado | 5 y 5 | 6 y 6 |
| 16 hilos nativos por trabajo | 2 y 2 | 16 y 16 |
| Perfil conservador forzado | 5 y 5 | 6 y 6 |
| Archivo desactivado o perfil equilibrado | 2 y 4 | 16 y 8 |
| Vuelta al perfil conservador | 5 y 5 | 6 y 6 |

El perfil conservador fija 6 hilos en OpenCV para cartas, 6 en OpenMP y 4 en OpenBLAS. Se probaron ajustes explícitos de las bibliotecas. Para separar el revelado individual del de cola se eligieron cinco hilos individuales y tres por trabajo. Se observaron tres hilos OpenMP en cada uno de los ocho DNG de la cola. La prueba usa una copia instrumentada del controlador Qt y compara el ejecutable distribuido con una copia instrumentada de la consola. Se verificaron las firmas y coincidieron los píxeles, los ICC y los TIFF en las dos ejecuciones. Las sondas se construyen en directorios independientes y quedan fuera de los paquetes.

Los 24 lotes adicionales por sistema incluyen entradas dañadas y límites de memoria. Los 128 TIFF, 64 finales y 64 lineales, coinciden con Python y se verifican 64 firmas. Los expedientes completos con relojes independientes coinciden en 0 de 24 lotes en Windows y en 2 de 24 en Ubuntu. Al proporcionar a Python las mismas marcas de tiempo que a Rust se obtiene igualdad completa en los 24 por plataforma. Se guardan las tres salidas.

| Sistema | Cambio de perfil | Cola gráfica | Comparación de lotes |
| --- | --- | --- | --- |
| Windows | [36 TIFF](results/windows/lote.json) | [8 DNG](results/windows/cola.json) | [24 lotes](results/windows/lotes.json) |
| Ubuntu | [36 TIFF](results/linux/lote.json) | [8 DNG](results/linux/cola.json) | [24 lotes](results/linux/lotes.json) |

## Interfaz y distribución

En cada sistema coinciden 11 de 48 ventanas completas de las tres pestañas a la misma escala. En otras 15 solo cambia el porcentaje de zoom. Se validaron las 33 medidas de tamaño real en TIFF y DNG, el ajuste de las ventanas compactas y la salida de las 13 superposiciones de cartas. En los ocho recorridos de selección por sistema coinciden 26 TIFF, 22 informes, 60 imágenes internas y 59 de 60 vistas. La comparación visual completa sigue abierta.

En Muestras, las ocho geometrías y acciones por plataforma se conservan respecto de la entrega anterior. Las 16 capturas completas por sistema incluyen rutas temporales distintas en la barra y el editor derecho. Coinciden dos capturas completas en Windows y ninguna en Ubuntu. Se conservan las filas afectadas y el recuento de píxeles en [Windows](results/windows/panel_delta.json) y [Ubuntu](results/linux/panel_delta.json). El panel izquierdo tiene cero píxeles distintos en los 32 casos.

El NEF de 8288 × 5520 mantiene igualdad en RGB de cámara y ProPhoto lineal con LibRaw 0.22.2. Los TIFF con Proof antes y después de ampliar coinciden. Las firmas C2PA se verifican pero sus archivos no son idénticos. Quedan por ampliar las cámaras, formatos, balances, calibraciones y la verificación independiente del color de AMaZE. También requieren revisión las diferencias del visor, la legibilidad y el desplazamiento de los controles y la espera de la vista 1:1.

La distribución Windows se ensayó extraída del ZIP. El instalador Inno se generó y se verificó su estructura. Queda pendiente el ciclo completo de instalación en Windows. En Ubuntu se probaron TAR.GZ y DEB, incluidas dos secuencias de instalación en raíces aisladas. No se modificó el gestor de paquetes del anfitrión. La disponibilidad de AMaZE en Windows y su ausencia en Ubuntu reproducen la configuración de cada referencia. Los ejecutables funcionan sin intérprete Python en los recorridos verificados y conservan dependencias nativas, incluido el adaptador Qt en C++.

Durante la verificación se descartó una lectura del ejecutable de Ubuntu realizada durante la extracción del DEB. Se identificó como el prefijo de 17.554.432 bytes del archivo de 23.014.480. Se repitieron las mediciones y se comprobó la huella completa frente al inventario antes y después. El registro distribuido contiene la repetición válida.

## Comprobación reproducible

Desde la raíz de las fuentes, con Python 3.12 sin optimizaciones y Pillow, ejecutar las siguientes órdenes. Para comprobar los paquetes disponer los seis archivos de [paquetes.sha256](paquetes.sha256) en `rust/target/rendimiento-z6dg4o6g`. Las cinco primeras órdenes comprueban las unidades, el estado histórico, las evidencias y la distribución. El control estricto devuelve 1 mientras queden diferencias. La comprobación del inventario de Rust Anything conserva los 1306 identificadores de referencia.

```text
python rust/verify_units.py --sources
python rust/estado/generar.py --check
python rust/rendimiento/comprobar.py
python rust/rendimiento/comprobar.py --packages
rust-anything obligations . --evidence --json
python rust/rendimiento/comprobar.py --strict
```

Para repetir las mediciones se requieren el [entorno nativo](../monitor/REPRODUCIR.md), los [paquetes](../distribucion/REPRODUCIR.md) y las [dependencias de los lotes](../paralelismo/RESULTADO.md). Utilizar una carpeta privada vacía. CLI y ANTERIOR son las rutas absolutas a las consolas completamente extraídas de esta entrega y de la de Muestras. Definir PROBRAW_NATIVE_CLI y PROBRAW_NATIVE_GUI para los ejecutables correspondientes, QT_QPA_PLATFORM=offscreen, PROBRAW_NATIVE_ONLY=1, PYTHONPATH=src, ICC_DETERMINISTIC=1 y C2PA_TIMESTAMP_URL=http://127.0.0.1:1/stamp. Conservar los controles de prueba fuera de la distribución.

```text
python rust/build_local.py --standalone --nef
python rust/rendimiento/ensayo.py CLI ANTERIOR PRIVADO/ensayo.json
python rust/rendimiento/sonda.py CLI PRIVADO/medidas.json
python rust/rendimiento/cola.py CLI PRIVADO/cola.json
python rust/rendimiento/lote.py CLI PRIVADO/lote.json
python rust/paralelismo/probar.py CLI PRIVADO/lotes
python rust/fixtures/performance_bytecheck.py --binary CLI
python rust/rendimiento/panel.py PANEL_ANTERIOR PANEL_ACTUAL PRIVADO/panel_delta.json
```

En Ubuntu añadir `--bundle-qt` a la compilación. En Windows se utilizó `--python-dependencies DIRECTORIO` para la prueba de 24 lotes. El comparador de 23 casos y la comparación de lotes con reloj real devuelven 1 al detectar diferencias. Esperar a que se completen todas las extracciones antes de medir. Los recorridos y las vistas se regeneran siguiendo los ensayos de [Muestras](../muestras_panel/RESULTADO.md#comprobación-reproducible) y [color y navegación](../color_nef/RESULTADO.md). La orden `python rust/rendimiento/galeria.py PRIVADO` reconstruye el comparador y las capturas compactas desde esos registros y sus imágenes privadas. Las claves, el NEF original y los entornos de prueba quedan fuera del archivo de fuentes.
