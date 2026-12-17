# ProbRAW 0.4.4 · Revelado y escritorio en Rust

15 de diciembre de 2026 · [Ver las dos interfaces](../target/probraw-comparacion-glknuyku.html) · [Repetir las pruebas](REPRODUCIR.md) · [Pendientes](../HANDOFF.md)

**El objetivo sigue abierto.** Los dos paquetes ejecutan la consola y el escritorio sin delegar en Python. Con Qt 6.11.0 las 36 capturas de Windows y las 36 de Linux en WSL2 coinciden píxel a píxel con Python. El control de Linux con Qt 6.2.4 y las salidas de firma presentan diferencias. La ejecución paralela de la referencia en Windows sigue siendo intermitente. La instalación existente y los lanzadores de Python se conservan.

| Archivo local | Uso |
| --- | --- |
| [Windows x64](../target/probraw-0.4.4-rust-windows-x64-glknuyku.zip) | Descomprimir en una carpeta nueva. El escritorio es `probraw-desktop.exe` y la consola es `probraw-local.exe`. |
| [Ubuntu x64 bajo WSL2](../target/probraw-0.4.4-rust-wsl2-linux-x64-xuoapug6.tar.gz) | Requiere Qt 6 y sus complementos. Se comprobó el diseño con Qt 6.11.0. Conservar los ejecutables y las bibliotecas juntos. |
| [Fuentes y resultados](../target/probraw-0.4.4-rust-fuentes-glknuyku.zip) | Incluye pruebas y referencia de Python. [SHA-256 del archivo](../target/probraw-0.4.4-rust-fuentes-glknuyku.zip.sha256) |
| [Huellas de los paquetes y del visor](paquetes.sha256) | La verificación lee también el contenido de cada paquete y las 216 imágenes integradas en el visor. |

## Qué cambia al utilizar la aplicación

- La compilación `standalone` excluye la ruta de retorno al programa original. La prueba fuerza el retorno global y por subcomando aun con Python disponible. Revela luego un NEF sin intérprete en la ruta y comprueba el rechazo de una copia sin sus bibliotecas. El código 125 identifica operaciones fuera de cobertura o dependencias nativas ausentes.
- Se han conectado los ajustes del sensor, orientación, balance de blancos, supresión de falso color, exposición, gamma, altas luces y corrección de aberraciones. Se ha ajustado el escalado de las miniaturas y del visor.
- La exposición de **Claro** modifica la fotografía y se guarda como `brightness_ev`. La exposición de **Revelado base** modifica la receta. El editor de curva vuelve al panel de tono. Permite editar luminosidad y RGB con el ratón, cambiar los límites de entrada y probar preajustes con la casilla de aplicación desactivada. **Restablecer curva** y **Restablecer tono** actúan por separado. El render aplica las curvas después de la saturación y la gradación.
- El botón A/B permite comparar el original y el resultado. Se ha comprobado el reparto de columnas al volver del modo de enfoque, el zoom compartido, los iconos y las opciones de la cola. Las acciones de rejilla están en **Perfil ICC** y las opciones adicionales de receta y edición numérica en **Archivo → Opciones de la receta**. Estas ubicaciones y el resto de diferencias de interacción quedan sujetos a revisión.
- El explorador vuelve a utilizar miniaturas y el visor admite caché de TIFF y PNG. El programa comprueba la huella de la imagen al recuperar la vista. Los archivos exportados se calculan a partir del original.
- El cuentagotas mide píxeles de la imagen a resolución completa. Permite agrupar muestras, cambiar la referencia, editar nombres y notas, asignar colores a los marcadores y volver a abrir la tabla y las fichas. Se han comprobado cinco matrices, posiciones en los bordes, dos grupos, deshacer y volver a abrir.
- El editor permite guardar una referencia personalizada de 24 parches. Recupera la detección manual, las opciones de ArgyllCMS y la descripción del perfil. Las cuatro esquinas de la carta se aplican al RGB de cámara y la superposición se calcula antes de cuantizar el TIFF. Los tres archivos de detección manual coinciden con Python en cada tamaño y sistema.
- La lógica de la aplicación utiliza Rust y el adaptador de Qt 6 Widgets utiliza C++ mediante CXX. El paquete lleva las bibliotecas nativas de LibRaw y OpenBLAS. ExifTool y ArgyllCMS siguen siendo necesarios para las operaciones que los utilizan. La preparación de dependencias y las pruebas usan Python.
- La consola interpreta las opciones de firma vacías, distingue las claves ausentes, dañadas, de otro tipo o protegidas con contraseña y comunica los errores de acceso a los archivos. El escritorio utiliza la misma comprobación de la identidad local de Proof y la misma traducción de errores de clave que la consola. Las identidades parciales de Proof se conservan.
- El revelado y el procesamiento por lotes ya admiten recetas con `use_cache`. La consola reutiliza la caché numérica de Python, guarda los resultados de cámara y del espacio de salida por separado y vuelve a generar las entradas truncadas. El perfilado de varias capturas respeta `--profile-workers` y la variable `PROBRAW_PROFILE_WORKERS`.

