# ProbRAW · Resultado del revelado por lotes

17 de diciembre de 2026 · [Cobertura de los 34 grupos](cobertura.html) · [Doce escenas de cola por sistema](comparar.html) · [Comparación de las tres pestañas](../target/cola-mixta-67k7n58a/ProbRAW-comparacion.html) · [Paquetes y fuentes](../README.md)

**Qué se ha corregido.** La beta de Python y la [revisión anterior de Rust](../estado_muestras/RESULTADO.md) daban por completado el trabajo aunque todas las fotos hubieran fallado. En Rust, el resultado del intento se calcula a partir de los TIFF entregados, las entradas rechazadas antes del revelado, los fallos de ejecución y las entradas que quedaron pendientes al cancelar. Un lote correcto conserva el mismo mensaje. La tabla de tareas y el registro conservan los errores después de volver a intentarlo.

El panel superior resume el último intento mientras se muestra su resultado. La tabla de la cola contiene las filas que todavía requieren atención. Un error repetido en dos intentos aparece en dos tareas, pero corresponde a un solo archivo. La columna Archivo muestra el final de las rutas largas y conserva el valor completo.

## Prueba de la corrección

Se ejecutó la misma secuencia en Windows x64 y Ubuntu 22.04 amd64 bajo WSL2. Cada ensayo trabaja con una sesión sintética aislada, tres TIFF RGB de 16 bits, un JPEG ilegible, una ruta ausente y un TIFF de salida previo que debe conservarse. Para reparar la ruta se usa otro original de prueba. Las tres versiones se comparan dentro de cada sistema.

| Intento | Beta y Rust anterior | Rust actual | Resultado en disco y en cola |
| --- | --- | --- | --- |
| Revelar cinco fotos | Completado · OK | Con errores · 3 TIFF · 2 errores | El primer TIFF se versiona como `01-azul_v002.tiff`. Quedan dos errores. |
| Reintentar los fallos | Completado · OK | Error · 0 TIFF · 2 errores | Se conservan las dos entradas. |
| Quitar el JPEG y reintentar | Aviso sin tarea nueva | Error · 0 TIFF · 1 error | Se conserva el aviso de que no hay archivos válidos. |
| Recuperar la ruta y revelar | Completado · OK | Completado · OK | Se entrega el cuarto TIFF y la cola queda vacía. |
| Volver a pulsar Revelar | Aviso de cola vacía | Mismo aviso | No se registra otra tarea. |

En el primer intento coinciden los 18 eventos de progreso de la beta y ambas versiones de Rust. El rechazo de la ruta ausente ocurre antes de iniciar los cuatro trabajos. Se compararon las filas, el resumen, los mensajes de cada archivo, los avisos y las entradas guardadas en la sesión. [Windows](results/windows/cola/actual.json) · [Ubuntu](results/linux/cola/actual.json) · [Beta en Windows](results/windows/cola/beta.json) · [Beta en Ubuntu](results/linux/cola/beta.json)

**Cancelación y reapertura.** Se ensayaron dos puntos de interrupción en Rust. Al cancelar antes de iniciar los trabajadores queda un error de validación y cuatro pendientes. Al cancelar con dos trabajos empezados, uno termina correctamente y otro falla. Quedan dos errores y dos pendientes. En los dos puntos la ventana rechaza el cierre durante la tarea y durante la cancelación. En reposo lo acepta. Otro proceso abre la sesión reciente, recupera las cuatro entradas en el mismo orden y produce los dos TIFF pendientes. El primer TIFF y su Proof conservan sus huellas. La reparación posterior completa el cuarto TIFF. [Windows](results/windows/cola/cancelar.json) · [Ubuntu](results/linux/cola/cancelar.json)

La sonda de Qt bloquea temporalmente el siguiente turno del planificador para repetir el momento de la cancelación. Ejecuta trabajadores reales y envía el evento de cierre a la ventana. Se comprueba el cierre ordenado. Una caída del proceso o del sistema requiere otro ensayo.

