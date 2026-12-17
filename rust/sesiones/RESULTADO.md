# Sesiones, cola y escritura de TIFF en ProbRAW

**15 de diciembre de 2026 · Migración en validación.** Las compilaciones autónomas de Windows x64 y Ubuntu 22.04 amd64 en WSL2 pasan los recorridos descritos. Se conserva Python como referencia. Las diferencias de informes y la falta de una prueba de macOS mantienen abierto el objetivo.

[Paquetes](../README.md) · [Comparador local](../target/sesiones-v6ls30zs/ProbRAW-sesiones.html) · [Reproducción](REPRODUCIR.md) · [Huellas](paquetes.sha256) · [Fuentes y pruebas](../target/probraw-0.4.4-rust-fuentes-v6ls30zs.zip)

## Qué cambia para el usuario

* Al abrir o guardar una sesión se recuperan las carpetas de entrada y salida, la receta, la selección de cartas, el destino del perfil, la opción de aplicar ajustes, la compresión y el número de hilos. Se guardan los campos modificados junto con la sesión, respetando los campos desconocidos. La lista de recientes comparte la configuración de la aplicación.
* **Añadir RAW de sesión** examina las imágenes compatibles del primer nivel de la carpeta de entrada. Una segunda pulsación conserva las filas y su orden. La barra de estado muestra los avisos temporales. Las trazas de procesamiento y los errores se envían a los dos registros.
* Los hilos de compresión ya se pueden editar. El valor cero selecciona el cálculo automático. Al iniciar un lote se conservan los ajustes de esa ejecución aunque cambien los controles. Las tiras TIFF se comprimen en paralelo y se ensamblan en orden. Se mantiene la semántica distinta de la opción manual en la ficha de exportación simple sin compresión.
* Al medir una región sobre un RAW ausente, LibRaw podía comunicar un tamaño excesivo. El adaptador comprueba la ausencia antes de abrir el archivo y pide a LibRaw su diagnóstico de entrada/salida. Los archivos existentes se siguen decodificando con la biblioteca.

## Pruebas que llevaron a la corrección

Se siguieron los recorridos de los apartados 4 y 10 del [manual](../../docs/MANUAL_USUARIO.es.md). Para cada diferencia se guardó una prueba de entrada, se contrastaron el estado y las salidas de ambas aplicaciones y se repitió la operación tras la corrección. La interfaz se ejercitó a escala 1 en entornos aislados.

| Operación | Resultado | Evidencia |
| --- | --- | --- |
| Abrir, añadir dos veces, guardar, reabrir y revisar la cola | 20 campos por estado, tres filas, ocho ajustes persistidos y tres metadatos coinciden. Se comprueban las ocho entradas originales. | [Windows](results/windows/proyecto.json) · [Ubuntu](results/linux/proyecto.json) |
| Comparar el estado inicial con el corregido | En Windows faltaban 22 píxeles de altura. En Ubuntu variaban las cinco vistas. Se preserva la dimensión original sin reescalar. | [Windows inicial](results/windows/inicial.json) · [Ubuntu inicial](results/linux/inicial.json) |
| Exportar un TIFF de 517 × 521 píxeles con datos RGB de 16 bits | Por sistema se verifican 30 TIFF completos y sus 30 Proof. Se seleccionan cinco compresiones, tres límites de hilos y las rutas simple y de cola. | [Windows](results/windows/tiff.json) · [Ubuntu](results/linux/tiff.json) |
| Repetir dos solicitudes MTF de archivos ausentes | En la compilación intermedia de Ubuntu, 48 de 200 procesos dieron el mensaje de tamaño incorrecto. En la final coinciden los 400 procesos de ambos sistemas, sin salida estándar ni archivo y con código 2. | [Ubuntu anterior](results/linux/ausente_antes.json) · [Ubuntu actual](results/linux/ausente.json) · [Windows actual](results/windows/ausente.json) |
| Firmar TIFF, DNG revelado y salida de cola | Seis exportaciones por sistema con identidad local y externa. C2PA y Proof se verificaron en las doce, con sellado de prueba local. | [Windows](results/windows/firmas.json) · [Ubuntu](results/linux/firmas.json) |
| Probar los paquetes tras extraerlos | Se cotejaron el ZIP, el TAR.GZ y el DEB. La regresión del ZIP y el DEB cubre seis sesiones, los binarios autónomos y la comparación de salidas del editor. Se revisó la estructura del instalador de Windows sin instalarlo. | [Windows](results/windows/regression.json) · [Ubuntu](results/linux/regression.json) |