## Resultados reproducibles

| Prueba | Windows x64 | Ubuntu en WSL2 |
| --- | ---: | ---: |
| CLI con 20 éxitos y 20 errores esperados | 40/40 | 40/40 |
| DNG sintético con 18 revelados y un método inválido | 19/19 | 19/19 |
| Editor de TIFF y PNG, cuatro archivos por recorrido | 32/32 | 32/32 |
| Informes del inspector | 5/5 | 5/5 |
| Sesiones con cola y perfiles conservados | 6/6 | 6/6 |
| Repeticiones de balance manual del mismo NEF | 3/3 | 3/3 |
| Pruebas unitarias del escritorio en modo release | 35/35 | 34/34 |
| Lotes con y sin los ajustes de la imagen | 2/2 | 2/2 |
| Reutilización cruzada de caché en ambas direcciones | 14/14 | 14/14 |
| Revelado y lotes con caché, comparación íntegra independiente | 9/19 | 16/19 |
| Control de los ocho lotes válidos a la misma hora | 8/8 | 8/8 |
| Perfilado, comparación íntegra independiente | 0/12 | 5/12 |
| Control de perfilado con los mismos instantes de generación y caché compartida | 12/12 | 12/12 |
| RGB de los TIFF al generar el perfil ICC por separado | 3/3 | 3/3 |
| Archivos ICC y TIFF idénticos al generar el perfil por separado | 0/3 | 0/3 |
| Verificaciones completadas de Proof, C2PA y alteraciones en la serie general | 54/54 y 46/54 | 54/54 |
| Escenarios de firma de la serie general con el mismo código de salida | 20/20 y 19/20 | 20/20 |
| Escenarios de firma de la serie general idénticos byte a byte | 8/20 y 8/20 | 9/20 |
| Casos adicionales de credenciales con el mismo código de salida | 49/49 | 49/49 |
| Errores de credenciales con archivos, mensajes y código idénticos | 29/29 | 29/29 |
| Proof con el mismo instante, incluidos manifiesto y salida estándar | 11/11 | 11/11 |
| Proof en la serie completa, incluidos 16 errores previstos | 16/27 | 20/27 |
| C2PA en ejecuciones independientes, incluidos 13 errores previstos | 13/22 | 13/22 |
| Algoritmos C2PA con firma y lectura cruzada | 7/7 | 7/7 |
| Capturas iguales con Qt 6.11.0 en ambos programas | 36/36 | 36/36 |
| Control adicional con Rust sobre Qt 6.2.4 y Python sobre Qt 6.11.0 | Sin ensayo | 0/36 |
| Barras de progreso con diez estados controlados por tamaño | 30/30 | 30/30 |

Consultar los registros de [Windows](results/windows/) y [Linux](results/linux/). Se repitieron los ensayos de cámara con los nuevos ejecutables, identificados por su SHA-256. Las pruebas de Cargo de la consola suman 27 unitarias y siete de integración por sistema. Una de estas últimas se ejecutó por separado con el NEF a resolución completa y las bibliotecas del paquete. Las tres pruebas de la biblioteca de firma también pasaron. Se comprobaron el formato y Clippy en los tres componentes. El DNG de auditoría incluye el TIFF lineal. La opción inválida devolvió 2 sin generar TIFF. En las seis repeticiones del NEF, cada TIFF ocupó 274.498.784 bytes. La diferencia intermitente de un byte de la [revisión de firma](../signing/RESULTADO.md) no se ha reproducido aquí y sigue bajo investigación.

