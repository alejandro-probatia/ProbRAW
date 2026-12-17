# ProbRAW · La imagen activa y sus ajustes

17 de diciembre de 2026 · Windows x64 y Ubuntu 22.04 amd64 en WSL2 · En validación

[Paquetes y fuentes](../README.md) · [Comparador de las tres pestañas](../target/archivo-visor-12tp76sh/ProbRAW-comparacion.html) · [Revisión anterior](../informes_qa/RESULTADO.md) · [Pendientes](../HANDOFF.md)

## Riesgo al editar dos tomas

La versión anterior de Rust podía modificar la mochila de otra foto. Se reprodujo con dos DNG sintéticos distintos. En Ajustar / Aplicar, seleccionar B, añadir A con Ctrl+clic y volver a pulsar Ctrl+clic sobre A deja solo B seleccionada. El escritorio anterior seguía mostrando A y escribía sus ajustes. En el ensayo de nitidez se llegó al mismo estado seleccionando A, añadiendo B y quitando A.

Si se utilizó esa secuencia en una versión de prueba, conviene revisar las dos mochilas antes de seguir editando o exportar. Conservar una copia de ambas. La huella permite identificar el original al que se vinculó el ajuste. Por sí sola no indica qué toma se quería editar. La aplicación no ha modificado mochilas antiguas para intentar corregir esa intención.

| Ensayo con B como única selección | Rust anterior | Rust actual |
| --- | --- | --- |
| Nitidez 0,73 en Windows y Ubuntu | Solo A.dng.probraw.json | Solo B.dng.probraw.json |
| Borde RAW 5 con el paquete de Ubuntu | Solo A.dng.probraw.json | Solo B.dng.probraw.json |
| Imagen activa, título y ruta tras retirar A | A | B |
| Al quitar la última selección | A seguía siendo editable | Ajustes y guardado desactivados |

El ensayo verificó el contenido del JSON y el SHA-256 de la toma que figura dentro. Las huellas de ambos DNG permanecieron intactas. En Ubuntu se repitió la interacción con el ratón y el teclado sobre el ejecutable de distribución, en una pantalla X11 privada. Al retirar A, la región central volvió a coincidir píxel a píxel con la primera vista de B. El portapapeles de esa pantalla recibió la ruta de B. [Vista anterior](results/linux/x11-anterior/restante.png) · [Vista corregida](results/linux/x11-actual/restante.png) · [Resultado con el borde aplicado](results/linux/x11-actual/x11.json).

## Diferencias frente a la beta

La comparación comprende 28 estados por versión y sistema, con tres TIFF distinguibles por el color, un TIFF truncado y cuatro anchuras. Las pruebas de escritura de las mochilas se hicieron en los dos escritorios de Rust. No se atribuye a la beta la escritura en A. En Python se observó que la selección, la ruta y los píxeles podían corresponder a fotos diferentes.

| Situación | Evidencia en la beta | Comportamiento propuesto en Rust |
| --- | --- | --- |
| Quitar C de una selección B y C | Solo B seleccionada, C activa y visible | B seleccionada, activa y visible |
| Retirar la última toma o cancelar antes o durante una lectura | Una toma seguía activa en los tres casos | Se conserva la última imagen como referencia visual. Quedan sin destino los ajustes y el guardado |
| Abrir un TIFF dañado al principio o después de B o C | Se indicaba el TIFF fallido como activo, incluso con los píxeles anteriores | Sin foto activa en el primer intento. En los otros dos se recuperan la foto, la ruta y los controles de la última lectura válida |

En esos siete estados cambia la identidad activa y en cuatro cambian los píxeles mostrados. Los tres intentos fallidos mantienen el mensaje de la beta `Error de vista previa: A-error.tiff`. La prueba de Rust también comprueba que se recupera el perfil de revelado y que el fallo deja intacto el JSON de la sesión. En un primer ensayo de la referencia en Ubuntu, Qt cerró el proceso con un hilo todavía activo. Se repitió procesando los eventos y esperando explícitamente a que terminaran las lecturas. El cierre de aquella ejecución queda sin atribuir.

