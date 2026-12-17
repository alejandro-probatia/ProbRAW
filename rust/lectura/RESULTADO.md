# ProbRAW 0.4.4 en Rust · Lectura de imágenes y limpieza de caché

15 de diciembre de 2026 · Referencia Python `ec38bcf8cd220bcbe6ed025a5c147c5bb5ebe0f8` · Migración en validación

[Comparar 130 parejas de capturas](../target/lectura-a9o2lv_b/ProbRAW-lectura.html) · [Repetir las pruebas](REPRODUCIR.md) · [Fuentes y resultados](../target/probraw-0.4.4-rust-fuentes-a9o2lv_b.zip) · [Huellas](paquetes.sha256)

| Plataforma | Paquete portátil | Instalador de prueba |
| --- | --- | --- |
| Windows x64 | [ZIP](../target/lectura-a9o2lv_b/ProbRAW-0.4.4-rust-windows-x64.zip) | [Inno Setup](../target/lectura-a9o2lv_b/ProbRAW-0.4.4-rust-windows-x64-Setup.exe) |
| Ubuntu 22.04 amd64 en WSL2 | [TAR.GZ](../target/lectura-a9o2lv_b/ProbRAW-0.4.4-rust-ubuntu-22.04-amd64.tar.gz) | [DEB](../target/lectura-a9o2lv_b/probraw_0.4.4~rust1_amd64.deb) |

**La consola y el escritorio se ejecutan sin Python en los recorridos ensayados.** Se mantiene la referencia Python y sus lanzadores. Las pruebas conservan cada salida independiente. La compilación autónoma devuelve 125 ante una operación sin cobertura. Continúa vigente el [aviso sobre claves Proof creadas con versiones anteriores](../configuracion/RESULTADO.md).

## Qué se ha corregido

El lector de JPEG aceptaba algunas imágenes incompletas, rechazaba otras con avisos recuperables y devolvía mensajes distintos. El [lector de Rust](../jpeg12/src/decoder.rs) reconoce la cabecera y el número de canales. El [adaptador de libjpeg](../jpeg12/src/source.c) gestiona las pausas de lectura y los errores de la biblioteca dentro de C. Entrega los datos en bloques de 64 KiB, sin inventar un fin de imagen. El lector conserva los bytes pendientes para reproducir el diagnóstico. Desarrollo, muestreo, nitidez y editor comparten la [lectura de imágenes](../chart-rs/src/raster.rs).

| Comparación contra la referencia de cada plataforma | Windows | Ubuntu |
| --- | ---: | ---: |
| Diferencias iniciales del lector | [396/514](results/windows/antes.json) | [408/514](results/linux/antes.json) |
| Diferencias tras corregir los errores de lectura, con biblioteca escalar | [3/514](results/windows/prueba1.json) | [3/514](results/linux/prueba1.json) |
| Serie final con SIMD | [514/514 exactas](results/windows/serie.json) | [514/514 exactas](results/linux/serie.json) |
| Serie ampliada con lectura por bloques | [2.935/2.935 exactas](results/windows/ampliada.json) | [2.935/2.935 exactas](results/linux/ampliada.json) |
| Procesos con diferencias antes de corregir | [13/25](results/windows/antes-cli.json) | [14/25](results/linux/antes-cli.json) |
| Revelado con auditoría lineal, salida, errores y estados | [25/25 exactos](results/windows/cli.json) | [25/25 exactos](results/linux/cli.json) |

Por plataforma se ensayaron **3.449 casos con 2.232 contenidos distintos**. Varias cabeceras cortadas producen los mismos bytes con nombres diferentes, relevantes para los mensajes de error. Se compararon las dimensiones y la huella SHA-256 de todas las muestras RGB de 32 bits flotantes en 66 lecturas correctas y el texto de 3.383 errores. La serie ampliada detectó un caso en el que se comunicaban 68 bytes pendientes en lugar de 71. Su corrección se conserva en las series `amp1` y `amp2`. En los 25 procesos separados hubo nueve éxitos, cada uno con TIFF de salida y TIFF de auditoría, y 16 errores con código 2 sin archivos de salida. Se compararon ambos flujos de consola como bytes, incluidos los saltos de línea.

Se usó Pillow 12.2.0 en Windows y 13.0.0 en Ubuntu. El diagnóstico de una cabecera de cuadro sin barrido depende de la versión. La decisión se toma al compilar. El binario enlaza libjpeg-turbo 3.1.4 con SIMD. La compilación autónoma rechaza la configuración antigua sin SIMD. Este resultado corresponde a los dos equipos x64 probados.

## Limpiar caché

Con la [versión previa](results/windows/cache-antes.json) el botón dejaba tres vistas lineales que se seguían reutilizando. El controlador reconoce ahora los archivos de `preview-v1/raster-v1` con dos huellas hexadecimales. Cambió también la clave de las vistas JPEG para evitar reutilizar píxeles calculados con el lector antiguo.

[Windows](results/windows/cache.json) y [Ubuntu](results/linux/cache.json) recorrieron el botón real de Configuración global en una copia instrumentada. La primera apertura de JPEG CMYK, PNG y TIFF genera las vistas. La segunda las reutiliza. Al cancelar quedan tres. Al confirmar quedan cero. La siguiente lectura genera las tres de nuevo y la última las reutiliza. El mensaje registra seis archivos, incluidas las tres entradas adicionales de vista lineal. Se conservaron los originales y `mediciones.npy`. Los recuentos en carpetas mixtas requieren revisión frente a la limpieza de Python.

