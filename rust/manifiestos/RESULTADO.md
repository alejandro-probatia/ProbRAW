# ProbRAW · Lotes simultáneos y recuperación de firmas

16 de diciembre de 2026 · Windows x64 y Ubuntu 22.04 amd64 en WSL2. Se aplaza la validación de macOS y se mantiene el soporte previsto.

[Paquetes y fuentes](../README.md) · [Comparar las tres pestañas](../target/manifiestos-w0qja91g/ProbRAW-comparacion.html) · [Huellas](paquetes.sha256) · [Comprobador](comprobar.py) · [Pruebas anteriores](../reservas/RESULTADO.md)

## Resultado para quien exporta

Al ejecutar tres veces `batch-develop` en una misma carpeta, la beta y la consola Rust anterior terminaban correctamente pero solo dejaban el último informe. El [manual](../../docs/MANUAL_USUARIO.es.md#la-imagen-ya-tenía-un-tiff-exportado) indica que las salidas existentes deben conservarse. En la versión actual, cada lote que termina correctamente conserva su informe. En las 42 ejecuciones del ensayo se verificaron las firmas con Rust y Python y se cotejaron los bytes de los 42 TIFF finales y sus 42 auditorías con revelados individuales de la beta.

| Tras tres lotes en una carpeta inicialmente vacía | Contenido |
| --- | --- |
| `batch_manifest.json` | Informe del último lote publicado |
| `batch_manifest_v002.json` | Primer informe, conservado al publicar el segundo lote |
| `batch_manifest_v003.json` | Segundo informe, conservado al publicar el tercer lote |

El sufijo indica el orden de archivo. Para asociar una foto a un informe hay que consultar sus entradas y huellas. La [consola](../app/src/batch.rs) mantiene la ruta habitual para las aplicaciones que consultan el último resultado. El [archivado](../app/src/batch/history.rs) conserva los bytes de un manifiesto reconocido. Se saltan archivos, directorios y enlaces ocupados, incluso enlaces sin destino. Si el manifiesto principal es ajeno, ilegible o tiene un formato desconocido, la consola devuelve 2 y lo deja intacto. El ensayo de este último supuesto utilizó un documento ajeno.

Estas diferencias con la beta quedan pendientes de revisión. También queda pendiente la revisión de los cambios en nombres y salidas parciales de [la entrega anterior](../reservas/RESULTADO.md).

## Siete escenarios de tres procesos por sistema

Cada celda indica **procesos con salida 0 / informes conservados** tras terminar los tres. En las columnas históricas un mismo archivo final puede aparecer en varias respuestas. Las cifras describen las ejecuciones guardadas. El orden de llegada y los conflictos pueden variar al repetirlas.

| Escenario | Beta Windows | Rust anterior Windows | Rust actual Windows | Beta Ubuntu | Rust anterior Ubuntu | Rust actual Ubuntu |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Tres ejecuciones consecutivas | 3 / 1 | 3 / 1 | 3 / 3 | 3 / 1 | 3 / 1 | 3 / 3 |
| Misma carpeta, nombres distintos | 2 / 1 | 1 / 1 | 3 / 3 | 3 / 1 | 1 / 1 | 3 / 3 |
| Misma carpeta, mismo nombre | 3 / 1 | 1 / 1 | 3 / 3 | 3 / 1 | 1 / 1 | 3 / 3 |
| Mismo DNG, destinos distintos | 3 / 3 | 1 / 1 | 3 / 3 | 3 / 3 | 1 / 1 | 3 / 3 |
| Mismo DNG y mismo destino | 3 / 1 | 1 / 1 | 3 / 3 | 3 / 1 | 1 / 1 | 3 / 3 |
| Primera identidad de firma compartida | 3 / 3 | 3 / 3 | 3 / 3 | 3 / 3 | 1 / 1 | 3 / 3 |
| Versiones 2 a 4 ocupadas, ejecución consecutiva | 3 / 1 | 3 / 1 | 3 / 3 | 3 / 1 | 3 / 1 | 3 / 3 |
| **Total** | **20 / 11** | **13 / 9** | **21 / 21** | **21 / 11** | **11 / 7** | **21 / 21** |

- **Historial del DNG.** En Windows la beta registró solo una de las tres nuevas exportaciones a carpetas distintas. En Ubuntu se repitió tres veces el mismo nombre al compartir destino. En los dos escenarios de cada sistema, Rust conservó la entrada inicial, las tres rutas nuevas, la fecha de creación, las muestras de color y el análisis MTF.
- **Coordinación.** Los [bloqueos](../app/src/batch/locks.rs) se adquieren por carpeta en orden estable para evitar esperas circulares. Solo un proceso de consola a la vez puede preparar un lote que comparta entrada o salida. Se vuelve a leer el manifiesto después de esperar. Los trabajadores internos del lote siguen pudiendo ejecutarse en paralelo. La creación de la primera pareja de claves tiene su propia reserva breve.
- **Alcance.** Se probaron procesos locales de la misma sesión y la misma versión. Sigue pendiente comprobar la interacción con el escritorio u otros escritores, máquinas distintas, unidades de red y discos llenos. No se han medido los tiempos de espera en lotes grandes.

[Beta Windows](results/windows/python.json) · [Rust anterior Windows](results/windows/anterior.json) · [Rust actual Windows](results/windows/lotes.json) · [Beta Ubuntu](results/linux/python.json) · [Rust anterior Ubuntu](results/linux/anterior.json) · [Rust actual Ubuntu](results/linux/lotes.json)

## Interrupción de la firma

Se detuvo deliberadamente el proceso que esperaba una respuesta de una autoridad local de sellado de tiempo. En una compilación intermedia quedaron tres temporales por sistema. Se conservan los [resultados de Windows](results/windows/abandonados.json) y [Ubuntu](results/linux/abandonados.json). La versión actual utiliza [archivos temporales gestionados por el sistema operativo](../app/src/batch/pending.rs) durante esa espera. [C2PA](../c2pa-io/src/lib.rs) y [Proof](../proof-rs/src/port/export.rs) acceden al contenido por el archivo abierto. Se prepara la publicación por nombre al terminar los trabajadores. Esto requiere una copia adicional de los archivos de los lotes con C2PA.

En cada sistema se interrumpió la primera firma de un lote y la segunda de otro. El siguiente proceso pudo terminar en ambas ocasiones. El inventario quedó completo, sin temporales sobrantes y con la versión anterior intacta. En otro ensayo, dos lotes simultáneos firmaron dos fotos con dos solicitudes de sellado en total. Se verificó C2PA con el informe correspondiente, y Proof con ambas aplicaciones. Las pruebas usaron solo imágenes sintéticas e identidades temporales, sin contactar con una autoridad pública.

**Límite de la prueba.** Se comprobó la terminación forzada durante la espera de firma. Queda pendiente interrumpir la instalación final de los archivos y simular un corte de alimentación. Los resultados no acreditan una recuperación completa ante fallos de disco.

[Pruebas de interrupción en Windows](results/windows/corte.json) · [Pruebas de interrupción en Ubuntu](results/linux/corte.json)

## Equivalencia pendiente

| Comprobación independiente | Windows | Ubuntu |
| --- | ---: | ---: |
| Casos generales con idéntico código de salida y salida de error | 91/91 | 91/91 |
| Casos generales idénticos a la beta en todo lo comparado | 86/91 | 87/91 |
| Escenarios de conservación de archivos con el resultado previsto | 25/25 | 25/25 |
| Coincidencias directas completas dentro de esos 25 escenarios | 3/25 | 7/25 |
| Procesos individuales de revelado con ambos TIFF correctos | 48/48 | 48/48 |
| Archivos idénticos al repetir la beta con las fechas de firma de Rust | 19/19 | 26/26 |
| Ventanas completas idénticas en cuatro tamaños a escala 1 | 8/48 | 8/48 |

Las cifras de las distintas series no se suman como porcentaje de migración. La [consola de Windows](results/windows/actual.json) y la [de Ubuntu](results/linux/actual.json) difieren de Python en la identificación de la biblioteca C2PA, la consulta y escritura de la política de rendimiento y la fecha de CGATS. En Windows también difieren los metadatos firmados. En la serie independiente de reloj, tres lotes de Windows y dos de Ubuntu difieren en fecha, huella y firma. Se mantiene el [aviso de Matplotlib en Python para Windows](results/windows/reloj.json). El [control de Ubuntu](results/linux/reloj.json) permite comparar las firmas sin cambiar las fechas de las pruebas directas.

El [comparador de ventanas](../target/manifiestos-w0qja91g/ProbRAW-comparacion.html) permite revisar las 96 parejas. No se detectaron píxeles diferentes dentro del área medida del visor. El resto de la interfaz conserva diferencias, incluidas cinco de geometría en Ajustar y 17 valores de Muestras por tamaño. Respecto a la sesión de prueba anterior, en Windows el árbol de carpetas empezó 16 píxeles más arriba y el campo de salida de sesión se desplazó 4 píxeles hacia arriba. Ambos cambios se observaron en igual medida en la beta y Rust. Se conservan las mediciones [actuales](results/windows/visual.json) y [anteriores](../reservas/results/windows/visual.json).

Se superaron 54 pruebas unitarias de consola, Clippy, 40 casos de referencia, ocho conjuntos de cuatro archivos y seis sesiones por sistema. En Windows, [Rust Anything para Proof](results/windows/proof.json) superó los 20 controles, 775 casos grabados, 46 adicionales y otros 1.113 generados. Se verificaron 61 casos directos de consola y 12 exportaciones firmadas. La prueba aislada de rendimiento sigue fallando al interpretar el marcador de ruta. Los tiempos de esa prueba quedan sin validar.

Ubuntu superó dos ciclos de instalación, actualización y retirada en entornos aislados, además del ensayo con una segunda cuenta sin privilegios. El instalador de Windows se generó y se comprobaron su cabecera y su huella. Queda pendiente el ciclo de instalación y retirada en una máquina limpia. Se conserva la referencia Python y se mantiene abierta la validación de diseño y comportamiento.

## Comprobación reproducible

Desde la raíz del proyecto y con el entorno de pruebas, ejecutar los dos comandos.

```text
python rust/manifiestos/comprobar.py --packages
python rust/manifiestos/comprobar.py --strict
```

El primer comando verifica las pruebas guardadas y los paquetes locales. El segundo devuelve 1 mientras sigan abiertas las diferencias directas. Para repetir el ensayo en un directorio privado nuevo, usar la preparación de [los paquetes y la regresión](../reservas/RESULTADO.md#comprobación-reproducible). Usar como ANTERIOR el ejecutable de esa versión y como ACTUAL el de esta. No reutilizar rutas con fotos o claves personales. La prueba de interrupción termina exclusivamente sus propios procesos de ensayo. Requiere OpenSSL y un puerto local efímero.

```text
python rust/manifiestos/lotes.py ANTERIOR PRUEBA/beta python
python rust/manifiestos/lotes.py ANTERIOR PRUEBA/anterior anterior
python rust/manifiestos/lotes.py ACTUAL PRUEBA/actual rust
python rust/manifiestos/interrumpir.py ACTUAL PRUEBA/interrupcion
```

Para las comparaciones de firma utilizar las [instrucciones de Proof](../proof-rs/README.md#repetición-desde-la-raíz). Mantener las nuevas ejecuciones separadas de los resultados guardados. Los números de proceso, fechas, firmas, temporales y el orden de llegada pueden variar.

[Inventario funcional de 34 grupos](../estado/cobertura.html) · [Tareas abiertas](../HANDOFF.md)
