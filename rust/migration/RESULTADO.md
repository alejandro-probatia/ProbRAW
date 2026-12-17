# ProbRAW 0.4.4 en Rust · Resultado de migración

14 de diciembre de 2026 · Windows x86-64 y Ubuntu 22.04 x86-64 bajo WSL2

**Se puede probar la aplicación nativa en los dos entornos de compilación. Sigue pendiente la equivalencia estricta para sustituir Python.** En cada entorno se ejecutaron los 28 escenarios principales sin delegación y se obtuvieron los mismos 28 códigos de salida. Coincidieron íntegramente 22 escenarios. En dos variantes adicionales la consola estricta devolvió 125 sin escribir resultados parciales.

[Matriz interactiva de 34 grupos](matriz.html) · [Comparación visual en Windows](results/Windows/comparacion.png) · [Guía de reproducción](REPRODUCIR.md) · [Huellas de los archivos](paquetes.sha256)

## Qué se entrega

- [Escritorio de Windows](../target/local-release-zdjkt6n2/probraw-desktop.exe) y [consola](../target/local-release-zdjkt6n2/probraw-local.exe) en la misma carpeta. [ZIP verificado](../target/probraw-0.4.4-rust-windows-x64-zdjkt6n2.zip) con 29 archivos y el manifiesto.
- [Compilación Linux bajo WSL2](../target/probraw-0.4.4-rust-wsl2-linux-x64-9t203yvd.tar.gz) con ambos ejecutables y el manifiesto. Los [fuentes de escritorio](../desktop/README.md) usan Rust y un adaptador de Qt 6 Widgets en C++. La [consola](../app/src/main.rs) reconoce los 22 subcomandos.
- Son compilaciones locales. Requieren las bibliotecas nativas, perfiles y herramientas del entorno de construcción, entre ellas LibRaw, OpenBLAS, el SDK C2PA, ExifTool y ArgyllCMS. Linux necesita además Qt y sus complementos. Los binarios pueden depender de rutas locales. Los lanzadores de Python se conservan. No se ha instalado ni publicado una versión nueva.

El escritorio pide siempre la ejecución nativa. Para probar la consola en las mismas condiciones, desde la raíz del repositorio en PowerShell se puede usar una sesión de prueba.

```powershell
$env:PROBRAW_NATIVE_ONLY = "1"
& ".\rust\target\local-release-zdjkt6n2\probraw-local.exe" --help
```

Sin esa variable, la consola puede devolver al programa de referencia las combinaciones que todavía lo necesitan. En modo nativo el código 125 señala esta limitación. El código 2 corresponde a un error de la operación en los casos ensayados.

## Método y criterio