El ensayo de curvas compara las huellas de cinco tablas de interpolación de Python, a 256 y 4.096 muestras, con y sin recorte. En la sonda de escritorio se ha comprobado la exposición independiente, la curva roja de cinco puntos, el intervalo de 0,04 a 0,93, la creación, desplazamiento y borrado de un punto azul, la vuelta a la curva roja y ambos restablecimientos. La imagen cambia al arrastrar un punto o el límite negro. Durante el gesto se conservan los ajustes guardados. Al soltar basta una acción para deshacerlo. Se ha probado la cancelación de renders atrasados y el histograma de 64 intervalos por canal con una carta reducida a 560 × 373. Se comparan los 256 recuentos con la referencia generada con Pillow, OpenCV y NumPy. Falta contrastar la latencia de interacción y todas las combinaciones de revelado en los TIFF finales.

Al activar **Aplicar ajustes básicos y de nitidez**, el recorte de media imagen de un DNG sintético produce 360 × 480 píxeles. Al desactivarla se recuperan los 720 × 480 y todos los valores RGB del TIFF individual. En ambas pruebas se contrastó el estado guardado, se verificaron las firmas del lote y se comprobó la integridad del original. Los valores RGB se cotejan dentro de cada sistema. La salida del DNG entre los dos sistemas tiene huellas diferentes.

En el recorrido de perfilado se leyó «Prueba de museo» dentro del ICM y se verificó la huella contra el registro de control. El ΔE₀₀ medio y máximo del ajuste fue de 1,36 y 5,84 en Windows y de 1,41 y 6,32 en Linux. Se utilizó la propia carta sintética de ajuste. La validación independiente con otras capturas sigue pendiente.

## Caché de demosaico y perfilado

**Compatibilidad de la caché.** En la [prueba inicial de Windows](results/windows/cache-before.json) y la [de Linux](results/linux/cache-before.json), 10 de 11 casos devolvían el código interno 125. Las nuevas consolas completan los 19 escenarios con códigos de aplicación. Se comprobaron la carpeta explícita con acentos y espacios, el directorio de sesión deducido desde la entrada o la salida, la carpeta personal aislada, la caché desactivada, un destino ocupado por un archivo, el límite de tamaño y el NEF de resolución completa. En ambos sistemas el NEF generó el mismo TIFF y los mismos valores de caché que Python. Las bibliotecas de revelado tienen versiones distintas, por lo que las rutas de caché cambian de un sistema a otro.

En los [19 casos de Windows](results/windows/cache.json) y [de Linux](results/linux/cache.json), se comprobaron todos los archivos, incluidos los de auditoría, la salida de consola y el código final. En Windows la referencia falla al abrir `niño 1.dng` con su versión de LibRaw. Rust lo procesa correctamente. Se conserva esa diferencia. Los ocho lotes válidos con hora compartida coinciden. En la ejecución independiente se mantienen las diferencias de fecha, huellas, firma y avisos.

**Lectura en las dos direcciones.** Se sembró una caché con cada programa y se abrió con el otro. Se verificaron el último acceso mediante la actualización de la fecha del archivo, la modificación controlada de una copia de caché y el tratamiento de una entrada truncada. Las 14 pruebas cruzadas de [Windows](results/windows/cross.json) y [Linux](results/linux/cross.json) incluyen una copia sintética con muestras a cero. Ambos programas leen esas muestras, lo que demuestra reutilización y también el límite de integridad del formato. Para un revelado de control desde el original, mantener `use_cache` desactivado o utilizar una carpeta privada nueva. Un cambio de exposición reutiliza los datos, mientras que los cambios de algoritmo, balance de blancos o contenido RAW crean claves nuevas.

