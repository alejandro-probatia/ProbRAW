# ProbRAW en Rust · Corrección del color en RAW

16 de diciembre de 2026 · Windows x64 y Ubuntu 22.04 amd64 en WSL2

[Portátiles e instaladores](../README.md) · [Comparador de 362 parejas](../target/color-j3m4eol6/ProbRAW-color.html) · [56 capturas compactas](../target/color-j3m4eol6/ProbRAW-compacto.html) · [Fuentes y pruebas](../target/probraw-0.4.4-rust-fuentes-j3m4eol6.zip) · [SHA-256](paquetes.sha256)

**Resultado del ensayo.** Se corrigió un fallo de la beta reproducible en Windows. Para el NEF de prueba, la aplicación anterior entregaba el RGB de cámara al pedir ProPhoto lineal. La versión corregida coincide byte por byte con la referencia de LibRaw 0.22.2 en Windows y Ubuntu. Se ha preservado el TIFF de auditoría en RGB de cámara. Se conserva la diferencia con la beta anterior para revisión.

## Diagnóstico y corrección

El original de 53 979 691 bytes tiene un sensor visible de 8288 × 5520. Se probó una captura real. Los otros tres archivos RAW locales de 13 a 18 bytes son casos de error. Se aplaza la validación de macOS y se excluye de todos los recuentos actuales.