Se aplicó [Craft Anything](https://github.com/storytold/craft-anything/tree/44e20e77260cdfd717e6b3e070876cf05fb4c7dd) para relacionar el [manual](../../docs/MANUAL_USUARIO.es.md) con las acciones del usuario, reproducir fallos y volver a recorrer la aplicación tras corregirlos. Se aplicó [Rust Anything](https://github.com/erkamyaman/rust-anything) a los contratos de conversión y se conservó Python 0.4.4 como referencia. Rigen los [criterios acordados](../RULES.md). Se comparan los archivos completos, la salida estándar, los errores y los códigos. Ninguna desviación ha recibido una exención.

La [matriz](matriz.html) distingue 9 grupos probados en los casos descritos, 18 parciales, 3 por inspección y 4 con diferencias. El inventario de 46 entradas de menú y 88 botones permite identificar las acciones. La presencia de un control no demuestra que estén comprobadas todas sus opciones.

| Evidencia | Windows | Linux bajo WSL2 |
| --- | ---: | ---: |
| [Escenarios de consola](matriz.html#consola) con coincidencia completa | 22/28 | 22/28 |
| Éxitos y errores idénticos incluidos en esas 22 coincidencias | 19 y 3 | 18 y 4 |
| Códigos de salida iguales en los 28 escenarios | 28/28 | 28/28 |
| Baterías de regresión superadas | [14/14](results/Windows/battery.json) | [14/14](results/Linux/battery.json) |
| Pruebas Rust superadas, incluida la prueba NEF ejecutada aparte | [49](results/Windows/build.json) | [48](results/Linux/build.json) |
| Métodos de LibRaw con TIFF y mensajes idénticos en un DNG sintético | [13/13](results/Windows/controls.json) | [7/7](results/Linux/controls.json) |
| TIFF de edición idénticos a partir de la misma imagen base | [7/7](results/Windows/editing.json) | [7/7](results/Linux/editing.json) |
| Casos adicionales con error idéntico a Python | [5 de 7](results/Windows/boundaries.json) | [7 de 9](results/Linux/boundaries.json) |

Clippy superó el control de advertencias de la consola y el escritorio en ambos sistemas. Las 14 baterías incluyen pruebas de retorno a Python y rutas que se deben rechazar antes de escribir. Se contabilizan aparte de las comparaciones de ejecución estrictamente nativa.

## Resultado de uso

**Revelado y color.** La aplicación empaquetada encontró su propia consola sin forzar la ruta y generó dos planos RGB, los ajustes JSON y el TIFF idénticos a Python para un NEF de 8.288 × 5.520 píxeles. Ver [Windows](results/Windows/package.json) y [Linux](results/Linux/package.json). Con una copia instrumentada se comprobaron sRGB, Adobe RGB y ProPhoto RGB. Los tres TIFF RGB de 16 bits con su ICC coincidieron para el NEF y para el DNG sintético en cada sistema. Se comprobó que el cambio de espacio afectara a la vista y al histograma. La comparación se hizo con Python en el mismo equipo.

**Edición y pantalla.** Se compararon recorte de 360 × 240, deshacer, rehacer, giro, nivelado a 687 × 427 y curva activada y desactivada sobre una base común. Se probaron también los perfiles de ajustes, copiar y pegar, aplicación a la selección, historial, balance de cámara y caché. En los tres tamaños solicitados coinciden las coordenadas y dimensiones de 25 controles y las 1.036.800 muestras de cada uno de los dos planos RGB del visor de prueba. La ventana de 1.366 × 768 crece en ambos programas a 1.366 × 890 en [Windows](results/Windows/layout.json) y 1.366 × 858 en [Linux](results/Linux/layout.json). Hay diferencias de texto, iconos y estado. Las pruebas fueron sin pantalla y queda pendiente la revisión visual en monitores reales.

**Cola y conservación.** Se generaron dos derivados, dos TIFF lineales, dos firmas Proof verificadas y un manifiesto por sistema. La entrada dañada terminó en error. Se respetaron los originales y el destino ocupado. Se verificó la recuperación de ajustes al cambiar y reabrir fotografías. En Windows se completaron [120 reaperturas](results/Windows/reopen.json) sin fallos, 60 de ellas con lectura simultánea.

**Perfilado.** La carta sintética calibrada generó un ICC de sesión que se incrustó en el TIFF. El ΔE00 medio y máximo de entrenamiento fueron 0,686 y 3,019 en [Windows](results/Windows/flow.json) y 0,674 y 2,926 en [Linux](results/Linux/flow.json). La carta saturada se rechazó. En el recorrido automático separado, el DNG obtuvo confianza 0,319 frente al mínimo 0,350. Coinciden los archivos y el error de rechazo. Se corrigió la reserva de capturas para dejar al menos una de entrenamiento, excluir las últimas de la lista y respetar una petición de reserva excesiva. Una captura ilegible reservada no contaminó el entrenamiento. Falta validar un perfil aceptado sobre otras capturas físicas independientes.

**Medición.** Se comprobaron las muestras Lab, ΔE76 y ΔE00. Los recuentos de cobertura de cuatro parejas de perfiles coinciden en ambos sentidos con 602 puntos por superficie. Se probaron el giro 3D y el corte L*. Se utilizó un ICC personalizado de matriz compatible con ArgyllCMS. El lector local de Windows rechazó el ICC v4 de ensayo. En un borde sintético a 5° coinciden MTF50, MTF50P, MTF30 y MTF10. La acutancia de Python es 0,3217455726731598 y la de Rust 0,3217455726731596. La diferencia de −1,6653345369377348 × 10⁻¹⁶ se mantiene abierta.

## Diferencias sin aceptar

Los [datos de Windows](results/Windows/paths.json) y [Linux](results/Linux/paths.json) conservan las huellas y los campos de las 28 comparaciones. Los seis casos distintos en cada sistema se distribuyen así.

| Caso | Windows | Linux bajo WSL2 |
| --- | --- | --- |
| Metadatos | Fechas de acceso y creación | Fechas de acceso y cambio del inodo |
| CGATS | Campo `CREATED` | Campo `CREATED` |
| Ajuste de rendimiento | Coincide | Memoria disponible |
| Lote con perfil estándar | Hora UTC, firma y huellas | Coincide |
| Lote JPEG de 12 bits | Hora UTC, firma y huellas | Hora UTC, firma y huellas |
| Lote paralelo | Aviso de Python por la ausencia de Matplotlib | Hora UTC, firma y huellas |
| Lote NEF | Fechas de archivo y de la mochila de ajustes, firma y huellas | Mismos tipos de campos |

Los TIFF de esos lotes coinciden byte a byte. En controles independientes, el informe de metadatos coincidió usando el mismo archivo físico y reponiendo en Windows sus fechas de acceso y modificación. Para CGATS, Proof con identidad local y dos lotes JPEG se proporcionó al reloj de Python el instante recogido en la ejecución nativa. Los controles coinciden sin editar los resultados. Las diferencias entre ejecuciones independientes siguen computando íntegramente.

## Condiciones de sustitución de Python

1. Completar la escritura C2PA en el lote predeterminado y el perfilado automático cuando la captura supera el filtro inicial. Son las dos variantes adicionales con código 125. Las firmas Proof y la lectura C2PA se ensayan por separado. El rechazo de una carta y la selección del conjunto de entrenamiento no verifican el recorrido completo.
2. Revisar las divergencias de consola y MTF. Ampliar la prueba con sensores y cartas físicas, validación independiente, agrupación de muestras Lab, opciones de cámara, canales de curva y traducciones. Del asistente de actualización solo se probó la selección simulada de paquetes y el rechazo de nombres o huellas inválidos. No se descargaron ni ejecutaron instaladores.
3. Realizar la validación de escritorio en Windows, Linux nativo y macOS, con monitor calibrado y paquetes autónomos. WSL2 y las pruebas sin pantalla no cubren estas condiciones.
4. Resolver el [inventario de Rust Anything](../HANDOFF.md). La instantánea de [18 contratos](../units.json) contiene 11.942 casos coincidentes en Windows. Se repitieron los dos contratos afectados, de 488 y 775 casos, y se comprobaron los registros de los otros 16. El control global sigue devolviendo 1 con 1.288 entradas sin asociar en Windows y 1.289 en Linux, sin exenciones. Son elementos del inventario estático, entre ellos opciones y símbolos exportados. El recuento no equivale a fallos funcionales.

[Repetir pruebas y verificar paquetes](REPRODUCIR.md) · [Revisión funcional previa](../functional/closure/RESULTADO.md) · [Mapa del código](../MAP.md)