**Dos perfiles de revelado.** Se asignaron A, A, B, B y A a las cinco filas. Se canceló con dos trabajos en curso y se abrió la sesión en otro proceso. La cola mantuvo A, B, B y A en el orden correcto. Los cuatro Proof contienen dos huellas de receta. Coinciden la asignación y los valores de −0,50 EV y +0,75 EV en los dos sistemas. Los TIFF de entrada conservan sus píxeles. La compensación pertenece a la receta RAW y este ensayo comprueba la asignación de la receta, sin inferir su efecto sobre un sensor. [Perfiles en Windows](results/windows/perfiles/resultado.json) · [Recetas en Windows](results/windows/perfiles/recetas.json) · [Perfiles en Ubuntu](results/linux/perfiles/resultado.json) · [Recetas en Ubuntu](results/linux/perfiles/recetas.json)

**Destino sin espacio en Ubuntu.** Se repitió el ensayo anterior en un volumen temporal aislado de 12 KiB. La primera escritura nueva falló con el error 28. Tras cancelar, el volumen contenía únicamente el archivo previo intacto. Se guardaron los tres errores y los dos pendientes. Con capacidad suficiente, la reapertura recuperó las cinco filas, sus perfiles y sus mensajes. El reintento creó tres TIFF y la reparación del ausente permitió el cuarto. Los cuatro TIFF coinciden byte a byte con el ensayo con espacio. Esta prueba cubre el fallo al escribir en el destino, con espacio disponible para guardar la sesión. [Estados](results/linux/recuperar/resultado.json) · [Volumen y recetas](results/linux/recuperar/espacio.json) · [Captura tras cancelar](results/linux/recuperar/parar.png)

**Dependencia ausente.** Se hizo una copia instrumental sin la biblioteca C2PA. En el primer intento las cinco filas fallan, el archivo previo se conserva y no aparece ningún TIFF nuevo. El monitor anterior indicaba éxito. Los paquetes distribuidos para prueba sí contienen la biblioteca. [Windows](results/windows/cola/sin-firma.json) · [Ubuntu](results/linux/cola/sin-firma.json)

**Selección y carpeta.** Se repitió el recorrido con perfil y con ajustes manuales. En cada variante se observaron doce estados. Tras dos tareas de selección correctas, la carpeta produjo tres TIFF y un error. La cola de dos entradas se conservó. En cada sistema coinciden los doce TIFF nuevos con Python. Los doce Proof y los dos archivos de ajustes difieren a hora real. Al repetir el control con las mismas fechas coinciden los catorce JSON byte a byte. Los registros conservan ambas comparaciones y el código estricto 1. [Perfil en Windows](results/windows/cola/perfil.json) · [Manual en Windows](results/windows/cola/manual.json) · [Perfil en Ubuntu](results/linux/cola/perfil.json) · [Manual en Ubuntu](results/linux/cola/manual.json)

## Decisiones pendientes

