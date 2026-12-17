# ProbRAW · Navegación, explorador y perfiles ICC

16 de diciembre de 2026 · Windows x64 y Ubuntu 22.04 amd64 en WSL2

[Paquetes y fuentes](../README.md) · [Comparar las tres versiones](comparar.html) · [Comparar 96 ventanas](../target/diseno-l40j72fo/ProbRAW-comparacion.html) · [Huellas](paquetes.sha256) · [Revisión de informes](../informes/RESULTADO.md) · [Pendientes](../HANDOFF.md)

La validación de macOS se aplaza a petición del usuario. Se mantiene el soporte previsto y se excluye macOS del balance de esta fase. La aplicación de escritorio y la consola funcionan sin Python en las pruebas autónomas. Se conserva la beta como referencia. Sigue pendiente la aceptación de las diferencias entre versiones.

## Explorador y navegación

Las pestañas ocultas de Ajustes y Diagnóstico se podían alcanzar pulsando dos botones de 16 píxeles sin flechas visibles. La beta y el Rust anterior aplicaban el margen interior horizontal de 9 píxeles de los botones generales a cada lado. Se ha quitado ese margen en los controles de desplazamiento de las barras de pestañas. Las etiquetas y el recorrido se conservan.

En el explorador se ha ajustado el ancho preferido del selector, el espacio entre elementos y el margen horizontal de «Actualizar». Se mantiene el nombre completo de la ruta en la ayuda del selector. Cuando hay sitio, el selector y el botón comparten fila. Cuando falta espacio, el botón pasa a otra fila. El título corto sigue disponiendo del nombre completo para accesibilidad. El cambio afecta a la capa Qt del escritorio. Se utiliza la distribución de filas del código Rust existente.

| Medición en Rust actual | Windows | Ubuntu |
| --- | ---: | ---: |
| Escalas de Qt | 100, 125, 150 y 200 % | 100, 125, 150 y 200 % |
| Disposiciones con el botón completo | 64/64 | 64/64 |
| Selecciones de pestaña correctas | 192/192 | 192/192 |
| Flechas visibles en los casos con desbordamiento | 32/32 | 40/40 |
| Controles con geometría idéntica en cada tamaño de escritorio | 20/25 | 20/25 |
| Ventanas completas idénticas a la beta | 8/48 | 8/48 |
| Regiones del visor idénticas a la beta | 48/48 | 48/48 |

El [comparador](comparar.html) incorpora los PNG originales de las tres versiones. Permite elegir sistema, escala, ancho lateral y sentido de desplazamiento. El ancho lateral incluye el contenedor, de modo que puede ser mayor que el de la barra. La [prueba](barras.inc) usa pulsaciones de ratón sobre los controles de Qt y guarda los desplazamientos hasta los dos extremos. Los seis cambios por barra siguen la secuencia 1, 2, 3, 2, 1, 0 en ocho configuraciones por escala. La [medición de visibilidad](galeria.py) cuenta los píxeles de luminancia de 128 o superior dentro del botón, fuera del borde. Hay al menos 12 en cada flecha habilitada de esta versión y cero en las dos referencias. Se comprueban además los títulos, el sentido, la parada, el regreso al origen y la selección efectiva.

Por escala se midieron 16 disposiciones del explorador, con un ancho repetido tras ensancharlo. En la beta faltaba espacio para «Actualizar» en 13 de 16 en Windows y 14 de 16 en Ubuntu. En ambas versiones nativas el botón se muestra completo. En la nueva comparte fila con el selector en 12 de 16 en Windows y 10 de 16 en Ubuntu. Se comprobó el foco, el espacio disponible para el prefijo de la unidad, la ayuda, la ruta completa, la actualización por ratón y teclado, las ramas abiertas, la selección y la permanencia de la foto. Se conserva una repetición al 100 % en cada sistema.

### Diferencias que debe revisar el usuario

Las ventanas principales se comparan a la misma escala, en 12 estados por cada uno de cuatro tamaños y por sistema. La posición y altura del árbol coinciden de nuevo en los ocho tamaños ensayados. Respecto al Rust anterior, el árbol recupera 32 píxeles en Windows y 30 en Ubuntu. Las rutas largas o la fila adicional pueden modificar esa altura en el ensayo independiente del explorador. Quedan cinco controles con diferencias de posición o ancho.

| Control | Motivo de revisión |
| --- | --- |
| Ruta de la receta | Espacio de edición y acceso a las acciones contiguas |
| Método de interpolación RAW | Anchura disponible y posición en el panel |
| Calidad de los bordes | Ubicación bajo el selector RAW |
| Tamaño del píxel para MTF | Altura de los campos de Detalle |
| Deslizador de nitidez | Desplazamiento vertical hasta el control |

