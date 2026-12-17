# ProbRAW · Comparación de informes de calidad

17 de diciembre de 2026 · Windows x64 y Ubuntu 22.04 amd64 en WSL2 · **En validación**

[Paquetes y fuentes](../README.md) · [Ver las tres pestañas](../target/informes-qa-igxmsqw9/ProbRAW-comparacion.html) · [Revisión anterior](../teclado_raw/RESULTADO.md) · [Trabajo pendiente](../HANDOFF.md)

La [función del menú Perfil ICC](../../docs/MANUAL_USUARIO.es.md) permite comparar los informes QA de varias sesiones. Rust recupera el resumen de la beta, los estados ordenados, los nombres de las sesiones con la mejor y la peor media de validación, el JSON íntegro, los avisos y el mensaje de estado. El primer archivo devuelto por el selector establece la referencia. Se mantiene la ventana ampliada de Diagnóstico.

## De la carta al informe

Se ejecutaron cuatro sesiones de perfilado en cada sistema. Cada sesión se procesó con Rust, con Python a reloj real y con el control temporal de [auto.py](../validation/auto.py). Las cartas son DNG sintéticos. Se generaron perfiles ICC reales con ArgyllCMS. Se comprobaron por separado los originales, las salidas, los errores y la verificación de Proof en las dos sesiones que produjeron un TIFF.

| Ensayo | Media ΔE00 en Windows | Media ΔE00 en Ubuntu | Decisión de validación | Código |
| --- | ---: | ---: | --- | ---: |
| A · Toma de validación independiente | 2,4423 | 2,4409 | Validada | 0 |
| B · Toma de validación con exposición reducida | 8,4888 | 8,4891 | Rechazada | 2 |
| C · Validación sin muestras aprovechables | Sin media | Sin media | Sin validar | 0 |
| Rechazo durante el entrenamiento | Sin informe | Sin informe | No llega a la comparación | 2 |

Los umbrales de esta prueba son 5 para la media y 10 para el máximo ΔE00. En B también se excede el máximo, 12,1402 en Windows y 12,1426 en Ubuntu. La descripción «Sin validar» de C se conserva incluso con código de salida 0. El resumen excluye C al ordenar por media.

En cada sistema los tres informes de sesión y sus ICC coinciden byte a byte entre Python y Rust. Las medias de Windows y Ubuntu difieren entre sí. En la ejecución directa de las sesiones con TIFF difieren la salida estándar, dos JSON de perfil, la firma Proof y el manifiesto. En Windows difieren también los dos JSON de perfil de ambas sesiones rechazadas. Con los instantes de perfilado y firma compartidos desaparecen las diferencias de esta serie. Las comparaciones directas permanecen disponibles en [Windows](results/windows/perfiles.json) y [Ubuntu](results/linux/perfiles.json).

## Pruebas del menú y de la consola

Se seleccionaron los mismos informes con la acción real «Perfil ICC → Comparar reportes QA…» de la beta y de dos revisiones de Rust. Las sondas usan el selector de Qt, esperan a que se cierre y leen el contenido de los controles. El botón de Diagnóstico se comprobó aparte en Rust.

| Recorrido por sistema | Resultado |
| --- | --- |
| Seis selecciones válidas en el menú | JSON UTF-8, resumen y mensaje de estado idénticos a Python en las seis |
| Cancelar y cinco errores en el menú | Se conserva la última comparación válida. Coinciden los cinco avisos |
| 13 llamadas a la consola | Seis éxitos y siete errores esperados. Coinciden ambos flujos, los códigos y los archivos |
| Vista ampliada de Diagnóstico | El JSON coincide con el del panel y se mantiene la lectura sin edición |

El orden inverso cambia el signo de la diferencia de medias y convierte los tres fallos nuevos en resueltos. El empate a 1,125 conserva el orden de entrada y se representa con 1,12. Sin medias de validación se omite la clasificación. La matriz incluye una media escrita como texto, un único archivo, un JSON mal formado, una lista en la raíz, un número donde se esperaba una colección y un archivo vacío. La consola cubre además el archivo inexistente y el directorio usado como informe.

En Windows la revisión anterior de Rust guardaba en el texto mostrado 42 campos de ruta con separadores distintos a Python, sumados los seis resultados. En Ubuntu estos seis textos ya coincidían. Ambas versiones anteriores de Rust abrían el texto en una ventana aparte desde el menú y dejaban el panel sin actualizar. El [cálculo compartido](../qa-rs/src/port.rs) sigue alimentando ambos programas. La [presentación de Rust](../desktop/src/editor/qa.rs) respeta el orden y el formato del escritorio.

