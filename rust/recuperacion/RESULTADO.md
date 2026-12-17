# ProbRAW 0.4.4 · Recuperación de los ajustes

16 de diciembre de 2026 · [Inventario funcional](../estado/cobertura.html) · [Aplicaciones e instaladores](../README.md) · [Comparador de ventanas](../target/recuperacion-63kq_dq0/ProbRAW-recuperacion.html) · [Fuentes y pruebas](../target/probraw-0.4.4-rust-fuentes-63kq_dq0.zip) · [SHA-256](paquetes.sha256)

## Qué se ha corregido

Después de editar dos fotos y volver a abrir la sesión, la [versión anterior](../paralelismo/RESULTADO.md) mostraba valores antiguos de nitidez, ruido de color, aberración cromática azul, brillo, contraste y saturación. Por ejemplo, la segunda toma se guardaba con la nitidez a 67 y el panel volvía a 0. La mochila de la fotografía sí conservaba los valores. Volver a seleccionarla los recuperaba. Era posible obtener el TIFF correcto y seguir viendo valores erróneos antes de elegir una foto.

El [editor de Rust](../desktop/src/editor.rs) guarda en la sesión el estado de los paneles y la receta de la misma fotografía. Durante el intervalo de carga toma los controles de la miniatura seleccionada. El guardado automático actualiza la sesión después de escribir la mochila RAW. Si falla esa escritura, la sesión conserva los valores anteriores. El guardado de notas sin selección mantiene los ajustes. Abrir un TIFF sin editar fuera de la tira conserva los ajustes de una sesión anterior.

## Resultados comparados

Se reprodujo el fallo en Windows x64 y Ubuntu 22.04 x64 en WSL2. En cada entorno se usaron dos procesos sucesivos de la referencia y dos del escritorio instrumentado. Los tres archivos de la sesión son copias de un mismo DNG sintético. Se editaron las dos primeras fotos de manera distinta, se guardó y se reabrió. En el segundo proceso se reveló la segunda, después la primera y por último la tercera sin editar. Se comprobó la integridad de los originales y del TIFF existente. El ensayo se hizo fuera de pantalla y con perfiles temporales. Las claves de ensayo permanecen fuera de la distribución.

| Medición | [Windows](results/windows/sesion.json) | [Ubuntu](results/linux/sesion.json) |
| --- | ---: | ---: |
| Controles distintos al reabrir antes del cambio | [6](results/windows/antes.json) | [6](results/linux/antes.json) |
| Controles distintos al reabrir después del cambio | 0 | 0 |
| Pasos con los mismos 26 controles visibles | 14/14 | 14/14 |
| Pasos con diferencias de contenido en sesión aparte de las fechas, antes y después | 7 → 0 | 7 → 0 |
| Documentos de sesión completos idénticos a reloj real | 0/14 | 0/14 |
| TIFF de 16 bits idénticos y textos de informe idénticos | 3 + 3 | 3 + 3 |
| Proof verificados con el TIFF y el DNG, por implementación | 3/3 | 3/3 |
| Ventanas de este recorrido idénticas a 1440 × 960 | 5/14 | 5/14 |
| Vistas estables de las tres pestañas a tres tamaños | 36/36 | 36/36 |
| Detección de cartas y coordenadas | 13/13 | 13/13 |
| Consola, comparación estricta de código, mensajes y archivos | [87/91](results/windows/diferencias.json) | [87/91](results/linux/diferencias.json) |
| Pruebas de escritorio, consola, cartas y Proof | 107 + 51 + 5 + 6 | 108 + 51 + 5 + 6 |

Las comprobaciones de compilación incluyen dos recetas del NEF real, seis formatos y estados de sesión, herramientas de color, firmas y los 40 casos de consola sin delegación. Los cuatro grupos de pruebas nativas pasaron Clippy. Dos pruebas de escritorio nuevas cubren el guardado con selección pendiente y el rechazo de un original sustituido antes de guardar. La versión de Windows conserva un aviso del enlazador de chart-pixels. Los paquetes portátiles y los instaladores se extrajeron y comprobaron por separado. El DEB completó dos ciclos de instalación, reinstalación, retirada y purga en entornos aislados.

