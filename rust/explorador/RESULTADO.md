# Explorador de ProbRAW en Rust

**16 de diciembre de 2026 · Migración en validación.** En esta edición la interfaz recupera el menú de carpetas. También vuelve a usar la misma política de tamaño de Qt que la referencia para el nombre del directorio. La consola y el escritorio autónomos han funcionado sin intérprete Python en las pruebas de Windows x64 y Ubuntu 22.04 amd64 en WSL2. La lógica del escritorio utiliza Rust y el adaptador de Qt 6 Widgets en C++. Se conserva la referencia Python.

[Paquetes](../README.md) · [Comparador sin conexión](../target/explorador-66mg54cp/ProbRAW-explorador.html) · [Huellas](paquetes.sha256) · [Fuentes y pruebas](../target/probraw-0.4.4-rust-fuentes-66mg54cp.zip) · [Estado de la migración](../HANDOFF.md)

## Resultados

El comparador conserva tanto las imágenes originales como las de control. Compara los canales RGB de cada píxel a la misma escala. La cifra global incluye las repeticiones y el ensayo previo a la corrección.

| Conjunto | Parejas iguales | Observación |
| --- | ---: | --- |
| Escritorio de Windows y Ubuntu | 72/72 | Doce vistas por sistema y tamaño, incluidas las tres pestañas principales |
| Ubuntu en X11 aislado | 46/46 | 43 vistas y tres pruebas de teclado de las aplicaciones sin instrumentar |
| Menú y navegación tras la corrección | 21/21 | Tres series de cinco menús y dos ventanas |
| Navegación con tiempo real | 78/99 | 21 diferencias en la duración del último ajuste |
| Control independiente de la navegación | 99/99 | Se reproducen las horas y la duración de Rust cuando la referencia calcula una duración |
| Primer ensayo del menú en Windows | 5/7 | Dos vistas con iconos provisionales durante la carga |
| **Total** | **321/344** | **23 diferencias registradas** |

**Menú contextual.** En [Windows](results/windows/menu.json), [Windows con ruta larga](results/windows/menu_largo.json) y [Ubuntu](results/linux/menu.json) se pulsa sobre una carpeta con espacios y ñ, se cancela la acción, se comprueba la zona vacía del árbol, se retira una carpeta temporal con el menú abierto y se abre el menú con la carpeta ya ausente. Se comprueba la selección del árbol, el directorio activo, la disponibilidad de la acción, la URL local y el mensaje resultante. Se intercepta la apertura externa y se simulan las respuestas de éxito y fallo. Falta observar la apertura efectiva del gestor de archivos en un escritorio físico.

En la [primera ejecución de Windows](results/windows/menu_antes.json) el aviso de fallo tenía otra redacción. Python mostraba iconos provisionales para tres miniaturas que Rust ya había generado. Se ha corregido el texto. Las pruebas posteriores procesan los eventos hasta que cesa la actividad de las miniaturas antes de capturar la referencia. Se conservan las dos ventanas con distinta velocidad de carga.

