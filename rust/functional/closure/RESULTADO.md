# ProbRAW 0.4.4 · Segunda comprobación funcional

14 de diciembre de 2026 · Windows x86-64 y Ubuntu 22.04 x86-64 bajo WSL2

**Se han corregido los cuatro fallos reproducidos en la [primera revisión](../INFORME.md). La aplicación completa sigue en verificación.** El NEF de prueba da el mismo TIFF que Python en los tres espacios ensayados. La carta es sintética y hay operaciones que requieren el programa de referencia. Mantener Python y los lanzadores actuales.

[Explorar las 34 funciones](matriz.html) · [Comparar las pantallas](results/Windows/comparacion.png) · [Reproducir las pruebas](REPRODUCIR.md) · [Verificar las huellas](SHA256SUMS)

## Cobertura de las funciones declaradas

El inventario vincula 34 grupos del manual con 35 entradas de menú, 87 botones observados y 22 comandos. Encontrar un control o reconocer un nombre de comando solo acredita su presencia. La matriz permite buscar por función y ver las acciones asociadas.

| Estado | Grupos | Alcance de las pruebas |
| --- | ---: | --- |
| Probado | 6 | Sesión y rutas, mochila por fotografía, historial de exposición, informes de calidad, TIFF sin carta y protección de originales y versiones. |
| Parcial | 15 | Se han ejecutado algunos recorridos. Por ejemplo, la cola termina y crea los derivados, pero falta cubrir todos los reintentos y perfiles. |
| Inspección | 3 | Se revisaron en el código la exploración de carpetas y recientes, el guardado de la vista PNG y las acciones de información y salida. |
| Diferencia | 3 | Se observaron variaciones en CGATS, metadatos y diagnóstico de rendimiento. |
| Pendiente | 7 | Guardar perfiles y copiar ajustes, recortar y nivelar, medir MTF, tomar muestras Lab y comparar gamut, usar la caché del visor, configurar la aplicación y el idioma, y actualizar. |

Los 28 escenarios directos de consola son otra medida. Pueden cubrir varias funciones o varias variantes de una misma función. Los estados de los grupos describen el alcance de la prueba, sin asignar un porcentaje de migración.

## Qué cambió en el uso de la aplicación