La prueba específica de compresión reescribe con el escritor Python los mismos píxeles y el mismo ICC de la salida sin comprimir de cada ruta. Elige un servicio de sellado local inaccesible para poder comparar el TIFF entero sin C2PA incrustado. Verifica cada Proof contra el original y la salida con la consola nativa. El revelado y los TIFF con C2PA se ensayan por separado. Estas pruebas no demuestran la identidad de documentos firmados en instantes distintos.

## Interfaz

| Serie | Parejas RGB idénticas | Alcance |
| --- | ---: | --- |
| Sesiones | 10/10 | Cinco estados completos en cada sistema |
| Escritorio en reposo | 72/72 | Tres pestañas, ajustes, comparación y muestras en tres tamaños por sistema |
| Ubuntu X11 privado | 43/43 | [Ventanas sin instrumentación](results/linux/general.json) |
| Primera serie del escritorio | 69/72 | [Windows](results/windows/primera.json) y [Ubuntu](results/linux/primera.json) antes de sincronizar el final de la vista previa |

Las 125 parejas finales coinciden píxel a píxel. El visor incluye las 72 de la primera serie. En Windows a 1800 × 1020 las vistas de muestras vacía, tabla y tarjetas diferían en 13.182 píxeles cada una, dentro del rectángulo (12, 72)–(1788, 112) de la barra de progreso. En la segunda serie se esperó al fin de la operación sin cambiar el reloj, ocultar controles ni recortar imágenes. La [referencia de Windows](results/windows/reposo.json) tardó otros 1.507 ms en pasar de «Vista previa cargada» a «Listo». La [referencia en Ubuntu](results/linux/reposo.json) ya estaba en reposo. Se mantiene pendiente la comparación temporal durante la carga.

## Validación y límites

* Rust Anything verificó 18 unidades y 11.942 casos registrados. En `core-rs` se repitieron 488 casos exactos, 285 de exploración y 134 adicionales de la verificación final. El contrato de esa unidad cubre dos funciones de normalización. Las [pruebas de tiras](../core-rs/tests/strips.rs) miden aparte los hilos utilizados y el orden, además del rechazo ante un fallo parcial del códec.
* Cargo pasó 44 pruebas de consola por sistema, 47 de escritorio en Windows y 48 en Ubuntu, además de nueve de núcleo en cada uno. Clippy pasó en los tres componentes. Se repitieron 1.492 comprobaciones de argumentos y 32 entre procesos por sistema. Los paquetes autónomos conservan las dependencias nativas de Qt y de procesamiento. Las pruebas de aislamiento se documentan en [Windows](results/windows/isolated.json) y [Ubuntu](results/linux/isolated.json).
* En la serie general coinciden directamente [36 de 39 en Windows](results/windows/images.json) y [37 de 39 en Ubuntu](results/linux/images.json). Coinciden los 38 TIFF, los códigos de salida y los errores en ambos. Las fechas afectan a Proof, manifiestos de lote y la salida estándar. Al repetir Python con las mismas horas documentales coinciden los tres lotes de cada sistema. Se conserva la comparación original.
* En las pruebas de emisión C2PA difieren nueve firmas o documentos por sistema. En Proof son once en Windows y siete en Ubuntu. Coinciden los 13 rechazos C2PA y los 16 de Proof de cada sistema. El [diagnóstico de Windows](results/windows/diagnostics.json) y el [de Ubuntu](results/linux/diagnostics.json) conservan las diferencias en `module_path` y `native_libraries`. La [revisión de lectura](../lectura/RESULTADO.md) incluye el control de variabilidad de las firmas del mismo ejecutable.
* El inventario automático cuenta 1.288 entradas sin acreditar en [Windows](results/windows/checks.json) y 1.289 en [Ubuntu](results/linux/checks.json). Son entradas del análisis estático, sin exenciones. Siguen pendientes macOS, escritorio Linux físico, pruebas de instalación, el monitor físico y los recorridos del [registro de continuación](../HANDOFF.md). Las discrepancias siguen sujetas a revisión explícita.