La limpieza conserva el intervalo de 120 segundos, incluso al arrancar una máquina virtual. Se observó una entrada en Linux y ninguna en Windows tras aplicar un límite inferior al tamaño del archivo. Cada resultado coincide con la referencia en su sistema. Rust limita la eliminación a los nombres de caché SHA-256 en su subcarpeta correspondiente. Python considera cualquier archivo `*/*.npy` bajo `demosaic`. Esta protección de datos ajenos queda identificada para revisión. En Windows se reprodujo un error de acceso durante el reemplazo concurrente. Se reintenta solo el cambio de nombre del archivo temporal. Se completaron 40 repeticiones de la prueba con cuatro escritores.

**Muestreo paralelo.** En los [doce recorridos de Windows](results/windows/profiles.json) y [de Linux](results/linux/profiles.json) se variaron el número de trabajadores, la selección automática, la variable de entorno, los datos intermedios mínimos y completos, las capturas dañadas, la reserva de validación y la salida RAW. Rust usa hilos con un contexto LibRaw por captura. Python emplea un grupo de procesos. Conserva el orden de entrada al combinar las muestras, detecciones y descartes. Las 35 entradas del directorio de trabajo coinciden entre el modo secuencial y los modos paralelos equivalentes. Las 23 entradas comunes del modo mínimo también coinciden.

En cada uno de esos doce recorridos se compartió la caché de ArgyllCMS entre ambas implementaciones. Se verificó el perfil ICC resultante para esa ejecución. Los resultados incluyen fechas y campos de firma que cambian entre lanzamientos. En diez casos de Windows los procesos de Python escribieron además avisos de la biblioteca Colour en la salida de error. El control de reloj usa un proceso independiente de Python que importa la aplicación de forma distinta. Su coincidencia no elimina las discrepancias observadas al iniciar la consola normalmente. Siguen pendientes las cartas físicas y las pruebas con más cámaras.

**Perfiles independientes.** Se repitieron tres casos con la caché de ArgyllCMS desactivada en [Windows](results/windows/icc.json) y en [Linux](results/linux/icc.json). Se verificó un Proof por caso y se comparó cada TIFF con el de Python. Se conservaron las dos ejecuciones de referencia, tanto la directa como la realizada con el reloj de los informes y Proof controlado. Las muestras RGB de 16 bits coinciden en todas las comparaciones. Se ensayaron dos imágenes de 24 × 16 y una de 720 × 480 por sistema. Las huellas de los bytes anteriores y posteriores al perfil ICC también coinciden.

En esta serie las seis comparaciones directas presentan entre seis y nueve bytes diferentes en el ICC. La posición de cada diferencia se explica por la hora de creación de la cabecera o por el campo `CREATED` de la tabla de medidas. Las etiquetas `targ`, `CIED` y `DevD` apuntan a esa misma tabla y las otras once coinciden. El control de reloj de la aplicación deja esas fechas independientes. El ICC incrustado cambia la huella del TIFF y las de los datos firmados. Se conservan las diferencias de archivos, informes y mensajes en el resultado estricto.

## Firma y credenciales

**Corrección comprobada.** Antes de los cambios se observaron 26 diferencias de diagnóstico por sistema. Había 22 en Proof y cuatro en C2PA. De ellas, 24 devolvían el código interno 125. Las otras dos correspondían a una carpeta indicada como certificado o clave. Las [huellas iniciales de Windows](results/windows/before.json) y [de Linux](results/linux/before.json) permiten identificar las consolas y los casos. En las series completas de 49 casos coinciden todos los códigos de salida con la referencia. Se conserva también la primera serie interrumpida en Linux. Se conservaron los originales y no se detectó delegación. Las comprobaciones de credenciales se realizaron por consola.

**Proof.** Entre las 27 pruebas hay 16 rechazos y 11 exportaciones. Se comparó lo que permanece en disco tras un error, incluido el perfil y el TIFF de auditoría en los rechazos tardíos. Un par de claves Ed25519 incompatibles permite producir el archivo en ambas aplicaciones. Ambos verificadores rechazan después ese Proof con código 2. Esta limitación de la referencia requiere revisión. La exportación de las otras diez variantes se verifica con código 0.