- **Compresión de la cola.** En [session_queue.py](../../src/probraw/ui/window/session_queue.py#L263) la beta llama al procesador sin pasar la compresión ni los hilos de TIFF. [batch.py](../../src/probraw/ui/window/batch.py#L86) usa el valor predeterminado. Para ZIP la beta guarda cuatro TIFF sin comprimir y Rust cuatro con Deflate. Dentro de cada sistema coinciden los píxeles de los cuatro con el original y los bytes comprimidos con Rust anterior. Con la compresión desactivada coinciden los cuatro TIFF de Python y Rust byte a byte. Se verificó cada Proof con el TIFF y el original. Se propone conservar la compresión elegida. [Control en Windows](results/windows/cola/actual-simple.json) · [Control en Ubuntu](results/linux/cola/actual-simple.json)
- **Mensajes y diseño.** Se propone conservar el resumen de fallos, el registro de rechazos previos y la parte final de la ruta visible. El mensaje por falta de C2PA aún propone instalar un extra de Python y el registro heredado muestra «1 errores». El panel superior puede volver a «Listo» mientras el historial de tareas conserva el resultado. Estas diferencias y las de la comparación visual siguen abiertas.
- **Informes.** Las firmas, fechas y archivos con hora real se comparan sin eliminar campos. El resultado con hora controlada es una comprobación aparte. Quedan por revisar las identidades, los sellos de tiempo externos y las diferencias documentadas en [la serie anterior](../estado_muestras/RESULTADO.md#decisiones-pendientes).
- **Cobertura.** Faltan, entre otros recorridos, los perfiles con RAW de varias cámaras e interrupción, falta de espacio en Windows o en la propia carpeta de sesión, fallo abrupto y pruebas en escritorios físicos. Siguen abiertas las decisiones sobre RAW, las lecturas Lab y ΔE, la selección y la distribución de controles. La validación de macOS se aplaza y queda fuera de estos recuentos. El objetivo de equivalencia completa sigue abierto.

## Alcance de las comprobaciones

| Prueba | Windows | Ubuntu |
| --- | --- | --- |
| Pruebas de escritorio de Rust | [161 ordinarias y 2 con NEF](results/windows/escritorio.json) | [163 ordinarias y 2 con NEF](results/linux/escritorio.json) |
| Casos de consola | [20 éxitos y 20 errores esperados](results/windows/autonomia.json) | [20 éxitos y 20 errores esperados](results/linux/autonomia.json) |
| Capturas completas idénticas frente a la beta | [8 de 48](results/windows/visual.json) | [8 de 48](results/linux/visual.json) |
| Estados con coincidencia en la zona medida del visor | [48 de 48](results/windows/zonas.json) | [48 de 48](results/linux/zonas.json) |
| Entrega local de prueba | [ZIP](results/windows/packages.json) · [Datos de Inno Setup](results/windows/instalador.json) | [TAR y DEB](results/linux/packages.json) · [Ciclo 1](results/linux/deb1/result.json) · [Ciclo 2](results/linux/deb2/result.json) |

En diez ensayos de salida por sistema coincidieron byte a byte los 40 archivos comparados. El registro recoge el resultado de la comparación. Se verificaron además las huellas TIFF de referencia de DNG y NEF, cinco informes del inspector y seis recorridos de sesión. Las pruebas del paquete usan el ejecutable nativo. Python interviene en la preparación, la beta y la validación. Se repitió la selección de archivos en 28 estados por sistema. El bloque de datos del instalador de Windows se reprodujo desde el ZIP. La instalación y desinstalación interactivas en una máquina Windows independiente quedan pendientes. Los dos ciclos de dpkg se realizaron en raíces aisladas sin cambiar el estado de paquetes del anfitrión. La prueba de Ctrl+R mantiene diferencias de píxeles en Ajustar en ambos ciclos. La verificación en Windows utilizó Qt fuera de pantalla.

La comparación directa se hizo en cuatro tamaños por sistema con 12 escenas y las tres pestañas. Coincidieron 22 de los 25 controles por tamaño. El visor y la ventana completa son mediciones distintas. Las 19 discrepancias directas de lecturas por tamaño se conservaron en los resultados. Los totales incluyen la comparación de la tabla cuando cambia la referencia y el campo de marcador manual. La [galería](results/navegador.json) y los [filtros del panel](results/panel.json), junto con [las doce escenas de cola en dos sistemas](results/visor.json), se ensayaron a 1440 y 390 píxeles de ancho.

Los 34 grupos del manual y las 1.306 entradas del inventario de Rust Anything miden cosas distintas. Los ensayos de interfaz no asignan cobertura automática a todas las funciones internas. El panel conserva los vínculos históricos, con 1.137 entradas sin vínculo en Windows y 1.146 en Ubuntu. Se mantienen los originales en Python y las desviaciones sin aceptar.

Se aplicó Rust Anything para controlar el inventario y la comparación estricta. Con Craft Anything se partió del recorrido declarado en el manual, se reprodujo el fallo antes del cambio, se aislaron las diferencias con controles adicionales y se cotejó el resultado en pantalla, en la sesión y en disco. Las sondas añaden el controlador de ensayo a una copia del escritorio. Los ciclos de paquetes, las capturas generales y las pruebas de cola instrumentadas se registran por separado. Los ejecutables de distribución excluyen los controladores de ensayo.

## Comprobación reproducible

Desde la raíz del proyecto, con las [dependencias de desarrollo](../distribucion/REPRODUCIR.md), usar en Windows y Ubuntu las órdenes siguientes. Para `--packages`, colocar los diez archivos de [paquetes.sha256](paquetes.sha256) en `rust/target/cola-mixta-67k7n58a`. El control de integridad sin opciones usa las fuentes y los resultados archivados. El control estricto debe devolver 1 mientras haya discrepancias.

```text
python rust/cola_interrumpida/cobertura.py --check
python rust/cola_interrumpida/comprobar.py
python rust/cola_interrumpida/comprobar.py --packages
python rust/cola_interrumpida/comprobar.py --strict
python rust/fixtures/check_native.py EJECUTABLE_CONSOLA
rust-anything obligations . --evidence --json
cargo test --release --features standalone --locked --offline --manifest-path rust/desktop/Cargo.toml
cargo test --release --features standalone --locked --offline --manifest-path rust/desktop/Cargo.toml -- --ignored
```

Seguir la [compilación desde fuentes](../informes_qa/RESULTADO.md#compilación-desde-el-zip) y la [configuración de Qt y bibliotecas nativas](../marcadores_lab/RESULTADO.md#comprobación-reproducible). El NEF original debe estar disponible localmente para los ensayos opcionales. El ZIP de fuentes lo excluye. Para repetir la comparación utilizar una carpeta privada nueva en cada sistema y ejecutar las sondas en serie porque comparten el destino de compilación. Establecer `PROBRAW_NATIVE_CLI` y `PROBRAW_NATIVE_GUI` según la revisión contrastada, `QT_QPA_PLATFORM=offscreen`, `PROBRAW_QA_VISOR=1`, `PROBRAW_NATIVE_ONLY=1`, `ICC_DETERMINISTIC=1` y `PYTHONPATH` dirigido a `src`. En Ubuntu definir `TMPDIR` con una ruta privada y corta. Usar `C2PA_TIMESTAMP_URL=http://127.0.0.1:1/stamp` y un directorio de configuración aislado. ANTERIOR es el [ZIP de fuentes previo](../target/probraw-0.4.4-rust-fuentes-estado-muestras-xioc_oi6.zip). Con las variables de ejecutables apuntando a la revisión anterior, compilar y ejecutar primero su sonda.

```text
python rust/cola_interrumpida/sonda.py PRIVADO/anterior ANTERIOR
python rust/cola_interrumpida/probar.py PRIVADO/beta
python rust/cola_interrumpida/probar.py PRIVADO/mixta-anterior PRIVADO/anterior
python rust/cola_interrumpida/probar.py PRIVADO/cancelar-anterior PRIVADO/anterior --cancel
```

Apuntar los dos ejecutables al candidato, conservar la configuración de Qt y ejecutar lo siguiente.

```text
python rust/cola_interrumpida/sonda.py PRIVADO/actual
python rust/cola_interrumpida/probar.py PRIVADO/mixta PRIVADO/actual
python rust/cola_interrumpida/probar.py PRIVADO/cancelar PRIVADO/actual --cancel
python rust/cola_interrumpida/probar.py PRIVADO/beta-simple --compression none
python rust/cola_interrumpida/probar.py PRIVADO/actual-simple PRIVADO/actual --compression none
python rust/cola_interrumpida/directo.py PRIVADO/lotes
python rust/cola_interrumpida/directo.py PRIVADO/lotes PRIVADO/perfil perfil
python rust/cola_interrumpida/directo.py PRIVADO/lotes PRIVADO/manual manual
```

Para repetir la cancelación con dos perfiles ejecutar `python rust/cola_interrumpida/ensayos/grupos.py PRIVADO/perfiles PRIVADO/actual`. En Ubuntu, como usuario normal con espacios de nombres de usuario y de montaje habilitados, usar `TMPDIR=/dev/shm python rust/cola_interrumpida/ensayos/espacio.py PRIVADO/recuperar PRIVADO/actual`. Este último crea un montaje privado de tamaño limitado solo para la salida sintética. Comprueba el aislamiento antes de montar el volumen. No requiere llenar ningún disco real.

Para comprobar la ausencia de C2PA, en cada revisión copiar solo el ejecutable de la sonda a una carpeta nueva PRIVADO/parcial. Correr `python rust/cola_interrumpida/probar.py PRIVADO/fallo PRIVADO/parcial --without-c2pa`. Mantener intactos los paquetes originales. Revisar los archivos `resultado.json` de cada carpeta. Los dos ensayos de `directo.py` con perfil y modo manual devuelven 1 por las diferencias documentadas. Las imágenes y horas de una repetición pueden cambiar.

Para la [comparación visual y selección](../archivo_visor/RESULTADO.md#comprobación-reproducible) se usaron los ejecutables anterior y actual. El [verificador](comprobar.py) coteja el inventario sellado de fuentes, la comparativa visual y los datos archivados. Para reconstruir el comparador a partir de las capturas ejecutar `python rust/cola_interrumpida/comparar.py`. En un servidor local privado abrir la galería, el panel y el comparador de la cola por separado y ejecutar en Playwright [la prueba de galería](../informes_qa/navegador.js), [la del panel](panel.js) y [la de la cola](comparar.js), respectivamente.