| Evidencia | Windows | Ubuntu |
| --- | --- | --- |
| Informes de entrada | [Umbrales y huellas](results/windows/entradas.json) | [Umbrales y huellas](results/linux/entradas.json) |
| Menú | [Beta](results/windows/beta.json) · [Anterior](results/windows/anterior.json) · [Actual](results/windows/actual.json) | [Beta](results/linux/beta.json) · [Anterior](results/linux/anterior.json) · [Actual](results/linux/actual.json) |
| Resultados y diferencias | [Panel](results/windows/comparado.json) · [Consola](results/windows/consola.json) | [Panel](results/linux/comparado.json) · [Consola](results/linux/consola.json) |
| Resumen | [Beta](results/windows/beta/resumen-tres.png) · [Anterior](results/windows/anterior/resumen-tres.png) · [Actual](results/windows/actual/resumen-tres.png) | [Beta](results/linux/beta/resumen-tres.png) · [Anterior](results/linux/anterior/resumen-tres.png) · [Actual](results/linux/actual/resumen-tres.png) |

### Acceso al resultado

En la beta el panel de salida quedaba deshabilitado al no estar activa la generación de ICC. La prueba de teclado no conseguía seleccionar el texto. En Rust se puede seleccionar el informe y copiarlo sin activar esa función ni cambiar de perfil. Cuando el panel de calibración está abierto, se desplaza al resultado. Las tres comprobaciones de selección por sistema recuperan el texto íntegro. Se conserva esta mejora para revisión.

En las seis comparaciones del resumen coinciden todos los píxeles de los 324 px de ancho comunes, a escala real. La superficie adicional de Python hasta 520 px en Windows o 597 px en Ubuntu contiene solo el fondo. Se mantienen las dimensiones originales de los PNG.

En Ubuntu se ejecutó también el paquete sin instrumentación en X11 aislado. Se seleccionaron [tres informes](results/linux/qa/entradas.png), se copió el [resultado](results/linux/qa/tres.png), se [canceló otra selección](results/linux/qa/cancelar.png) y se provocó el [aviso de un único informe](results/linux/qa/uno.png). Las tres copias del texto coinciden con los 8.973 caracteres de la comparación de Python. Los informes de entrada no cambiaron. [Registro de la prueba](results/linux/qa/registros.json).

## Validación de la distribución

Se recompiló el escritorio y se conservó la consola con su misma huella. Pasaron 148 pruebas ordinarias en [Windows](results/windows/escritorio.json) y 150 en [Ubuntu](results/linux/escritorio.json), más dos con un NEF real por sistema y Clippy. La compilación autónoma superó 40 casos de consola, ocho grupos de cuatro archivos idénticos y seis escenarios de sesión en cada sistema. Se verificaron ZIP, TAR.GZ, el bloque de datos de Inno Setup y el DEB en dos raíces aisladas. La aplicación funciona sin delegación en Python en estos ensayos. Python sigue como referencia temporal y herramienta de prueba.

La extracción de las fuentes anteriores reveló que faltaban las grabaciones de los 40 casos de consola. Se han conservado 190 archivos por plataforma. Difieren 51 entre sistemas. El [archivo de grabaciones](casos.zip) guarda 161 contenidos distintos identificados por SHA-256. [Windows](casos-windows.sha256) · [Linux](casos-linux.sha256). El [verificador](../fixtures/check_native.py) usa el directorio local si existe. Si falta, lee las grabaciones del sistema actual en una carpeta temporal y las elimina al finalizar. No se regenera la referencia a partir del propio ejecutable.

Se capturaron de nuevo las tres pestañas a cuatro tamaños por sistema. Los dos escritorios de Rust coinciden en las posiciones de los 25 controles en cada prueba emparejada. Frente a la beta coinciden 22. Restituir las dimensiones de los otros tres volvería a ocultar acciones de RAW. Se mantienen las 17 diferencias por tamaño al cambiar la referencia de color, documentadas en [Muestras](../lecturas_lab/RESULTADO.md). En las 96 parejas coincide el área de imagen medida y en 16 coincide la ventana completa. [Playwright](results/navegador.json) recorrió las 96 parejas ajustadas y a escala real en dos tamaños de navegador. Las demás galerías mantienen sus capturas históricas.

Siguen pendientes la aceptación explícita de las diferencias, las pruebas físicas, más cámaras y combinaciones de archivos. La validación de macOS permanece aplazada y se excluye del resultado de esta fase. No se han instalado ni publicado estos paquetes en los sistemas de uso.

## Compilación desde el ZIP

La primera reconstrucción desde el ZIP sin fotografías privadas se detuvo después de pasar la consola y el escritorio. El verificador de independencia exigía siempre el NEF, incluso sin solicitar esa opción. Se corrigió el [verificador](../revelado/independent.py) y se conservó el ensayo fotográfico. La compilación autónoma prueba siempre la [carta sintética](../functional/closure/sensor.py) de 720 × 480 píxeles. Si está disponible el NEF, se prueba también. Con `--nef` se exige el original antes de compilar. Si falta, la orden devuelve 2. Las pruebas retiran el intérprete de la ruta de búsqueda de la consola, comprueban el rechazo de la ruta antigua en los 23 comandos y exigen el código 125 sin escritura al quitar las bibliotecas del paquete.