La barra muestra la ruta cuando cabe. Al reducir la ventana da prioridad al nombre y al final que identifica la toma. El puntero muestra la ruta completa. Con la etiqueta enfocada se puede usar Ctrl+C o «Copiar ruta». Las 20 copias por sistema coinciden con la ruta nativa, también con espacios, ñ y &. Sin selección, la barra muestra «Sin archivo seleccionado», «Sin archivo» o una raya según el espacio. El nombre accesible se conserva completo. Las cuatro anchuras iniciales mantienen las posiciones de los 14 botones respecto a la revisión previa.

| Evidencia | Windows | Ubuntu |
| --- | --- | --- |
| Mediciones | [Beta](results/windows/beta.json) · [Anterior](results/windows/anterior.json) · [Actual](results/windows/actual.json) | [Beta](results/linux/beta.json) · [Anterior](results/linux/anterior.json) · [Actual](results/linux/actual.json) |
| Barra con nombre largo | [1.440](results/windows/actual/larga_normal-barra.png) · [1.280](results/windows/actual/larga_estrecha-barra.png) | [1.440](results/linux/actual/larga_normal-barra.png) · [1.280](results/linux/actual/larga_estrecha-barra.png) |
| Pruebas de escritorio | [149 ordinarias y 2 con NEF](results/windows/escritorio.json) | [151 ordinarias y 2 con NEF](results/linux/escritorio.json) |
| Autonomía y distribución | [Consola](results/windows/autonomia.json) · [ZIP](results/windows/packages.json) · [Instalador](results/windows/instalador.json) | [Consola](results/linux/autonomia.json) · [TAR.GZ y DEB](results/linux/packages.json) · [Ciclo 1](results/linux/deb1/result.json) · [Ciclo 2](results/linux/deb2/result.json) |

## Qué se ha comprobado

Las distribuciones conservan los mismos archivos de la revisión anterior. Solo cambia el ejecutable de escritorio. Se reutilizó la consola de cada plataforma tras verificar su huella. Pasaron los 40 casos dirigidos por sistema, con 20 éxitos y 20 errores previstos, diez grupos de cuatro archivos idénticos byte a byte, cinco informes de inspección, seis guardados de sesión y la prueba de autonomía de 23 comandos. Los TIFF de referencia DNG y NEF coinciden en ambos sistemas. Python se mantiene como herramienta de prueba y referencia temporal.

En Windows se verificó el contenido del ZIP y se reconstruyó el bloque de datos del instalador. No se ejecutó el asistente de instalación. En Ubuntu se verificaron el TAR.GZ y el DEB. En dos entornos aislados se realizaron instalación, reinstalación, retirada, nueva instalación y purga sin cambiar el estado de dpkg del anfitrión. Ctrl+R abrió el mismo diálogo en las tres pestañas. En Ajustar, los 351 píxeles diferentes de la zona central se limitan a la etiqueta de la barra. Se conserva el recuento completo, incluido el explorador y el panel lateral.

Se compararon cuatro tamaños por sistema, con 22 de los 25 controles en la misma posición que en la beta. Los tres controles RAW que difieren son la ruta de receta, el método de interpolación y la calidad de borde. En las mediciones emparejadas, las posiciones de los 25 coinciden entre ambas revisiones de Rust. En las 96 parejas del [comparador](../target/archivo-visor-12tp76sh/ProbRAW-comparacion.html) coincide la zona de imagen medida. Coinciden 16 ventanas completas. Los tamaños pequeños de 1.366 × 768 y 1.280 × 700 se registraron también con su altura compacta. Para comparar con el mínimo de la beta se usaron 890 píxeles de alto en Windows y 858 en Ubuntu. [Detalle de Windows](results/windows/parejas.json) · [Detalle de Ubuntu](results/linux/parejas.json). El [ensayo del navegador](results/navegador.json) recorrió las 96 parejas a escala real y ajustadas a dos tamaños de navegador. Las otras galerías conservan sus capturas históricas.