En «Color y contraste», a 1440 × 900, los píxeles distintos bajan de 32.929 a 5.563 en Windows y de 32.980 a 4.641 en Ubuntu. En Muestras, en cambio, las capturas de la vista vacía, tabla y fichas tienen 200 píxeles distintos adicionales en Windows y 201 en Ubuntu a ese tamaño. Se ven los controles de desplazamiento. Se mantienen las 17 diferencias de lectura tras editar una referencia Lab, documentadas en el [contraste con cálculos independientes](../lecturas_lab/RESULTADO.md). No se han aplicado máscaras a la comparación estricta.

La medición virtual no demuestra la legibilidad de una pantalla física. Falta revisar los paneles, los indicadores de zoom, la primera apertura, el escalado físico, las unidades extraíbles y de red, el panel táctil y el flujo real de instalación en Windows.

## Perfil ICC con caché vacía

Se ha repetido la [prueba de Ubuntu interrumpida a los 1.200 segundos](../informes/results/linux/espera.json) con las mismas muestras y argumentos. Se permitió terminar a Argyll con el modelo Lab CLUT predeterminado. El límite del ensayo fue de 7.200 segundos. No se cambió el límite de la aplicación. Las duraciones corresponden a estas ejecuciones simultáneas y a tareas diferentes. No permiten comparar el rendimiento de los motores.

| Prueba | Windows | Ubuntu |
| --- | ---: | ---: |
| Beta en frío, informe sobre la entrada | 1.099,360 s | 1.263,408 s |
| Rust con ese conflicto, rechazo sin cálculo | 0,063 s | 0,003 s |
| Rust en frío, destinos distintos | 1.096,375 s | 1.267,534 s |
| Bytes distintos entre los dos ICC independientes | [6 de 86.044](results/windows/frio-diferencias.json) | [6 de 86.004](results/linux/frio-diferencias.json) |

El informe sustituyó el JSON de muestras en la beta con salida 0. Cuando se le dio el nombre del JSON asociado al perfil, lo sustituyó también. Todas las entradas eran copias individuales desechables. Rust terminó con código 2, conservó las entradas y no produjo archivos de salida. En frío tampoco creó un ICC en caché. La decisión de impedir ambos conflictos sigue pendiente de revisión como cambio frente a la beta.

Se usaron dos cachés privadas por sistema. La primera se llenó durante el conflicto en Python. La segunda se llenó durante la orden válida en Rust. Sobre cada caché se ejecutó la orden válida con los dos programas. En cada repetición compartida coincidieron el ICC, el JSON del perfil, el informe, la salida normal, la salida de error y el código 0. Los dos documentos y los mensajes coinciden también entre las generaciones independientes del mismo sistema. Los ICC generados desde cero conservan diferencias de fecha. En Windows cambió un byte de la hora de cabecera y cinco de la fracción de segundo de `CREATED`. En Ubuntu cambiaron seis de la fracción de segundo. Se conservan los perfiles originales y todos los desplazamientos distintos, contados desde cero.

| Sistema | Registros de las órdenes | Perfiles originales |
| --- | --- | --- |
| Windows | [Python primero](results/windows/frio-python.json) · [Rust primero](results/windows/frio-rust.json) | [Python](results/windows/perfil-python.icc) · [Rust](results/windows/perfil-rust.icc) |
| Ubuntu | [Python primero](results/linux/frio-python.json) · [Rust primero](results/linux/frio-rust.json) | [Python](results/linux/perfil-python.icc) · [Rust](results/linux/perfil-rust.icc) |

## Aplicación y distribución