La [prueba anterior](../reducida/RESULTADO.md#incidencia-de-color-en-el-motor-de-referencia-de-windows) aisló la etapa que fallaba. El entorno antiguo de Windows cargaba rawpy-demosaic 0.10.1 con LibRaw 0.18.7. La matriz de cámara del NEF estaba a cero. La beta y la versión anterior en Rust devolvían el mismo fichero para la salida ProPhoto lineal y para la auditoría de cámara. El proyecto declara rawpy ≥ 0.26. Se contrastó el resultado con rawpy 0.28.0 y LibRaw 0.22.2 en un entorno separado, sin cambiar la instalación de la beta.

La aplicación de Windows conserva el revelador original para la auditoría de cámara y para los sensores con calibración disponible. Cuando detecta que la conversión de un Bayer RGB se omitiría, abre el mismo original con la biblioteca nueva, comprueba las dimensiones del sensor y descarta matrices no válidas. Para los algoritmos comunes utiliza el nuevo revelador con sus cabeceras propias. Para los métodos exclusivos de los paquetes GPL, incluido AMaZE, obtiene los coeficientes nuevos y conserva el algoritmo anterior. El programa verifica la huella de las dos bibliotecas y del entorno de ejecución. Un fallo al obtener los coeficientes necesarios detiene la exportación.

| Control | Resultado |
| --- | --- |
| Lectura del mosaico | Misma huella en ambos sistemas y en la beta anterior |
| Auditoría de cámara con DCB | TIFF idéntico a la beta anterior y a la referencia actualizada |
| ProPhoto lineal con DCB | TIFF distinto de la auditoría y exacto con la referencia actualizada en ambos sistemas |
| sRGB y Adobe RGB con DCB | TIFF exacto con la referencia actualizada en Windows |
| AMaZE en Windows | RGB de cámara conservado. La exportación ProPhoto cambia respecto a cámara y DCB |
| Caché en Windows | La prueba conserva las dos entradas antiguas, añade la de color corregida y la reutiliza al repetir |
| TIFF del escritorio con el mismo ICC y sin firma C2PA incrustada | Idéntico entre plataformas, tanto con el perfil de Windows como con el de Ubuntu |
| TIFF del escritorio con los perfiles propios | Píxeles idénticos entre plataformas. Los perfiles ProPhoto.icm incrustados difieren |
| Firma C2PA y Proof | Cada firma se valida con su RAW. Las exportaciones firmadas difieren en bytes |

El primer intento con los coeficientes nuevos y el algoritmo DCB de LibRaw 0.18.7 seguía produciendo diferencias. Se descartó para los métodos comunes. La prueba de AMaZE verifica su funcionamiento y la preservación del RGB de cámara. Aún hace falta una referencia independiente para validar la exactitud colorimétrica de su salida ProPhoto. En Ubuntu ambos programas informan de la ausencia de AMaZE. También queda por ampliar la prueba a otras cámaras, orientaciones, matrices y balances de blancos.

Los informes históricos de dependencias recogen el entorno de compatibilidad. En esta versión el inventario de bibliotecas nativas incluye ambos motores. Falta precisar la atribución del motor usado en cada operación de los informes de usuario.

La comparación de escritorio mantiene por separado dos referencias. Las miniaturas y la vista provisional se contrastan con el entorno original. Los píxeles de edición y la escala se comparan con la misma aplicación Python usando la dependencia actualizada. En Windows la provisional original mide 1620 × 1080. La que genera la referencia actualizada mide 2600 × 1733. Rust conserva la primera en esa plataforma. La diferencia queda registrada.

## Qué se comprobó

La prueba repite los ocho recorridos de navegación del [ensayo de la imagen de cámara](../incrustada/RESULTADO.md). En los once estados finales por sistema se comprueban la selección, el tamaño, los píxeles sRGB, los del monitor y la escala de Qt. El RAW se identifica por su SHA-256. Los TIFF pequeños de control tienen contenidos distintos. La tira permanece disponible para cambiar de fotografía incluso cuando está en curso el paso de la vista reducida a tamaño real.

* La prueba con LibRaw usa una lectura a media resolución en archivos grandes elegibles. El visor limita el lado mayor de la base a 2600 píxeles y el de la primera edición a 1800. La escala reducida se reserva al intermediario lineal interno. La imagen de cámara desaparece al presentar el resultado editable.
* Al pulsar 1:1 se lee el original completo. La comparación presenta también el panel «Antes» a resolución completa. Al abrir Nitidez o usar el cuentagotas se completó la lectura. Se obtuvo una muestra válida con dimensiones de origen 8288 × 5520. Se han verificado la resolución y el estado de la lectura. Queda pendiente contrastar sus valores colorimétricos en diferentes cámaras y perfiles.
* Un ajuste de +0,25 EV antes de ampliar se conserva a tamaño real. Deshacer recupera los píxeles de referencia y rehacer restaura los ajustados. Si se cambia de foto durante la lectura completa queda seleccionada la nueva fotografía. La apertura directa usa la vista reducida. El modo preciso y el acceso a una imagen completa en caché conservan la resolución completa.
* Tres pruebas unitarias comprueban el rechazo de medidas y PNG sobre una vista reducida, la sustitución del fichero en disco entre ambas lecturas y la separación de la caché del original. Queda por ampliar la prueba a otras orientaciones, cámaras, recetas y contenedores.

**Prueba independiente de exportación.** Con la misma receta se pidió un TIFF primero desde la vista reducida y después de ampliar. Los cuatro TIFF por plataforma tienen 8288 × 5520 píxeles, tres canales de 16 bits y las mismas huellas de píxeles y ajustes dentro de cada plataforma. En la pareja con firma C2PA difieren los bytes. Se comprobó cada firma contra el original con el verificador de Python y el nativo, usando un manifiesto de ensayo generado a partir de Proof. Ambos verificadores devolvieron 0 con la misma salida y los mismos errores. También se verificaron los cuatro comprobantes Proof por plataforma. En la segunda pareja se simuló un fallo del sellado de tiempo por conexión local a un puerto cerrado. El programa registró el fallo, conservó Proof y produjo dos TIFF idénticos byte por byte. El control conserva las diferencias de las exportaciones firmadas.

## Primera edición y lectura a tamaño real

Cada fila recoge una ejecución individual de apertura desde la tira seguida de 1:1. Los tiempos de apertura parten del clic y el tiempo de 1:1 parte de la pulsación de ese botón. La memoria es el máximo muestreado de la suma de RSS de los procesos descendientes del controlador, aproximadamente cada 30 ms. Puede contar memoria compartida más de una vez. Las mediciones describen esta máquina y este archivo.

| Sistema y programa | Primera imagen | Edición disponible | Pico hasta editar | Espera al pulsar 1:1 | Pico en 1:1 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Windows · Python | 1453 ms | 2922 ms | 923 MiB | 13484 ms | 3286 MiB |
| Windows · Rust | 770 ms | 2693 ms | 359 MiB | 12184 ms | 1715 MiB |
| Ubuntu · Python | 559 ms | 1522 ms | 914 MiB | 7913 ms | 3475 MiB |
| Ubuntu · Rust | 691 ms | 2027 ms | 448 MiB | 7173 ms | 1757 MiB |

En esta ejecución se lanzó un programa después del otro. La máquina también ejecutaba otras pruebas. Los tiempos son orientativos. La carga de trabajo condiciona el instante de presentación de la provisional. La beta actualizada permite editar antes en Ubuntu. En ambas plataformas el pico inicial registrado en Rust es inferior a la mitad del medido en Python.

En la primera serie de Windows la fotografía se cambió a los 1050 ms antes de que apareciera la provisional. En la repetición sí se llegó a ver. En ambas series hubo coincidencia final de fotografía, píxeles y escala. En 1:1, Rust espera al revelado completo para cambiar la fotografía presentada y la beta la actualiza antes. La apertura directa bloquea la tira durante una parte de la carga. La navegación desde la tira sigue admitiendo una selección nueva.

## Exportaciones y diseño

En cada sistema se reprodujeron ocho recorridos con 117 acciones y 60 estados, incluyendo arrastres, cambio rápido, selección múltiple, ajustes y exportación. Se comprobaron los ficheros y se mantuvo el derivado preexistente. Los informes de lote y las pruebas de firma se evalúan por separado.

| Comprobación | Windows | Ubuntu |
| --- | ---: | ---: |
| TIFF idénticos byte a byte | 26/26 | 26/26 |
| Informes de lote idénticos | 22/22 | 22/22 |
| Datos RGB internos idénticos | 60/60 | 60/60 |
| Vistas de fotografía idénticas | 59/60 | 59/60 |
| Ventanas completas idénticas durante esos recorridos | 0/60 | 0/60 |
| Ventanas completas idénticas en la comparación de las tres pestañas | 11/48 | 11/48 |
| Superposiciones de cartas idénticas | 13/13 | 13/13 |

En las firmas cambian la hora de generación, la huella del contenido firmado y el valor de firma. Con la misma identidad temporal y la misma hora, los documentos de control coinciden. En la comparación directa se mantienen las diferencias. El ensayo de las tres pestañas tiene escenarios propios. En sus 96 capturas coinciden los rectángulos de imagen. En las ventanas completas difieren el porcentaje, la barra, Nitidez o Muestras.

En el recorrido de arrastre, la única vista de foto distinta por sistema aparece al pasar con 1:1 de un DNG a un TIFF de 138 × 102. Ambos muestran 100 %. Rust representa la fotografía en 138 × 102 y la beta la amplía hasta cubrir el visor con una rejilla. La huella RGB anterior al dibujo es la misma. La comparación conserva toda la vista, incluidos los avisos de recorte. Véase «Imagen · Arrastre y zoom» y el paso «Cambiar» del comparador. El [ensayo independiente de escala](../escala/RESULTADO.md) comprueba el tamaño real sin superposiciones y se ha repetido con 33 mediciones por sistema en TIFF y DNG.

El panel de Nitidez tiene 356 píxeles de ancho. En Windows mide 154 píxeles de alto en la beta y 114 en Rust. En Ubuntu mide 174 y 94. El [comparador de paneles](../navegacion/exportar.py) registra las dimensiones, las diferencias en el área común y todos los píxeles sin correspondencia, sin reescalar. Las diferencias de diseño permanecen pendientes de revisión.

## Paquetes

Se superaron 42 pruebas unitarias de consola en Windows y 41 en Ubuntu y 122 pruebas de escritorio en Windows y 123 en Ubuntu, incluidas las dos que requieren NEF y ProPhoto. La compilación autónoma pasó los 40 casos de cada sistema sin delegar en Python. Los paquetes de ejecución conservan el adaptador de Qt 6 en C++ y bibliotecas nativas. En Windows se añadieron la biblioteca de color, su dependencia y dos avisos de licencia. También cambiaron el inventario y los dos ejecutables. En Ubuntu solo cambió la consola. Python interviene como referencia temporal y herramienta de pruebas.

En cada sistema coinciden 87 de 91 salidas completas de consola y los 91 códigos de salida y errores estándar. Coinciden los TIFF, PNG e ICM comprobados. Persisten diferencias en el diagnóstico de C2PA, la fecha CGATS y el momento de generación de ajustes. Se observa también el orden de parámetros de un manifiesto firmado en [Windows](results/windows/diferencias.json) y la memoria disponible en [Ubuntu](results/linux/diferencias.json). AMaZE devuelve `missing_gpl3` y código 2 en Ubuntu en ambos programas.

Se probaron el ZIP, el TAR.GZ y el DEB extraídos. Al retirar el directorio de calibración de una copia temporal del ZIP de Windows, la consola terminó con código 125 y dejó el destino vacío. Con la copia completa y sin Python en PATH devolvió 0 y el TIFF esperado. En Ubuntu se repitieron dos ciclos de instalación, reinstalación, retirada, instalación y purga en entornos aislados sin cambios en el estado del gestor de paquetes del anfitrión. Se verificaron la estructura y la huella de Inno Setup. Quedan pendientes la instalación completa de Windows, los diálogos nativos y las comprobaciones de pantallas físicas. Ver [pendientes](../HANDOFF.md).

## Comprobación reproducible

Ejecutar desde la raíz de los fuentes extraídos con Python 3.12 sin optimizaciones y Pillow. Copiar los seis archivos de [paquetes.sha256](paquetes.sha256) a `rust/target/color-j3m4eol6` para incluir los ejecutables y las galerías. El modo sin opciones comprueba solo fuentes y registros. El modo estricto devuelve 1 por los pendientes de Windows y Linux. El inventario de Rust Anything comprueba que siguen representadas las obligaciones del proyecto. No mide la aceptación funcional.

```text
python rust/color_nef/comprobar.py --packages
python rust/color_nef/comprobar.py --strict
rust-anything obligations . --evidence --json
```

Para reproducir los recorridos reales, preparar el [entorno de Qt](../monitor/REPRODUCIR.md), los [paquetes](../distribucion/REPRODUCIR.md) y psutil 7.2.2 en el entorno de prueba. Definir PROBRAW_NATIVE_GUI y PROBRAW_NATIVE_CLI con rutas absolutas, QT_QPA_PLATFORM=offscreen, PROBRAW_NATIVE_ONLY=1, ICC_DETERMINISTIC=1, PYTHONPATH=src y C2PA_TIMESTAMP_URL=http://127.0.0.1:1/stamp. Crear un directorio PRUEBA nuevo, privado y en una ruta ASCII. El NEF local utilizado en [medir.py](../reducida/medir.py) se comprueba por SHA-256 y queda fuera del archivo distribuido. El controlador se compila en una copia temporal de los fuentes de escritorio.

La compilación de Windows ensayada parte del entorno histórico con rawpy-demosaic 0.10.1. La orden `python rust/build_native_deps.py` prepara también los dos juegos de cabeceras y la biblioteca de color de rawpy 0.28.0 para Windows x64, con huella de la rueda fijada. Para trabajar sin red, conservar la rueda `rawpy-0.28.0-cp312-cp312-win_amd64.whl` junto al resto de archivos de construcción y usar `--offline`. En las pruebas de escritorio con la opción standalone, copiar al lado del ejecutable de pruebas el directorio native de esta compilación. Un directorio anterior sin raw_color hizo fallar tres ensayos de MTF que exigen validar el inventario completo. Al repetirlos con el inventario nuevo pasaron los 122.

Para el control de color en Windows usar un segundo intérprete de pruebas con rawpy 0.28.0 y el resto de dependencias del proyecto. Se indica como PY_COLOR en las órdenes siguientes. En Ubuntu ambos intérpretes son el mismo. ANTERIOR es la ruta a la consola de [la compilación de diagnóstico](../reducida/RESULTADO.md) y PAQUETE es la carpeta extraída del ZIP nuevo, con probraw.exe. Para repetir el cruce usar el archivo tools/argyll/ref/ProPhoto.icm del paquete opuesto. El NEF, las credenciales temporales y las bibliotecas de compilación se mantienen fuera del ZIP de fuentes.

```text
python rust/incrustada/camara.py PRUEBA/camera.json
python rust/reducida/compilar.py
PY_COLOR rust/color_nef/lineal.py PRUEBA/lineal.json
python rust/reducida/cruzar.py PRUEBA/cruce PERFIL_OTRO_SISTEMA/ProPhoto.icm
PY_COLOR rust/reducida/medir.py PRUEBA/beta python control antes durante tarde triple otras volver abrir
python rust/reducida/medir.py PRUEBA/serie-actual rust abrir antes durante tarde triple volver control otras
python rust/reducida/medir.py PRUEBA/serie-repetir rust abrir durante triple volver
python rust/reducida/medir.py PRUEBA/serie-detalle rust cancelar comparar muestra nitidez
python rust/reducida/medir.py PRUEBA/serie-acciones rust editar cache precisa directa
python rust/reducida/medir.py PRUEBA/serie-firmas rust derivar sin_sello
PY_COLOR rust/reducida/medir.py PRUEBA/serie-aislada python abrir
python rust/reducida/medir.py PRUEBA/serie-aislada rust abrir tarde
python rust/seleccion/compilar.py
python rust/navegacion/exportar.py PRUEBA/export0 cambio
python rust/navegacion/exportar.py PRUEBA/export1 arrastre
python rust/navegacion/exportar.py PRUEBA/export2 controles --delay 75
python rust/navegacion/exportar.py PRUEBA/export3 grupo --delay 75
python rust/navegacion/exportar.py PRUEBA/export4 controles
python rust/navegacion/exportar.py PRUEBA/export5 cambio --delay 140
python rust/navegacion/exportar.py PRUEBA/export6 grupo
python rust/navegacion/exportar.py PRUEBA/export7 cambio --delay 500
```

Comprobaciones adicionales en Windows

```text
PY_COLOR rust/color_nef/cache.py ANTERIOR PRUEBA/cache.json
python rust/color_nef/integridad.py PAQUETE PRUEBA/integridad.json
```

Cada orden de exportación registra su resultado en `prueba.json` y devuelve 1 si hay diferencias. Ejecutarlas por separado.

Los registros de apertura se conservan en la carpeta tiempos sin el prefijo serie-. La copia instrumentada ejecuta Qt fuera de pantalla a escala 1 y se identifica por su propia huella. Cada recorrido nativo registra además la huella de la consola y del escritorio distribuidos. Se utilizan originales copiados, directorios y claves de ensayo temporales. La sesión y los TIFF firmados se eliminan al concluir cada recorrido. Para comparar las ventanas se conservan las dimensiones de referencia en cada sistema.

En Ubuntu, ejecutar el ensamblado del DEB con máscara 022 dentro de una carpeta privada. La prueba de instalación debe usar en su copia aislada de `rust/monitor/results/linux/packages.json` el inventario `proof.json` obtenido de la extracción de ese paquete. El comprobador rechaza cualquier otra huella antes de instalar. Conservar intacta la evidencia histórica del repositorio.

[Registros de Windows](results/windows/) · [Registros de Ubuntu](results/linux/) · [Cobertura funcional](../estado/cobertura.html)