Se siguió el método de [Craft Anything](https://github.com/storytold/craft-anything/tree/44e20e77260cdfd717e6b3e070876cf05fb4c7dd). Se revisaron las acciones del [manual](../../../docs/MANUAL_USUARIO.es.md), se reprodujeron los fallos, se corrigieron los recorridos y se verificaron sus resultados. Se mantienen los [criterios de equivalencia](../../RULES.md) de la migración desde Python 0.4.4, revisión `ec38bcf8cd220bcbe6ed025a5c147c5bb5ebe0f8`.

| Hallazgo | Prueba repetida en ambos sistemas | Límite de lo comprobado |
| --- | --- | --- |
| F1 · Una foto heredaba los ajustes de otra | La primera recuperó +0,85 EV, brillo 31 y nitidez 55 de una mochila de Python. Tras cambiar a +0,65 EV y abrir otra copia, la nueva quedó a cero, con balance de cámara y ProPhoto RGB. La primera conservó +0,65 EV al volver. | Se ensayaron también mochila parcial, datos dañados y huella incorrecta en Rust. Falta ampliar los casos de perfiles, curvas y geometría. |
| F2 · El TIFF perdía el ICC | El cambio de espacio modifica el visor y el histograma del NEF. Se comprobó el ICC exacto de la etiqueta 34675 y la huella del TIFF entero de sRGB, Adobe RGB y ProPhoto RGB. | Una captura NEF real de 8.288 × 5.520 y una carta DNG sintética de 720 × 480. La coincidencia es local respecto al Python de cada plataforma. |
| F3 · La cola no procesaba | Se añadieron un TIFF y una captura del sensor sintético con ajustes diferentes y un archivo corrupto. Las tres filas quedaron guardadas como `done`, `done` y `error`. Salieron dos TIFF con ICC, dos lineales, dos Proof verificados y un manifiesto. | Los dos derivados de la cola fueron iguales a sus exportaciones individuales en cada sistema. No se ensayó la interrupción de todas las combinaciones de cola, selección, carpeta y reanudación. |
| F4 · El panel no generaba perfiles | El DNG pasó por la rejilla a cuadro completo, el primer revelado, el muestreo, la receta calibrada, el segundo revelado y ArgyllCMS. El ICC generado se aplicó al TIFF. Se rechazó una carta con saturación excesiva. | El modo reproducido usa cuatro esquinas conocidas. Falta detección automática nativa, marcado humano y validación con otra captura física. |

Los originales conservaron sus huellas. El archivo que ya ocupaba el destino siguió intacto y la nueva salida se escribió como `01_v002.tiff`. La cola se probó en un entorno aislado con identidad temporal. Una firma válida comprueba la integridad respecto de esa clave. La identidad del titular se establece aparte.

Las comparaciones de escritorio usan una copia instrumentada de Qt que acciona los controles sin mostrar ventanas y un ejecutable nativo de consola con la delegación desactivada. Para el recorrido corto se usaron dos copias del DNG con nombres de prueba terminados en `.NEF` para reutilizar la misma secuencia. El tipo de sensor está indicado en cada resultado. La carta se perfiló desde el archivo `.DNG`. La prueba de resolución completa usó el NEF real, copiado dos veces para comprobar el aislamiento.

- Windows ofrece la [prueba de resolución completa](results/Windows/real.json) y la [prueba de cola, color y carta](results/Windows/flow.json).
- Linux ofrece la [prueba de resolución completa](results/Linux/real.json) y la [prueba de cola, color y carta](results/Linux/flow.json).

## Color y visualización

El catálogo ColorChecker 2005 D50 de 24 parches sirvió para generar el patrón Bayer y para ajustar el perfil. En Windows el ΔE00 medio fue 0,686 y el máximo 3,019. En Linux fueron 0,674 y 2,926. **Son errores de ajuste sobre la misma carta.** No acreditan precisión colorimétrica independiente de una cámara. Los límites de control del perfil se aplican a esa operación. La comparación entre implementaciones conserva el criterio de archivos idénticos.

En Windows, Rust seleccionaba ClayRGB antes de buscar AdobeRGB1998 en otras carpetas. Los píxeles coincidían y la huella del archivo difería. Tras corregir la búsqueda se comprobó la identidad del TIFF completo. El ICC de monitor solo interviene en la visualización. Los controles de intensidad y nitidez modificaron el visor y el archivo. Deshacer ambos recuperó la vista inicial. Queda por comparar numéricamente cada filtro y su combinación frente a Python.

En [Windows](results/Windows/layout.json) y [Linux](results/Linux/layout.json) se compararon 25 rectángulos en cada uno de tres tamaños y 1.036.800 valores por plano de la carta TIFF, tanto en la vista de monitor como en la señal sRGB de análisis. Coincidieron los controles medidos y los planos RGB. Las capturas completas conservan diferencias de rótulos, iconos y estados. Al solicitar 1.366 × 768 ambas ventanas crecieron hasta 1.366 × 890 en Windows y 1.366 × 858 en Linux. El ajuste en una pantalla física de 768 píxeles de alto sigue pendiente.

## Guardado y continuidad de sesión

En Windows apareció un fallo intermitente al reemplazar el archivo de sesión. En un ensayo que mantenía el archivo abierto durante lecturas breves se reprodujo el error de acceso en 12 de 12 casos. Ahora se reintenta el reemplazo durante un intervalo acotado y se vuelve a cotejar el contenido antes de cada intento. Si otro programa ha cambiado el archivo se detiene la escritura. La protección se usa también al actualizar mochilas.

La [repetición final](results/Windows/reopen.json) superó 60 reaperturas con lector concurrente y 60 sin él. Una prueba adicional de Rust comprueba la conservación de una edición ajena. En otra ejecución simultánea de varios NEF se agotó la espera de 30 segundos de una comprobación sin pantalla. Se amplió esa espera a 120 segundos. El visor interactivo sigue consultando el resultado de forma asíncrona. No se certifica una mejora de velocidad.

## Equivalencia estricta de consola

La siguiente comparación se hizo sin permitir la delegación en Python. Incluye códigos de salida, salida estándar, errores, archivos nuevos y cambios de entradas. No se descontaron los campos que dependen de la hora, el equipo o el sistema de archivos.

| Resultado de las 28 pruebas directas | [Windows](results/Windows/paths.json) | [Linux](results/Linux/paths.json) |
| --- | ---: | ---: |
| Éxito idéntico | 18 | 17 |
| Error idéntico | 2 | 3 |
| Diferencias pendientes de revisión | 5 | 5 |
| Sin ejecución nativa, código 125 | 3 | 3 |

En cada sistema coinciden **20 de 28 casos**. Los casos con error idéntico incluyen el TIFF dañado y una carpeta de cartas sin capturas RAW. En Linux también se reprodujo la indisponibilidad de AMaZE. El NEF con balance de cámara y el NEF con AHD coincidieron, incluidos sus lineales. Los TIFF finales y de auditoría de los lotes genérico, paralelo y NEF tienen las mismas huellas que los de Python.

- En ambos sistemas difieren las fechas de los metadatos, el campo `CREATED` del CGATS y datos de los lotes genérico y NEF. Cambian las horas de creación, los valores firmados y las huellas que dependen de ellos. La mochila también recoge la hora de modificación de la copia de la entrada.
- En Windows difiere además el lote con dos trabajadores, incluidos mensajes de la ejecución de referencia. En Linux la quinta diferencia es la memoria disponible que mide el diagnóstico de rendimiento.
- Siguen delegándose `detect-chart` automático, `auto-profile-batch` con el NEF y el TIFF con compresión JPEG de 12 bits. En la segunda prueba Python rechazó la fotografía. Rust aún no reproduce ese rechazo sin delegar.

Las [14 baterías de Windows](results/Windows/battery.json) y las [14 de Linux](results/Linux/battery.json) pasaron con sus criterios propios. Incluyen 40 casos de consola, diez grupos de escritorio y seis variantes de sesión por sistema. Algunas comprueban la delegación o comparan con un reloj controlado. Sus resultados se mantienen separados del recuento de 28 pruebas directas. Se superaron 39 pruebas Rust en [Windows](results/Windows/build.json) y 38 en [Linux](results/Linux/build.json), contando en ambos casos la del NEF ejecutada por separado.

## Ensayo de los ejecutables empaquetados

Los ejecutables de escritorio de [Windows](results/Windows/package.json) y [Linux](results/Linux/package.json) localizaron la consola en su propia carpeta al ejecutarse desde un directorio temporal. Se retiraron del proceso de escritorio las rutas de Python y la variable que permite indicar la ubicación del CLI. En Windows se retiraron también las rutas del SDK Qt. El NEF se procesó con la receta científica de prueba. Los dos búferes RGB, la receta JSON y el TIFF resultante coincidieron byte por byte con Python en ambos sistemas. Se verificó el contenido de cada paquete antes y después de la ejecución.

## Decisión de uso

Los binarios quedan para pruebas controladas en los equipos de compilación. El paquete de Windows incluye las dependencias de Qt desplegadas y utiliza bibliotecas y herramientas del entorno local. El de Linux depende del SDK Qt de WSL2. Se han verificado las [huellas de Windows](results/Windows/binarios.sha256) y las [de Linux](results/Linux/binarios.sha256). No se ha instalado ni publicado la aplicación.

Para sustituir Python faltan las ocho comprobaciones abiertas por plataforma, las funciones pendientes de la [matriz](matriz.html), las pruebas en macOS y Linux de escritorio y la validación con cartas físicas y monitores calibrados. Continúan fuera de la aceptación el flujo completo de perfiles guardados, curvas avanzadas, recorte y nivelado, muestras Lab, gamut, MTF, caché 1:1 y la firma C2PA de salida. Se conserva el fallo anterior de la batería Python de Linux sobre la selección de instalador. Cualquier excepción a la equivalencia estricta requiere revisión expresa.