## Diseño e interacción

| Recorrido a escala 1 | Parejas sin diferencia de píxeles |
| --- | ---: |
| Qt 6.11.0 en [Windows](results/windows/visual.json) y [Ubuntu](results/linux/visual.json), tres pestañas y tres tamaños | 72/72 |
| [Aplicación en pantalla privada X11](results/linux/general.json) | 43/43 |
| Configuración global en [Windows](results/windows/ajustes.json) y [Ubuntu](results/linux/ajustes.json) | 10/10 |
| [Diálogo completo en X11](results/linux/dialogo.json) | 5/5 |

Los rectángulos de 25 controles principales coincidieron en cada tamaño. Se solicitaron 1800 × 1020, 1440 × 900 y 1366 × 768. Qt puede aumentar la altura hasta el mínimo del formulario. El visor indica el tamaño capturado y permite ver el original y la versión Rust. Se comprobaron los píxeles de la ventana completa, incluido el estado vacío. Las series anteriores de nitidez con tiempo transcurrido siguen [documentadas aparte](../distribucion/RESULTADO.md). No se ha evaluado un monitor físico ni el aspecto de macOS.

## Pruebas sobre los paquetes

- Se revisaron 678 archivos en Windows y 208 en Ubuntu. Se extrajeron y comprobaron ZIP, TAR.GZ y DEB. La firma de formato del instalador Inno Setup y su hash se comprobaron sin instalarlo. El DEB tampoco se instaló.
- En cada plataforma coincidieron 40 casos de compilación, 1.492 comprobaciones de argumentos, 32 procesos de consola, 38 TIFF de la serie general, cinco matrices del NEF y 48 archivos del editor. La prueba de regresión usa el ZIP o el DEB extraído con una ruta que contiene espacios y «ñ».
- En Windows pasaron 43 pruebas de la consola, 45 del escritorio, cuatro del lector JPEG y cuatro de cartas. En Ubuntu pasaron 43, 46, cuatro y cuatro. Clippy pasó con `--deny clippy::all`. El enlazador de las sondas Windows avisó de `.drectve` en `chart-pixels`.
- Al repetir la construcción local coincidieron los [90 archivos de Ubuntu](results/linux/entorno.json). En [Windows](results/windows/entorno.json) coincidieron 47 de 49. En los dos ejecutables cambiaron cuatro bytes, dos en `TimeDateStamp` y dos en `CheckSum` de la cabecera PE. Se conservaron las dos huellas sin modificar los binarios. Este recuento corresponde a la carpeta local previa al empaquetado.
- El botón de firma completó seis exportaciones por plataforma, con identidad temporal local y externa. Se contrastaron Proof y C2PA y el registro de delegación. Las [pruebas de Windows](results/windows/firmas.json) y [Ubuntu](results/linux/firmas.json) usan una autoridad de tiempo local y material de prueba. En Ubuntu, `check-amaze` devuelve 2 por ausencia del componente GPL3 en LibRaw. La referencia de Ubuntu devuelve el mismo diagnóstico.

## Por qué continúa abierto el objetivo

1. En la serie general de 39 procesos coinciden los estados de salida. La comparación completa da [36/39 en Windows](results/windows/images.json) y [37/39 en Ubuntu](results/linux/images.json). Cambian fechas de lotes. Coinciden los tres lotes por sistema al fijar la hora documental común.
2. En Proof coinciden los 16 rechazos. Difieren 11 de 11 documentos válidos en [Windows](results/windows/proof.json) y cuatro de 11 en [Ubuntu](results/linux/proof.json). Cambian la hora de generación, los campos firmados y las huellas asociadas. Al usar el mismo instante documental coinciden los 11. En C2PA coinciden 13 rechazos y difieren las nueve emisiones independientes por plataforma. El informe y la salida de `check-c2pa` difieren en `module_path` y `native_libraries`. Se mantienen los valores reales de cada ejecución.
3. En la prueba adicional de [Windows](results/windows/repetir.json) y [Ubuntu](results/linux/repetir.json) se mantuvieron las mismas entradas y claves para cuatro emisiones por algoritmo. Con cada uno de los siete algoritmos cambiaron los bytes del TIFF firmado, el Proof, el manifiesto y la salida estándar en las dos comparaciones entre programas y también al repetir cada programa consigo mismo. En las 28 emisiones por sistema coincidieron los píxeles de 16 bits, el perfil ICC y la auditoría lineal. Para cada archivo, los verificadores de Python y Rust devolvieron los mismos mensajes y código 0 en Proof y C2PA. El certificado de ensayo no pertenece a una autoridad de confianza pública. La prueba mide consistencia técnica y deja abierta la aceptación de estas diferencias.
4. El registro de Rust Anything conserva 18 unidades y 11.942 casos exactos previamente grabados. `obligations --check` mantiene 1.288 entradas sin acreditar en [Windows](results/windows/checks.json) y 1.289 en [Ubuntu](results/linux/checks.json). El inventario incluye opciones, variables y exportaciones detectadas en el código. No se han concedido exenciones.
5. Siguen pendientes macOS, Linux de escritorio, revisión presencial de la interfaz, instaladores y los recorridos que figuran en [continuación](../HANDOFF.md). Las coincidencias obtenidas con una hora compartida se registran aparte. Ninguna diferencia se considera aceptada.