Los TIFF de las 11 exportaciones Proof coinciden. Al ejecutar los programas por separado cambian el instante UTC, la firma y las huellas asociadas en el manifiesto y la salida estándar en 11 casos de Windows y siete de Linux. En una tercera carpeta se repitió la operación de Python usando exclusivamente para Proof la hora observada en Rust. Coincidieron todos los bytes, incluidos ambos flujos de consola. Los [resultados de Windows](results/windows/proof.json) y [de Linux](results/linux/proof.json) conservan por separado la comparación independiente y el control de reloj.

**C2PA.** Se probaron PS256, PS384, PS512, ES256, ES384, ES512 y Ed25519, con variaciones de mayúsculas y guiones. Los dos programas también firmaron con el manifiesto técnico ausente o con contenido JSON inválido. El enlace se comprobó según el comportamiento de Python. Las nueve exportaciones de cada programa conservan los mismos píxeles de 16 bits y perfil ICC. Se cotejaron las acciones, el enlace al original, la regeneración de Proof y la lectura de ambos verificadores. Se usaron claves desechables, certificados de prueba sin confianza pública y un servidor local de sellado. Los nueve TIFF firmados por separado difieren en bytes y cambian sus informes. Se mantienen los 13 rechazos idénticos y las nueve diferencias en [Windows](results/windows/variants.json) y [Linux](results/linux/variants.json). La identidad local C2PA incompleta sigue pendiente. Rust evita reemplazar las claves existentes.

**Serie general.** Linux y Windows completaron los 20 escenarios. En la [segunda ejecución de Windows](results/windows/repeat-suite.json) Python falló al acceder al perfil sRGB y se completaron 46 de las 54 verificaciones. La [primera ejecución](results/windows/cases.json) se conserva íntegra.

**Contraseña incorrecta.** La [primera serie Proof en Linux](results/linux/proof-first.json) se interrumpió en el caso 18 por una diferencia en el mensaje al rechazar una clave cifrada. Python informó de una longitud ASN.1 inválida y Rust de contraseña incorrecta. Se mantuvo el código 2. La serie repetida con material nuevo completó los 27 casos. En las cinco repeticiones adicionales de C2PA por sistema coinciden cinco mensajes en [Linux](results/linux/password.json) y cuatro en [Windows](results/windows/password.json). En el segundo intento de Windows se comprobó que la huella de la línea y la salida de error completa corresponden al mismo mensaje ASN.1, con el prefijo del firmante C2PA. Ambas diferencias siguen abiertas.

