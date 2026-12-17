# ProbRAW 0.4.4 · Análisis funcional de la migración a Rust

**14 de diciembre de 2026 · Estado de verificación · Sustitución de Python desaconsejada**

[Consultar la matriz de acciones y resultados](matriz.html) · [Repetir los ensayos](REPRODUCIR.md) · [Comprobar las huellas](SHA256SUMS)

El revelado científico de la muestra NEF coincide con Python. **El flujo de trabajo completo todavía puede producir una imagen con ajustes ajenos y entregar un TIFF sin el ICC elegido.** Además, la interfaz permite preparar una cola que no puede procesar ni generar el perfil de sesión a partir de la carta. Estos cuatro hallazgos impiden aceptar el escritorio como sustituto de la referencia.

La conclusión se refiere a las compilaciones locales ensayadas en Windows y Linux bajo WSL2. Se mantiene Python para reproducir el comportamiento original y los flujos que dependen de él. La propia [declaración de alcance de ProbRAW](../../README.es.md#L17) sitúa la versión 0.4.4 en pruebas controladas. Una coincidencia de archivos tampoco acredita por sí sola la exactitud de una medición de color.

## Decisión por objetivo

| Objetivo declarado | Evidencia que sí se obtuvo | Condición que falta para aceptarlo |
| --- | --- | --- |
| Revelado repetible por fotografía | El NEF científico produjo el mismo TIFF lineal y la misma auditoría en ambos motores | Recuperar y guardar cada mochila, aislar ajustes, igualar balance de cámara y demás recetas RAW |
| Color sin carta | El visor de TIFF reaccionó al espacio elegido. El lote genérico de referencia produjo un TIFF con ICC | Incorporar el perfil elegido al TIFF final y mostrar correctamente el NEF |
| Color con carta | Esquinas manuales, parches, receta calibrada y casos controlados de ArgyllCMS | Completar el circuito desde una carta válida en RAW o DNG hasta el derivado con ICC |
| Procedencia revisable | Se verificaron Proof, intentos de alteración, lectura C2PA y lotes TIFF acotados | Procesar la cola con los ajustes de cada foto, comprobar firmas y comprobar todos los entregables juntos |
| Inspección y medida | Diagnósticos, selección de región y comparación de informes | Lecturas Lab en píxel real, conjuntos y ΔE, gamut, MTF, caché 1:1 y monitor físico |
| Conservación de flujos y formatos | Se ejercitaron sesiones y colisiones de nombres. Los archivos de entrada comprobados conservaron su contenido | Ampliar formatos, diálogos, configuración, persistencia, errores, actualización y plataformas |

## Cuatro bloqueos reproducibles

### F1 · Se omiten ajustes guardados y se hereda la exposición anterior

El [manual sobre mochilas](../../docs/MANUAL_USUARIO.es.md#L80) especifica que cada RAW recupera sus ajustes y que una foto sin mochila vuelve al estado neutro. También lo exige la [prueba original de selección](../../tests/test_gui_session_paths.py#L6229).

Se crearon dos copias del mismo NEF con nombres distintos para mantener constante el contenido. Se hizo una pasada sin mochilas y otra con una mochila válida para la primera copia, escrita con la API original. En Rust se había ajustado un TIFF a −1,25 EV y sRGB antes de abrir las copias.

| Paso | Resultado esperado | Observado en Rust en ambos sistemas |
| --- | --- | --- |
| Abrir la primera copia con mochila | +0,85 EV, la exposición guardada | −1,25 EV, valor del TIFF anterior |
| Abrirla en la pasada sin mochila | 0 EV | −1,25 EV |
| Ajustar la primera a +0,65 EV y seleccionar la segunda sin mochila | 0 EV, balance de cámara y ProPhoto RGB | +0,65 EV, multiplicadores 1, 1, 1, 1 y sRGB |
| Comprobar el directorio en la pasada sin mochilas | Mochila propia para la foto editada | No apareció al cambiar de archivo |

En Python se comprobaron los controles tras la selección, antes del revelado diferido. En la primera foto se recuperaron +0,85 EV, nitidez 55, brillo 31 y contraste 22. En la segunda se obtuvieron ceros, balance de cámara y ProPhoto RGB. En Rust se completó la carga. La [apertura del editor](../desktop/src/editor.rs#L343) clona la receta vigente si no se pasa otra. La [lectura de un identificador para la cola](../desktop/src/session.rs#L273) no restablece el editor.

**Prueba de cierre.** Alternar fotografías con mochila completa, parcial y ausente. Editar, esperar al guardado, cerrar, reabrir y exportar en orden inverso. Contrastar receta, ICC, ajustes visuales, recorte, historial y derivados de cada archivo con la referencia.

Evidencia de [Python en Windows](results/Windows/reference.json), [Python en Linux](results/Linux/reference.json), [Rust con mochila en Windows](results/Windows/desktop-seeded.json) y [Rust con mochila en Linux](results/Linux/desktop-seeded.json).

### F2 · El TIFF de la imagen activa pierde el perfil de color

El [criterio de salida](../../docs/MANUAL_USUARIO.es.md#L97) exige un ICC real incrustado sin carta. Se accionó el botón de exportación individual y se aceptó el diálogo de archivo de Qt. La comprobación examinó el archivo escrito, incluida la etiqueta TIFF 34675, los canales, las dimensiones y la huella SHA-256.

| Original | Al alternar ProPhoto RGB y sRGB | Resultado de las dos exportaciones por original |
| --- | --- | --- |
| Carta TIFF 720 × 480 | Cambiaron la imagen de pantalla y la señal del histograma | Ambas RGB de 16 bits, sin ICC, misma huella `9e8f73d43e92…` |
| NEF 8.288 × 5.520 | Ambos búferes permanecieron iguales | Ambas RGB de 16 bits, sin ICC, misma huella `dc8a7643c925…` |

El control de exposición a −1,25 EV sí cambió la huella del TIFF de la carta a `be80db1075f5…`. En el lote genérico de Python se confirmó el ICC en el TIFF final y su ausencia en el lineal de auditoría. La exigencia de ICC se refiere al **derivado final**. La exportación individual de Rust usa [develop con una receta](../desktop/src/editor.rs#L758). El [selector de espacio del visor](../desktop/src/editor.rs#L559) solo interviene con TIFF y PNG. El perfil de imagen y el perfil de monitor tienen funciones diferentes.

**Prueba de cierre.** Exportar desde el escritorio y la cola en sRGB, Adobe RGB y ProPhoto RGB y con ICC de sesión. Verificar el perfil concreto, las muestras de píxel, el TIFF completo y la auditoría respecto al flujo final de Python. Variar el perfil de monitor sin alterar los archivos ni el histograma de análisis.

Se conservan las huellas completas y la lista de archivos de [Windows](results/Windows/desktop-probe.json) y [Linux](results/Linux/desktop-probe.json).

### F3 · La cola admite imágenes y no permite procesarlas

Tras añadir la imagen apareció una fila. El botón **Revelar cola** siguió deshabilitado. La causa es explícita en [la construcción de la cola](../desktop/src/widgets.cpp#L684) y en [las acciones por selección y carpeta](../desktop/src/widgets.cpp#L1520). El [manual](../../docs/MANUAL_USUARIO.es.md#L520) exige usar el perfil propio de cada imagen y registrar el progreso y el resultado.

Por consola se reprodujeron lotes TIFF en serie con perfil y claves explícitos, sin C2PA. El lote RAW, el genérico sin perfil explícito, la compresión JPEG y dos trabajadores necesitaron Python. El [escritorio fuerza el modo nativo](../desktop/src/editor.rs#L750). La posibilidad de delegar desde la consola no resuelve el bloqueo del botón.

**Prueba de cierre.** Procesar desde la interfaz una selección mixta, una carpeta y una cola reabierta, con perfiles distintos, un destino ocupado y un archivo defectuoso. Verificar estados, reintento, cancelación, versiones de nombre, TIFF, auditoría, mochila, Proof y manifiesto. Verificar C2PA cuando esté activado.

### F4 · El perfilado con carta no llega al resultado final

La interfaz mantiene [inactivas las acciones de referencia y generación de ICC](../desktop/src/widgets.cpp#L1303). La consola resolvió la geometría manual y el muestreo de la carta sintética. La detección automática de esa misma carta se delegó. El NEF disponible no constituye una captura válida de calibración. Python lo rechazó por saturación de un parche neutro y la ruta exclusivamente nativa devolvió 125.

El rechazo de un directorio con solo TIFF como fuente de perfilado de cámara concuerda con la [restricción a RAW o DNG](../../docs/MANUAL_USUARIO.es.md#L215). La [ayuda de la consola](../../src/probraw/cli.py#L212) es ambigua al admitir la expresión «RAW/imagen». La carta sintética sirve para comprobar algoritmos aislados.

**Prueba de cierre.** Tomar una serie de referencias reales válidas con sus valores conocidos, repetir marcado manual y automático, revisar zonas de lectura, parches excluidos y diagnósticos. Generar el ICC en frío y con caché, aplicarlo, comparar los derivados y rechazar las capturas fuera de criterio. DCP queda fuera del alcance declarado de la serie 0.4.

## Resultados de ejecución

Se contrastó la referencia Python del commit `ec38bcf8cd220bcbe6ed025a5c147c5bb5ebe0f8` con el trabajo Rust local. Los identificadores de cada ejecutable ensayado constan en los JSON. La carpeta Rust está fuera del commit de referencia.

| Medida | Windows x86-64 | Ubuntu 22.04 x86-64 bajo WSL2 |
| --- | ---: | ---: |
| Batería Python, 560 pruebas por entorno | 559 pasan, 1 omitida | 557 pasan, 2 omitidas, 1 fallo |
| De ellas, pruebas de interfaz Python | 275 pasan | 274 pasan, 1 omitida |
| Baterías dirigidas de comparación | 14 de 14 terminan con éxito | 14 de 14 terminan con éxito |
| Escenarios nativos con éxito idéntico | 16 | 14 |
| Escenarios nativos con el mismo error esperado | 1 | 2 |
| Escenarios nativos con diferencias de bytes | 2 | 3 |
| Escenarios que piden Python, código 125 | 9 | 9 |
| Total de escenarios nativos adicionales | 28 | 28 |

Las 14 baterías y los 28 escenarios se solapan en funciones. Los resultados describen ensayos concretos, sin extrapolarlos a un porcentaje de aplicación terminada. En Linux la [prueba de actualización](../../tests/test_update.py#L29) suministra exclusivamente un instalador de Windows y espera que Linux lo elija. El [selector](../../src/probraw/update.py#L181) discrimina por plataforma. La prueba falló con datos simulados. Se desconoce el resultado de una actualización real.

**Qué pasó en las baterías dirigidas.** Se compararon 40 casos de consola, incluidos 20 errores, 190 diagnósticos y ayudas, 42 casos de lectura y exportación y 40 archivos o búferes de escritorio en diez grupos. Se comprobaron seis escenarios de sesión, cinco informes de inspector, 19 validaciones ICC, 11 casos de construcción de perfiles con intercambio de caché, nueve lotes, 62 casos de Proof y dos pares de claves temporales. Se verificaron 23 casos C2PA en Windows y 22 en Linux. La batería de metadatos contempla dos derivaciones antes de escribir. Se verificó la reversión de los 22 comandos.

La prueba del NEF con receta científica igualó código, salidas de consola, TIFF y auditoría sin intérprete en la ruta de búsqueda nativa. La huella de ambos archivos fue `8fda6121e46938ee5b71f464db286d7260f9ab06f7c8254ddc8acffebcb2df5d`. El caso de colisión produjo `kept_v003.tiff` y `kept-audit_v002.tiff`. Los ensayos de entrada no encontraron cambios de contenido en los originales comprobados.

[Resultados de Python en Windows](results/Windows/python.json) · [Python en Linux](results/Linux/python.json) · [Baterías en Windows](results/Windows/battery.json) · [Baterías en Linux](results/Linux/battery.json) · [Escenarios en Windows](results/Windows/paths.json) · [Escenarios en Linux](results/Linux/paths.json)

### Combinaciones que aún necesitan Python

| Escenarios de la batería de 28 | Código Python | Código nativo |
| --- | ---: | ---: |
| Carta automática, NEF con AHD, NEF con balance de cámara | 0 | 125 |
| Lote genérico sRGB, compresión JPEG, dos trabajadores, lote NEF | 0 | 125 |
| Perfilado con NEF no válido como carta, TIFF truncado | 2 | 125 |

En estos nueve casos la ejecución nativa se detuvo sin crear salidas en el directorio de trabajo. Se repitieron permitiendo la delegación y se añadió una receta inválida sobre el NEF. Ese décimo ensayo pide Python para emitir el error 2. Aplicar el mismo método de demosaico inválido a un TIFF ya revelado sí había producido código 0 en ambos programas.

**Con delegación**, las diez llamadas recuperaron el código de salida de Python por plataforma. En la primera serie ampliada se igualaron íntegramente 6 de 10 en Windows y 7 de 10 en Linux. Los cuatro lotes conservaron los bytes de los TIFF finales y de auditoría. Las diferencias aparecieron en la salida de consola y los JSON. Una repetición específica de lotes documentó cambios de hora UTC, firma, huella de la carga firmada y huella de Proof del manifiesto. En NEF cambiaron además las fechas de la mochila y el tiempo de modificación de la copia fuente. Algunas ejecuciones próximas coincidieron. Se conserva cada resultado sin eximir campos del cotejo.

[Retorno en Windows](results/Windows/hybrid.json) · [Retorno en Linux](results/Linux/hybrid.json) · [Campos de lotes en Windows](results/Windows/batch-repeat.json) · [Campos de lotes en Linux](results/Linux/batch-repeat.json)

### Diferencias dependientes del entorno

| Cambio observado en ejecución libre | Comprobación de control |
| --- | --- |
| CGATS cambió únicamente en `CREATED` | Con el instante UTC de Rust comprobado dentro del intervalo de ejecución y aplicado al reloj Python, coincidieron 14 TI3 completos y tres errores |
| Metadatos de dos copias con idéntico contenido | Variaron acceso y creación en Windows, acceso y cambio de inodo en Linux. Con el mismo archivo y tiempos controlados, coincidieron los bytes |
| Memoria disponible en Linux | En cuatro lecturas alternas también cambió entre dos ejecuciones de Python. Solo difirió `hardware.available_memory_bytes` en los informes analizados |

Las pruebas controladas ayudan a explicar los cambios. El criterio estricto conserva las diferencias originales hasta su revisión. Las claves y las firmas de ensayo son efímeras. No se ha evaluado una identidad real de firma ni un servicio externo de sellado.

[Controles en Windows](results/Windows/controls.json) · [Controles en Linux](results/Linux/controls.json)

## Cobertura de la interfaz y método

Se aplicó el ciclo de [Craft Anything](https://github.com/storytold/craft-anything/blob/44e20e77260cdfd717e6b3e070876cf05fb4c7dd/README.es.md) a la migración existente. Se estudiaron los objetivos, se construyeron recorridos observables y se compararon las salidas. La fase de verificación permanece abierta. La [tabla de paridad de acciones](https://github.com/storytold/craft-anything/blob/44e20e77260cdfd717e6b3e070876cf05fb4c7dd/crates/ui-egui/tests/headless_parity.rs) se adaptó a Qt, la consola y las pruebas locales de ProbRAW.

- La [matriz](matriz.html) agrupa 34 funciones. Clasifica 32 entradas de menú Python y 35 de Rust. Coinciden literalmente 19 rutas. Las otras 13 de Python y 16 de Rust tienen distinta ubicación, nombre o alcance. Por ejemplo, el restablecimiento de receta aparece como botón en Rust.
- Se inventariaron 86 botones de Rust con 73 rótulos distintos, incluidas repeticiones. Se excluyeron etiquetas vacías, botones de información «i», casillas, selectores de opción y menús contextuales. Un botón deshabilitado por estar en el primer archivo no se contó como defecto. Se verificó en el código la desactivación permanente de las acciones señaladas.
- La clasificación separa ensayo realizado, cobertura parcial, inspección de conexiones, diferencia, función pendiente y bloqueo. Una fila puede relacionar un comando y una acción sin que exista todavía una conexión funcional entre ellos. El [control de cobertura](audit.py) detecta cambios en los comandos registrados y acciones sin clasificar en nuevas capturas.
- En los [paneles nativos](../desktop/src/panels.h#L69) siguen sin poder guardarse o aplicarse perfiles y parte de los ajustes permanece en consulta. La [tira de miniaturas](../desktop/src/widgets.cpp#L922) limita las extensiones a TIFF, PNG y NEF. El manual incluye además otros RAW, DNG y JPEG. Hay diferencias en configuración global, actualización, eliminación de ajustes, recorte, nivelado y medición.

## Límites y criterio de aceptación

Se utilizó un solo NEF real, de 53.979.691 bytes, además de las muestras sintéticas y los casos de error. Las copias sirven para aislar el estado entre fotografías y no amplían la diversidad de cámaras. No hubo DNG real, serie válida de cartas, prueba en macOS, Linux de escritorio independiente, monitor calibrado físico, interacción humana, ensayo de instaladores ni validación de rendimiento sostenido.

Las pruebas del binario original se complementaron con una compilación temporal instrumentada de la misma interfaz para accionar controles y aceptar un diálogo Qt sin mostrar ventanas. La huella de esa copia se registra aparte. Las pruebas sin pantalla no acreditan identidad visual ni usabilidad. El ensayo de construcción ICC con intercambio de caché tampoco garantiza dos ejecuciones independientes idénticas en frío.

Para aceptar la sustitución tienen que cerrarse F1 a F4, completarse los recorridos pendientes, repetirse las pruebas en las plataformas objetivo y revisarse expresamente cada diferencia restante conforme a las [reglas de equivalencia](../RULES.md). Se conservan los programas originales y los lanzadores. No se ha instalado ni publicado una versión nueva.
