# ProbRAW 0.4.4 · Iluminantes y cuentagotas neutro

**16 de diciembre de 2026 · Migración en validación.** En Windows x64 y Ubuntu 22.04 amd64 sobre WSL2 coinciden con Python los 21 estados del recorrido de color y los 21 de su variante con teclado. Se verificaron los originales y el TIFF de 16 bits, el texto del informe y las firmas de ambos programas. La comparación estricta de la aplicación permanece abierta.

[Paquetes](../README.md) · [Comparador local de 477 parejas](../target/blanco-qq49_1b0/ProbRAW-blanco.html) · [Huellas](paquetes.sha256) · [Funciones declaradas](../migration/matriz.html) · [Revisión de entradas](../entradas/RESULTADO.md)

## Trabajo realizado

Se aplicó el método de [Craft Anything](https://github.com/storytold/craft-anything/blob/44e20e77260cdfd717e6b3e070876cf05fb4c7dd/README.es.md) al recorrido de [Color y contraste del manual](../../docs/MANUAL_USUARIO.es.md). El contrato de [Rust Anything](https://github.com/erkamyaman/rust-anything) exige conservar las diferencias reales de bytes y de pantalla. Se ejecutó primero el ensayo sobre la versión anterior y después sobre la modificación. Las comprobaciones de interfaz usan la misma biblioteca Qt 6.11.0 por sistema y escala 1. Los procesos de la aplicación autónoma usan Rust y el adaptador C++ de Qt Widgets. Las herramientas de construcción, comparación y referencia sí utilizan Python.

La versión anterior solo ofrecía D50. El paso era de 1 K, el restablecimiento modificaba la exposición y el cuentagotas usaba un solo píxel. El TIFF final difería en los dos sistemas. Permanecen las mediciones de [Windows](results/windows/anterior.json) y [Ubuntu](results/linux/anterior.json).

- [Controles](../desktop/src/editor/white.rs). Ocho iluminantes, paso de 50 K, matiz decimal y restablecimiento independiente de las correcciones de luz. Al pasar de D75 a Personalizado se mantiene la temperatura previa. El restablecimiento devuelve el blanco a D50, anula intensidad y saturación y conserva −0,65 EV y +0,17 de contraste en la prueba.
- [Muestreo](../desktop/src/adjustments/neutral.rs). La zona se recorta en los bordes. Se descartan valores no finitos, oscuros y saturados. La mediana por canal se calcula sobre la vista previa decodificada, después de la exposición y la curva de la receta, antes de los ajustes manuales. La búsqueda de temperatura y matiz se hace en dos pasos. Un error de muestra deja activo el cuentagotas.
- [Vista previa](../desktop/src/editor/tone_histogram.rs). La interpolación por área parte de los valores decodificados. En el ensayo interactivo se pasa de 720 × 480 a 560 × 373 y se vuelve a la fuente para medir o exportar. Los coeficientes del blanco cálido se contrastan con los valores binarios de la referencia. La caché de navegación comprueba la ruta, huella del original, receta y espacio de color.
- [Interacción](../desktop/src/edit_tools.inc). La imagen se mantiene en su posición al cambiar los controles de blanco. Se conservan el estado del botón, la indicación de la herramienta y el texto de las lecturas. El ajuste queda en la mochila de la fotografía y se recupera al volver a seleccionarla.

## Ensayos de color

Se crea una carta DNG Bayer, un TIFF con zonas de color, un píxel saturado y parches inválidos. El recorrido incluye las dos fotografías, la vuelta al DNG y la acción de aplicar ajustes a la selección. Los clics en gris y cálido envían eventos reales de ratón a los controles de Qt en memoria. Los demás puntos se inyectan en el controlador para comprobar las coordenadas límite. La variante con teclado envía pulsación y liberación de la flecha arriba al campo con foco. Los datos se generaron para las pruebas.

| Muestra | Píxeles válidos | RGB mostrado | Temperatura | Matiz |
| --- | ---: | --- | ---: | ---: |
| Gris con un píxel saturado | 360 | 101, 93, 82 | 4.540 K | −1,6 |
| Esquina del TIFF | 100 | 74, 82, 95 | 5.720 K | +3,8 |
| Coordenadas con medio píxel | 361 | 101, 93, 82 | 4.540 K | −1,6 |
| Neutro del DNG | 361 | 146, 146, 147 | 5.020 K | +1,2 |
| Cálido del DNG | 361 | 63, 52, 42 | 4.170 K | −22,4 |

| Comprobación | Windows | Ubuntu |
| --- | ---: | ---: |
| Estados iguales al usar el paso programático | [21/21](results/windows/final.json) | [21/21](results/linux/final.json) |
| Estados iguales con teclado | [21/21](results/windows/teclas.json) | [21/21](results/linux/teclas.json) |
| Panel con paso programático, RGB idéntico | 18/21 | 18/21 |
| Panel con teclado, RGB idéntico | 21/21 | 21/21 |
| Ventanas completas, paso programático y relojes propios | 1/21 | 4/21 |
| Ventanas completas, teclado y relojes propios | 1/21 | 3/21 |
| Ventanas completas con teclado y duración común | 21/21 | 21/21 |
| TIFF final idéntico en las dos ejecuciones directas | 2/2 | 2/2 |
| Informes de selección idénticos en las dos ejecuciones directas | 2/2 | 2/2 |
| Pruebas firmadas válidas frente al RAW y TIFF | 4/4 | 4/4 |
| Pruebas firmadas idénticas con horas propias | 0/2 | 0/2 |
| Pruebas firmadas idénticas al compartir la hora de firma | 1/1 | 1/1 |

Se compara cada plataforma con su referencia local. Los SHA-256 del TIFF RGB de 720 × 480 son `ae0aeca5f1b0c819c599ddf265ce484483c7caf8770c5e7f5316ddb1fd5b8c39` en Windows y `8e46cfb2363ac5cb1fbe8b5ed522dd7405951f25963dbab569a75f766206babc` en Ubuntu. El informe se compara antes de sustituirlo por su huella y longitud para omitir rutas privadas. Cada firma se valida con `verify-proof`, el original y su TIFF. Se usa una identidad local desechable y la dirección de sellado se limita al equipo de pruebas.

**Diferencias abiertas.** Al llamar al paso de temperatura sin enfocar el campo, en «subir», «matiz» y «flash» cambia una columna de 16 píxeles en Windows y 14 en Ubuntu, justo en el cursor de la selección de texto. Coinciden los valores, los estados de foco y el intervalo de selección. La prueba con foco conserva los 21 paneles. En las capturas completas también cambia la duración del ajuste. De los 21 archivos de ajustes observados por ejecución directa, el inicial coincide. Los demás difieren en `updated_at` y, al exportar, también en `outputs[0].rendered_at`. En las pruebas de firma difieren `generated_at_utc`, la huella firmada y el valor de la firma.

Se conserva una tercera ejecución de Python que usa la duración observada en Rust y la hora de su firma. Se comparan capturas completas, sin recortar el contador ni sustituir píxeles. Es una prueba independiente que permite aislar el efecto del reloj. Las ejecuciones directas conservan los tiempos y resultados originales. El verificador estricto cuenta las discrepancias.

## Comprobaciones de regresión

El comparador contiene 477 parejas. Hay 368 idénticas en RGB. Incluye las repeticiones de control. Las 109 discrepancias comprenden 75 ventanas de color, 6 paneles, 18 capturas de navegación y 10 capturas de zoom en X11.

- Los 72 pares de escritorio a tres tamaños, incluidas las tres pestañas principales, y los 46 de aplicación y Ctrl+R en X11 coinciden. El zoom en X11 compara otras 11 vistas. Diez cambian en las cifras del tiempo de ajuste.
- Los recorridos de navegación y selección en ambos sentidos conservan cuatro TIFF y dos informes idénticos por sistema. Se registran tanto la [primera ejecución de Windows](results/windows/primer_intento.json) como la [repetición](results/windows/normal.json). En el primer control de tiempos la referencia mostró «-- ms» en tres estados. Al repetir, el tiempo común produjo las mismas ventanas.
- Pasaron 92 pruebas del escritorio en Windows y 93 en Ubuntu, 46 de consola y 5 de carta en cada sistema, además de Clippy. Los ensayos de consola dieron 40/40 en cada plataforma, incluidos 20 errores esperados. La verificación con el NEF de 8.288 × 5.520 cotejó cuatro archivos por sistema. [Detalle Windows](results/windows/checks.json) · [Detalle Ubuntu](results/linux/checks.json).
- El ZIP de Windows contiene 678 archivos verificados. Se comprobó la estructura del instalador Inno Setup sin ejecutarlo en el sistema del usuario. En Ubuntu se revisaron las 208 entradas del paquete y se realizaron dos ciclos de instalación, reinstalación, retirada y purga en entornos aislados.
- Queda la validación en macOS, en escritorios físicos y en funciones sin cobertura suficiente. Rust Anything sigue indicando 1.288 obligaciones pendientes en Windows y 1.289 en Ubuntu. Son entradas de inventario, no una cuenta de fallos funcionales. Se conservan los [contratos instrumentados de la etapa previa](../contratos/README.md). Persisten las discrepancias de los nombres Unicode en Windows, los nombres con guion inicial, avisos de la referencia y rutas de diagnóstico de C2PA. AMaZE da resultado positivo en Windows y devuelve `missing_gpl3` y código 2 en Ubuntu, igual que en Python.

## Comprobación reproducible

1. Extraer las [fuentes de esta compilación](../target/probraw-0.4.4-rust-fuentes-qq49_1b0.zip) y colocar los cuatro paquetes y el HTML del [manifiesto](paquetes.sha256) en `rust/target/blanco-qq49_1b0/`. El verificador contrasta los archivos, los registros, el inventario de binarios y todos los PNG del comparador. La segunda orden devuelve 1 mientras haya discrepancias o falten plataformas.

```text
python rust/blanco/comprobar.py --packages
python rust/blanco/comprobar.py --strict
```

2. Para regenerar los ensayos, seguir la [preparación de Windows y Ubuntu](../monitor/REPRODUCIR.md). Compilar con las dependencias nativas, incluido el SDK Qt. En Ubuntu añadir `--bundle-qt` a la primera orden. Definir `PROBRAW_NATIVE_CLI` y `PROBRAW_NATIVE_GUI` con las rutas absolutas de los dos ejecutables obtenidos. Activar `PROBRAW_NATIVE_ONLY=1`, `QT_QPA_PLATFORM=offscreen`, `ICC_DETERMINISTIC=1`, `PROBRAW_QA_VISOR=1`, `PYTHONPATH=src` y `C2PA_TIMESTAMP_URL=http://127.0.0.1:1/stamp`. Usar el entorno Python de referencia y directorios de resultados nuevos.

```text
python rust/build_local.py --standalone --nef
python rust/blanco/compilar.py
python rust/blanco/color.py rust/target/control-blanco
python rust/blanco/color.py --keyboard rust/target/control-blanco-teclas
```

3. La sonda se construye en una copia temporal. La aplicación distribuida queda intacta. Las dos órdenes de comparación guardan `color.json`, las capturas y las salidas directas, y devuelven 1 ante cualquier desigualdad. El control de teclado repite el recorrido con la hora de firma y los tiempos de ajuste comunes. Las rutas, los relojes y las claves de prueba cambian en cada ejecución. El [comparador](comparar.py) utiliza las capturas originales de ambas plataformas, con Ubuntu bajo `ubuntu/` y las huellas de esta edición. El HTML distribuido ya incorpora los PNG.