Siguen abiertas las diferencias funcionales y visuales. Entre ellas están las [17 diferencias de lecturas Lab por tamaño](../lecturas_lab/RESULTADO.md), los casos de selección anteriores, las rutas abreviadas y los [cambios anteriores](../HANDOFF.md). El usuario debe revisar los cambios de comportamiento antes de dar por acreditada la equivalencia. Faltan pruebas con pantallas físicas, más cámaras y sesiones reales. La validación de macOS se ha aplazado y queda fuera del resultado. Los paquetes son locales y de prueba.

## Comprobación reproducible

Desde la raíz del proyecto, con las [dependencias de desarrollo](../distribucion/REPRODUCIR.md), ejecutar las siguientes órdenes. Si se parte de la descarga de fuentes, los cuatro paquetes y las seis galerías de [la lista de huellas](paquetes.sha256) deben estar en `rust/target/archivo-visor-12tp76sh` para usar `--packages`. Sin opciones se comprueban las pruebas conservadas. El modo estricto devuelve 1 mientras persistan las diferencias medidas.

```text
python rust/archivo_visor/comprobar.py
python rust/archivo_visor/comprobar.py --packages
python rust/archivo_visor/comprobar.py --strict
python rust/fixtures/check_native.py EJECUTABLE_CONSOLA
rust-anything obligations . --evidence --json
```

La [compilación autónoma](../informes_qa/RESULTADO.md#compilación-desde-el-zip) admite `--nef` cuando se aporta la fotografía original. Para las pruebas de selección usar una carpeta privada nueva, Qt fuera de pantalla, `QT_QPA_PLATFORM=offscreen`, `PROBRAW_QA_VISOR=1`, `PROBRAW_NATIVE_ONLY=1` y las variables `PROBRAW_NATIVE_GUI` y `PROBRAW_NATIVE_CLI` de la compilación correspondiente. Usar el mismo directorio de datos para las tres versiones. ANTERIOR es el [ZIP previo](../target/probraw-0.4.4-rust-fuentes-informes-qa-igxmsqw9.zip). La sonda se construye aparte. Configurar las bibliotecas de Qt del sistema correspondiente y seleccionar los binarios antiguos para la prueba anterior y los actuales para la última.

```text
python rust/archivo_visor/sonda.py PRIVADO/sonda_anterior ANTERIOR
python rust/archivo_visor/sonda.py PRIVADO/sonda_actual
python rust/archivo_visor/probar.py PRIVADO/datos PRIVADO/beta
python rust/archivo_visor/probar.py PRIVADO/datos PRIVADO/anterior PRIVADO/sonda_anterior
python rust/archivo_visor/probar.py PRIVADO/datos PRIVADO/actual PRIVADO/sonda_actual
```

Para la interacción real del paquete, ejecutar la última orden de abajo solo en Ubuntu con Xvfb, xdotool y PySide6. Repetir con cada ejecutable en una carpeta de salida nueva. Para los controles de escritorio en Ubuntu, añadir el directorio `qt/lib` de la compilación a `LD_LIBRARY_PATH` durante las pruebas de Cargo.

```text
cargo test --release --features standalone --locked --offline --manifest-path rust/desktop/Cargo.toml
cargo test --release --features standalone --locked --offline --manifest-path rust/desktop/Cargo.toml -- --ignored
python rust/archivo_visor/paquete_x11.py PAQUETE/probraw-ui PRIVADO/x11
```

Para repetir la revisión visual usar [diseno.py](../mandos/diseno.py) con el escritorio anterior y `--sizes 1800x1020 1440x900 1366x768 1280x700`. Preparar [la sonda de zoom](../muestras_panel/sonda_zoom.py) y ejecutar [visual.py](../lecturas_lab/visual.py) con las alturas de comparación de cada plataforma. El control de Lab devuelve 1 con 68 diferencias por sistema. Para comprobar el HTML, ejecutar [el recorrido de Playwright](../informes_qa/navegador.js) sobre el comparador servido en la interfaz local.