### Diferencias que siguen abiertas

* En los documentos de sesión cambian las fechas de creación y actualización. Las mochilas contienen también el instante del revelado. Los informes del panel coinciden y las firmas se verifican. Los bytes de las firmas emitidas a distinta hora difieren.
* La ventana de reapertura coincide al fijar las mismas dimensiones en ambos programas. En Windows, antes del ajuste de tamaño, Python abrió el segundo proceso a 1440 × 922 y Rust a 1440 × 900. Se conservaron las medidas iniciales. La serie de capturas a 1440 × 960 aplica la misma petición de tamaño a ambas ventanas, sin recortar ni ocultar zonas. En cada plataforma difieren nueve vistas durante la edición, la selección y la exportación. Las diferencias de «dos» y «nueva» abarcan áreas amplias. Queda por determinar su origen.
* Los 91 casos de consola coinciden en códigos de salida y salida de error. Cambian las rutas de check-c2pa, la fecha de CGATS y el guardado de la política de rendimiento. La cuarta diferencia afecta al orden de los parámetros C2PA en Windows y a la memoria disponible en Ubuntu. El [inventario de los 34 grupos](../estado/cobertura.html) separa estos resultados de las pruebas de la versión anterior, incluidos los lotes con reloj real y las grabaciones aisladas de Rust Anything.
* Faltan, entre otras comprobaciones, el uso de cámaras distintas y cartas físicas, el monitor calibrado, la instalación de Windows en un equipo limpio, Linux de escritorio y macOS. Ninguna discrepancia ha sido aceptada y Python continúa como referencia temporal.

## Comprobación reproducible

Se aplicó el [método de Craft Anything adaptado al proyecto](../functional/INFORME.md#cobertura-de-la-interfaz-y-método) al inventario y los recorridos. Se reprodujo el fallo, se cotejaron los estados intermedios, se corrigieron los dos modos de guardado y se repitió la prueba completa. El escritorio de Rust se instrumenta en una copia temporal y la prueba de Python acciona los controles originales. La aplicación distribuida se comprueba por separado.

Desde la raíz de la entrega, con Python 3.12 y las [dependencias de ensayo](../monitor/REPRODUCIR.md), colocar los paquetes y el comparador bajo rust/target/recuperacion-63kq_dq0. La comprobación de integridad debe devolver 0. El control estricto devuelve 1 mientras queden diferencias y sistemas sin verificar.

```text
python rust/estado/generar.py --check
python rust/recuperacion/comprobar.py --packages
python rust/recuperacion/comprobar.py --strict
```

Para repetir el ensayo de reapertura, compilar el escritorio y la consola según la [preparación de la revisión anterior](../paralelismo/RESULTADO.md#comprobación-reproducible). Configurar PROBRAW_NATIVE_CLI y PROBRAW_NATIVE_GUI con rutas absolutas. Usar QT_QPA_PLATFORM=offscreen, PROBRAW_NATIVE_ONLY=1, ICC_DETERMINISTIC=1, PYTHONPATH=src y C2PA_TIMESTAMP_URL=http://127.0.0.1:1/stamp. Ejecutar en serie las sondas gráficas que comparten el directorio de compilación. Elegir un destino de ensayo nuevo y privado.

```text
python rust/recuperacion/compilar.py
python rust/recuperacion/probar.py rust/target/ensayo-sesion
python rust/recuperacion/auditar.py rust/target/ensayo-sesion rust/target/sesion-cotejada.json
```

Para contrastar el inventario con las grabaciones locales de cada equipo, generar por separado la salida JSON de `rust-anything obligations . --evidence --json` en la raíz correspondiente y pasar los dos archivos a `python rust/estado/generar.py --check --evidence WINDOWS UBUNTU`. La tabla conserva el identificador, la correspondencia local y los vínculos adicionales sin importar las grabaciones privadas. Las 1.306 entradas incluyen símbolos, opciones, variables, comandos y errores. La ausencia de vínculo no demuestra que la función esté sin implementar.