Usar carpetas de extracción nuevas y las [dependencias de desarrollo](../distribucion/REPRODUCIR.md). Preparar las bibliotecas nativas con `python rust/build_native_deps.py` o indicar su directorio mediante `PROBRAW_NATIVE_DEPS` y el de JPEG mediante `PROBRAW_JPEG_BUILD`. Desde la raíz extraída ejecutar la orden del sistema.

| Entorno | Compilación de consola y escritorio sin fotografía privada |
| --- | --- |
| Windows x64 | `python rust/build_local.py --standalone` |
| Ubuntu 22.04 amd64 | `python rust/build_local.py --standalone --bundle-qt` |

Para repetir solo la prueba de independencia sobre un paquete, ejecutar `python rust/revelado/independent.py EJECUTABLE_CONSOLA`. En una copia que contenga `testdata/raw/batch/AMG_20190709_TRASIEGO_0004.NEF` se puede añadir `--nef`. No sustituirlo por otra fotografía. Los dos TIFF con receta JSON vacía se verifican por su contenido completo.

| Entrada | SHA-256 del TIFF de referencia en ambos sistemas |
| --- | --- |
| DNG sintético | `f6dc2b5b87ce65ad4c1d69b2e27f94ba716d0321f70c2a3758ed85cf2d169746` |
| NEF original | `8fda6121e46938ee5b71f464db286d7260f9ab06f7c8254ddc8acffebcb2df5d` |

El TIFF de la carta tiene 2.073.824 bytes. La referencia procede de `python -m probraw develop carta.dng --recipe receta.json --out referencia.tiff` con `ICC_DETERMINISTIC=1`. La referencia del NEF figura también en [la prueba de contrato](../app/tests/contract.rs). La validación de una carta sintética no acredita compatibilidad con otras cámaras.

## Comprobación reproducible

Desde la raíz de las fuentes colocar los [archivos de la distribución](paquetes.sha256) en `rust/target/informes-qa-igxmsqw9`. Usar las [dependencias de desarrollo](../distribucion/REPRODUCIR.md) y Python sin optimización.

```text
python rust/informes_qa/comprobar.py --packages
python rust/informes_qa/comprobar.py --strict
python rust/fixtures/check_native.py EJECUTABLE_CONSOLA
python rust/cobertura/comprobar.py
python rust/contratos/comprobar.py
rust-anything obligations . --evidence --json
```

La comprobación de integridad devuelve 0. La comprobación estricta devuelve 1 por las diferencias abiertas. Los registros históricos de cobertura mantienen el alcance de su fecha. El inventario de 1.306 identificadores describe las funciones y obligaciones detectadas en el proyecto.

Para repetir la prueba, usar directorios nuevos y privados, con `QT_QPA_PLATFORM=offscreen`, `PROBRAW_QA_VISOR=1`, `PROBRAW_NATIVE_GUI`, `PROBRAW_NATIVE_CLI` y las bibliotecas de la compilación que se vaya a probar. ANTERIOR es el [ZIP de fuentes previo](../target/probraw-0.4.4-rust-fuentes-teclado-raw-9pc8kxdq.zip). Usar los binarios anteriores con la sonda anterior y los nuevos con la sonda actual. Los archivos de configuración y las identidades de ensayo se mantienen fuera de las fuentes.

```text
python rust/validation/auto.py PRIVADO/perfiles --only held_out validation_failure inconclusive training_rejection
python rust/informes_qa/casos.py PRIVADO/datos PRIVADO/consola PRIVADO/perfiles
python rust/informes_qa/sonda.py PRIVADO/sonda_anterior ANTERIOR
python rust/informes_qa/sonda.py PRIVADO/sonda_actual
python rust/informes_qa/probar.py PRIVADO/datos PRIVADO/beta
python rust/informes_qa/probar.py PRIVADO/datos PRIVADO/anterior PRIVADO/sonda_anterior
python rust/informes_qa/probar.py PRIVADO/datos PRIVADO/actual PRIVADO/sonda_actual
python rust/informes_qa/comparar.py PRIVADO/beta PRIVADO/anterior PRIVADO/actual PRIVADO/consola PRIVADO/comparado.json
```

En Ubuntu, con Xvfb y xdotool, emplear el ejecutable extraído del paquete y repetir las [pruebas anteriores de teclado y nitidez](../teclado_raw/RESULTADO.md#comprobación-reproducible).

```text
python rust/informes_qa/paquete_x11.py PAQUETE/probraw-ui PRIVADO/x11 PRIVADO/datos/Ensayo/Comparación
```

Para revisar el comparador visual, ejecutar [navegador.js](navegador.js) mediante `playwright-cli run-code --filename` sobre el HTML servido localmente en un navegador de prueba. Las medidas originales se conservan en [Windows](results/windows/visual.json) y [Ubuntu](results/linux/visual.json).