**Lote paralelo en Windows.** En las dos series generales, las tres repeticiones independientes y un control adicional, [Rust terminó los seis lotes y Python terminó cinco](results/windows/parallel.json). Se conserva el [registro histórico de 15 ensayos](results/windows/historical-parallel.json) por separado. El [diagnóstico de esta revisión](results/windows/diagnosis.json) alternó seis lotes sin perfil previo y seis con el perfil ya copiado. Python falló en cuatro de los primeros y completó los seis últimos. Las cuatro trazas terminan en [la copia del perfil sRGB](../../src/probraw/profile/generic.py#L120), con error 32 de Windows. Los procesos de la referencia comparten ese destino. [Rust prepara una copia por lote](../app/src/batch.rs#L465) y completó los doce. Esta diferencia de comportamiento requiere revisión. Todos los ensayos de firma mantienen la exigencia de equivalencia binaria.

## Comprobar el diseño

El [comparador sin conexión](../target/probraw-comparacion-glknuyku.html) muestra Python a la izquierda y Rust a la derecha. Elegir el sistema, la vista y el tamaño. Usar **Escala 1∶1** y desplazar la separación con el ratón o con las flechas. Se comprobaron los tres selectores, las vistas individuales y la escala natural de las 108 parejas en Chromium sin pantalla.

Se tomaron siete vistas con el escritorio del paquete, incluidas las tres pestañas, y cinco con una copia instrumentada. Estas últimas muestran A/B, curva tonal, cuentagotas, tabla y fichas. La prueba usa Qt sin pantalla a escala 1. Se pidieron 1.800 × 1.020, 1.440 × 900 y 1.366 × 768. En el último tamaño las dos ventanas alcanzaron una altura mínima real de 890 en Windows y 858 en Linux. El recuento incluye la ventana entera, sin recortes, máscaras ni tolerancias.

| Píxeles distintos a 1.800 × 1.020 | Sesión | Ajustar / Aplicar | Cola de Revelado |
| --- | ---: | ---: | ---: |
| Windows con Qt 6.11.0 | 0 | 0 | 0 |
| Linux con Qt 6.2.4 | 3.998 | 7.245 | 1.547 |
| [Linux con Qt 6.11.0](results/sharedqt/visual.json) | 0 | 0 | 0 |

| Píxeles distintos a 1.800 × 1.020 | A/B | Curva tonal | Lab vacío | Lab tabla | Lab fichas |
| --- | ---: | ---: | ---: | ---: | ---: |
| Windows con Qt 6.11.0 | 0 | 0 | 0 | 0 | 0 |
| Linux con Qt 6.2.4 | 7.601 | 5.714 | 7.536 | 7.536 | 7.562 |
| [Linux con Qt 6.11.0](results/sharedqt/visual.json) | 0 | 0 | 0 | 0 | 0 |

Coinciden los 25 rectángulos y las 1.036.800 componentes por búfer en sRGB y en la representación de pantalla en las nueve configuraciones. Las 72 capturas con la misma versión de Qt coinciden. El paquete de Windows incluye Qt. En Linux se ejecutó el mismo binario con dos entornos de bibliotecas. El control con Qt 6.11.0 utiliza los binarios nativos de Qt de la distribución de PySide6. El paquete de Linux no incluye Qt y el escritorio Rust no invoca Python.

**Cargas lentas.** Una prueba anterior en Linux con Qt 6.11.0 mostró 13.685 píxeles diferentes en cuatro capturas. Python conservaba la barra de fin de carga y Rust ya estaba en reposo. Se preservan las [huellas y coordenadas](results/sharedqt/progress.json). En la revisión actual se muestran el estimado, el tiempo restante y el estado final durante 1,8 segundos. El ensayo compara por separado diez estados de la barra con reloj controlado y las capturas completas en reposo. No se exige que el tiempo real de ambos procesos sea idéntico para comparar una vista en reposo. Los tiempos reales y el comportamiento en un monitor siguen pendientes de revisión.

**Lecturas Lab.** El cambio de grupo actualiza el resumen y conserva las diferencias de la última medición en la tabla, como en la referencia. Al actualizar la tabla cambian 15 celdas, tres por muestra. En la primera fila, por ejemplo, DE76 pasa de 0,03 a 41,58 en ambos programas. La última lectura conserva su texto. Las pruebas comparan los datos antes de editar, inmediatamente después y tras actualizar, y comprueban deshacer y reabrir. Como ayuda adicional en Rust, los encabezados indican la referencia y la tecla de actualización de la plataforma, F5 en Windows. El atajo funciona con la tabla enfocada y queda sujeto a revisión.

## Criterio de cierre

La revisión de los registros de Rust Anything en Windows confirma 18 unidades y 11.942 casos previamente comparados. En la copia de WSL2 faltan las grabaciones locales de esas unidades. Se comprobaron los fuentes y se ejecutaron directamente los ensayos descritos arriba en ambos sistemas. Rust Anything mantiene [1.288 entradas en Windows](results/windows/obligations.json) y [1.289 en Linux](results/linux/obligations.json) sin cobertura reconocida. Incluyen utilidades y catálogos de traducción. No se han aplicado exenciones. Craft Anything se ha utilizado para comprobar recorridos completos y revisar archivos y ventanas en cada paso. Quedan la cobertura de la [matriz funcional](../migration/matriz.html), las diferencias anteriores, la prueba con monitor físico, Linux de escritorio, macOS y los instaladores. La referencia llegó a cerrarse en Linux con un QThread activo. El ensayo espera ahora al hilo antes de su eliminación y comprueba el cierre. La aplicación original permanece intacta. Una compilación anterior de Windows emitió un aviso del enlazador GNU sobre la sección `.drectve` de una biblioteca de la carta. Los binarios superaron las pruebas indicadas, aunque queda revisar el aviso. No se ha instalado ni publicado esta revisión.