**Rutas largas.** En la [edición previa](../monitor/RESULTADO.md#navegación-y-selección-de-fotografías) Rust mostraba una línea adicional en cuatro vistas y desplazaba el árbol 16 píxeles. La etiqueta recupera su política de tamaño original. En la prueba de Windows las dos interfaces recortan el final de la ruta tras la tercera línea y alinean el árbol. Se conserva la ruta completa para las operaciones sobre el directorio.

**Selección y revelado.** Los siete recorridos cubren los dos órdenes de selección de un DNG y un TIFF. Se cotejan la recarga de las unidades y de los originales, el cambio de carpeta, la recuperación de la caché, la retirada temporal de una miniatura, el atajo Ctrl+R y la conservación de la cola. Coinciden los 99 estados observados, los siete informes de lote del panel y los catorce TIFF completos, con sus muestras y perfiles. La firma de cada Proof se verifica contra su original y su TIFF.

| Sistema | TIFF activo | DNG activo | Repetición |
| --- | --- | --- | --- |
| Windows | [13 estados](results/windows/carpetas.json) | [15 estados](results/windows/carpetas_inversa.json) | [15 estados con DNG activo](results/windows/carpetas_repetida.json) |
| Windows con ruta larga | [13 estados](results/windows/carpetas_larga.json) | [15 estados](results/windows/carpetas_larga_inversa.json) | |
| Ubuntu en WSL2 | [13 estados](results/linux/carpetas.json) | [15 estados](results/linux/carpetas_inversa.json) | |

Con relojes independientes cambian los catorce Proof y las siete mochilas por sus fechas y los campos de firma derivados. También cambian tres ventanas por recorrido por la duración del ajuste. En una ejecución de Windows con el DNG activo la referencia mostró «Ultimo ajuste: -- ms» mientras Rust indicó 20 ms. En la repetición ambos midieron un tiempo. En las siete ejecuciones de control coinciden los 21 documentos y las 99 ventanas. La comparación estricta conserva los resultados directos.

**Distribución.** Se cotejan los [678 archivos de Windows](results/windows/payload.sha256) y los [208 de Ubuntu](results/linux/payload.sha256). Tras extraer los paquetes se han ejecutado las pruebas de aislamiento, revelado, inspección y sesiones en [Windows](results/windows/regression.json) y [Ubuntu](results/linux/regression.json). Incluyen una toma NEF de 5.520 × 8.288 píxeles y la comprobación de diez grupos de cuatro archivos por sistema. Se verifican el ZIP, el TAR.GZ y el DEB. La huella y la cabecera de Inno Setup se comprueban sin instalar. En un entorno desechable de Ubuntu se han verificado el [primer ciclo](results/linux/deb1/result.json) y la [repetición](results/linux/deb2/result.json) de instalación, reinstalación, retirada, instalación y purga. Se conservaron los datos de prueba y el estado del gestor de paquetes anfitrión.

La primera ejecución de las pruebas de escritorio con la característica `standalone` carecía del directorio de bibliotecas junto al ejecutable de pruebas. Tres casos de nitidez por sistema fallaron al verificar OpenBLAS. Con las bibliotecas de la distribución en esa ubicación pasan las [79 pruebas de Windows](results/windows/checks.json) y las [80 de Ubuntu](results/linux/checks.json). Se ha ejecutado Clippy en ambos sistemas. La nueva compilación ha generado y verificado seis salidas con C2PA y Proof por sistema en la prueba aislada de firma, con identidades efímeras y una autoridad local de sellado. Se conservan las comprobaciones de [Windows](results/windows/firmas.json) y [Ubuntu](results/linux/firmas.json).

## Comprobación reproducible

Desde la raíz de la copia de trabajo o del ZIP de fuentes extraído, usar Python 3.12 y Pillow. La primera orden revisa las evidencias archivadas y las huellas de las fuentes. La segunda compara los cinco archivos de [paquetes.sha256](paquetes.sha256) situados en `rust/target/explorador-66mg54cp` y recalcula las diferencias de todos los PNG del comparador. La tercera devuelve 1 mientras siga pendiente la equivalencia estricta.

```text
python rust/explorador/comprobar.py
python rust/explorador/comprobar.py --packages
python rust/explorador/comprobar.py --strict
```

Para generar las pruebas usar los [entornos de la revisión de navegación](../monitor/REPRODUCIR.md) y el [ensamblador por plataforma](../distribucion/REPRODUCIR.md). Reservar una carpeta privada nueva para cada ejecución. En Windows usar `python rust/build_local.py --standalone` y en Ubuntu `python rust/build_local.py --standalone --bundle-qt`. Antes de ejecutar las pruebas de escritorio con `--features standalone` colocar una copia de la carpeta `native` de esa compilación junto al ejecutable de pruebas en `rust/desktop/target/release/deps`. Usar un destino de compilación nuevo si ya hay bibliotecas de otra versión.

Compilar la sonda de esta revisión con el SDK de Qt. Activar el entorno de ejecución del paquete y `PROBRAW_QA_VISOR=1` para los recorridos. El controlador de pruebas usa Qt sin pantalla, una sesión temporal y una dirección de sellado local. La sonda no se distribuye con la aplicación.

```text
python rust/explorador/compilar.py
python rust/explorador/menu.py PRIVADO/menu2
python rust/carpetas/recorrido.py PRIVADO/normal
python rust/carpetas/recorrido.py PRIVADO/reves --inversa
```

Repetir en Windows con un directorio padre lo bastante largo para que la subcarpeta ocupe cuatro líneas y repetir el orden inverso en el directorio corto. Los tiempos dependen de la máquina y la actividad de cada proceso. Los informes directos y los de control se guardan por separado. Los registros de escritorio proceden de las pruebas de diseño y de reposo. También se ejecutan las rutas de teclado y de X11 de la guía anterior y los [dos ciclos del DEB](../instalacion/README.md) con las huellas de este paquete.

La [relación entre revisiones](origen.json) identifica la entrega anterior y conserva las huellas de sus 150 registros de prueba. El [comparador anterior](../target/carpetas-tux5baj7/ProbRAW-carpetas.html) y sus [fuentes](../target/probraw-0.4.4-rust-fuentes-tux5baj7.zip) corresponden a esa compilación. Las comprobaciones que proceden de ella siguen identificadas como previas.

## Límites

Quedan abiertas las diferencias de tiempos, documentos y firmas, los diagnósticos y el comportamiento con distintas herramientas disponibles, así como la cobertura de Rust Anything descrita en el [estado de trabajo](../HANDOFF.md). La validación en macOS requiere un Mac. También faltan las pruebas de pantalla y dispositivos físicos y la instalación de Windows en un equipo de prueba. No se ha dado por aceptada ninguna diferencia ni se ha sustituido la aplicación de referencia.