Se recompiló el escritorio. La consola de cada sistema tiene la misma huella que en la [entrega de informes](../informes/RESULTADO.md#comparación-de-informes). Se reutilizan sus registros de 91 casos directos. Coinciden los códigos de salida y la salida de error en los 91. La coincidencia completa es de 86 en Windows y 87 en Ubuntu. El verificador lee estos registros por separado. Los ensayos con el perfil en frío son nuevos. La comprobación autónoma se repitió en ambos sistemas, con 40 de 40 casos de consola, ocho conjuntos de cuatro archivos idénticos y seis sesiones conservadas en cada uno.

- Windows superó 127 pruebas de escritorio y dos con NEF. Se comprobó Clippy. El ZIP contiene 695 archivos y su manifiesto. El segundo instalador creado a partir de ese ZIP tiene una huella distinta, con el mismo bloque comprimido y los mismos 205.855.025 bytes descomprimidos. Falta el ciclo interactivo en Windows limpio.
- Ubuntu superó 128 pruebas de escritorio y dos con NEF. Se comprobó Clippy. Se realizaron dos ciclos aislados de instalación, reinstalación, retirada, instalación y purga con dpkg. Se comprobaron los 236 archivos y enlaces instalados, los datos del usuario y la ejecución desde otra cuenta sin privilegios. Ctrl+R presenta el mismo diálogo en las tres pestañas en X11. La ventana completa difiere en Ajustar, con la zona central intacta. Se conserva la limitación del motor opcional AMaZE de Ubuntu cuando falta el componente GPL3.
- El [comparador general](../target/diseno-l40j72fo/ProbRAW-comparacion.html) contiene las nuevas 96 parejas de ventanas. Los tres comparadores específicos de ICC, controles RAW y modo compacto incluidos en la distribución conservan sus ensayos previos. Para el selector y las flechas usar [las nuevas capturas](comparar.html).

## Comprobación reproducible

Desde la raíz de las fuentes, usar Python 3.12 con el entorno de pruebas del proyecto y Pillow, sin optimización. Los ocho archivos de [paquetes.sha256](paquetes.sha256) deben estar en `rust/target/diseno-l40j72fo/` para verificar las distribuciones. La comprobación sin opciones valida los registros guardados. El modo estricto informa de las diferencias pendientes y devuelve 1. Un error de integridad interrumpe la verificación. No se debe interpretar cualquier salida 1 como un resultado esperado.

```text
python rust/diseno/comprobar.py
python rust/diseno/comprobar.py --packages
python rust/diseno/comprobar.py --strict
python rust/diseno/galeria.py --check
rust-anything obligations . --evidence --json
```

Para repetir los ensayos, seguir la [preparación y construcción de paquetes](../reservas/RESULTADO.md#comprobación-reproducible), las [pruebas de escritorio y NEF](../unidades/RESULTADO.md#comprobación-reproducible) y el [procedimiento de comparación de pantallas](../manifiestos/RESULTADO.md#comprobación-reproducible). Usar solo material sintético en los ensayos de conflictos. ACTUAL es la ruta de la consola del paquete y PRUEBA una carpeta privada nueva. Mantener vacías e independientes las dos carpetas de salida. No definir `ICC_ARGYLL_COLPROF_ARGS`.

```text
python rust/recorridos/material.py ACTUAL PRUEBA/entrada
python rust/diseno/frio.py ACTUAL PRUEBA/entrada PRUEBA/friopython python
python rust/diseno/frio.py ACTUAL PRUEBA/entrada PRUEBA/friorust rust
```

Con el entorno [Qt 6](../desktop/README.md) y `QT_QPA_PLATFORM=offscreen`, `PROBRAW_NATIVE_ONLY=1` e `ICC_DETERMINISTIC=1`, apuntar `PROBRAW_NATIVE_CLI` y `PROBRAW_NATIVE_GUI` a los binarios de cada fase. Repetir las pruebas con `QA_DISPLAY_SCALE` en 1, 1.25, 1.5 y 2 cambiando PRUEBA en cada repetición. El programa de medición se compila en un directorio temporal con la instrumentación de las barras. No se incluye en el paquete. Para reproducir el estado intermedio se necesita el [ZIP anterior](../target/probraw-0.4.4-rust-fuentes-informes-e9cjahgk.zip).

```text
python rust/diseno/probar.py PRUEBA/beta python
python rust/diseno/compilar.py rust/target/probraw-0.4.4-rust-fuentes-informes-e9cjahgk.zip
python rust/diseno/probar.py PRUEBA/anterior rust
python rust/diseno/compilar.py
python rust/diseno/probar.py PRUEBA/actual rust
```

Con Inno Setup 6.7.0 ejecutar en Windows `python rust/diseno/instalador.py ZIP EXE rust/diseno/results/windows/payload.sha256 PRUEBA/instalador.json`. En Ubuntu usar el [entorno aislado de instalación](../tira/RESULTADO.md) y ejecutar `python rust/diseno/instalar.py DEB rust/diseno/results/linux/packages.json PRUEBA/deb1` y la misma orden con otra carpeta nueva. Para un DEB recién construido sustituir también el registro de paquetes por el de esa compilación. Guardar las repeticiones fuera de los registros de esta entrega.

La verificación de Rust Anything conserva el inventario de obligaciones. El análisis funcional sigue [Craft Anything aplicado a la migración](../migration/RESULTADO.md), con el objetivo del usuario, la reproducción del fallo, una comprobación independiente del resultado y la comparación íntegra con la beta. El inventario, las pruebas superadas y las diferencias pendientes se contabilizan por separado.
