# ProbRAW 0.4.4 en Rust · Configuración y firma

15 de diciembre de 2026 · Referencia Python `ec38bcf8cd220bcbe6ed025a5c147c5bb5ebe0f8` · Objetivo abierto

[Comparador de 176 parejas de capturas](../target/configuracion-uzw0ghuf/ProbRAW-configuracion.html) · [Pruebas reproducibles](REPRODUCIR.md) · [Fuentes y resultados](../target/probraw-0.4.4-rust-fuentes-uzw0ghuf.zip) · [Huellas](paquetes.sha256)

| Sistema | Versión portátil | Instalador de prueba |
| --- | --- | --- |
| Windows x64 | [ZIP](../target/configuracion-uzw0ghuf/ProbRAW-0.4.4-rust-windows-x64.zip) | [Inno Setup](../target/configuracion-uzw0ghuf/ProbRAW-0.4.4-rust-windows-x64-Setup.exe) |
| Ubuntu 22.04 amd64 en WSL2 | [TAR.GZ](../target/configuracion-uzw0ghuf/ProbRAW-0.4.4-rust-ubuntu-22.04-amd64.tar.gz) | [DEB](../target/configuracion-uzw0ghuf/probraw_0.4.4~rust1_amd64.deb) |

**Importante para quien usara una versión Rust anterior.** El botón para generar una identidad local Proof podía guardar una clave privada sin cifrar aunque se hubiera escrito una frase. La corrección protege las claves nuevas si se proporciona una frase. Cargar una identidad existente conserva sus bytes y su protección original. No se han leído ni modificado identidades de trabajo. La prueba utilizó identidades desechables. Conviene comprobar la protección de cualquier clave generada con ese botón en una versión anterior antes de reutilizarla.

## Cambios que se pueden comprobar

- El diálogo vuelve a tener las tres pestañas originales, con las posiciones, ayudas y controles de la referencia. General ofrece español, el único idioma habilitado en esta revisión de Python. Firma / C2PA conserva las rutas, los firmantes, el algoritmo y la URL del servidor de sellado. Las contraseñas se quedan en la sesión.
- Se lee la configuración de ProbRAW del sistema o el INI indicado mediante `PROBRAW_SETTINGS_DIR` o `NEXORAW_SETTINGS_DIR`. Cuando falta una opción, se consulta la configuración anterior de Rust en `Desktop.ini`. Las pruebas de migración se hicieron con INI aislados. La configuración de un usuario real no se ha usado para las pruebas.
- La vista previa, las muestras y el comparador de gamas utilizan el perfil manual solo cuando se activa y la ruta existe. Volver al modo del sistema conserva la ruta escrita. Se muestran la política de resolución 1∶1, los controles de detección y el destino del PNG. El perfil del monitor se aplica a la visualización.
- Limpiar caché pide confirmación y reconoce las vistas, el destramado y las miniaturas del usuario y de la sesión. En la prueba se canceló y después se eliminaron tres entradas sintéticas. Se preservó la medición MTF. El limpiador conserva archivos ajenos y evita seguir enlaces. El caso de carpetas mixtas puede producir recuentos distintos de los de la eliminación recursiva de Python. Queda pendiente su revisión.
- La vista usa Qt 6 Widgets con un adaptador C++ y el procesamiento se hace en Rust. Los paquetes no incluyen el intérprete Python. Los ensayos conservan Python para obtener y comprobar la referencia.

## Evidencia visual

| Prueba | Coincidencias completas | Alcance |
| --- | ---: | --- |
| Antes de corregir | 0/10 | [Windows](results/windows/antes.json) y [Ubuntu](results/linux/antes.json). Cinco estados de Configuración en cada plataforma. |
| Configuración tras corregir | 10/10 | [Windows](results/windows/ajustes.json) y [Ubuntu](results/linux/ajustes.json). Sonda Qt de prueba, 760 × 620, escala 1. |
| Configuración desde el menú | 5/5 | [Ubuntu X11](results/linux/dialogo.json). Ejecutable de distribución sin instrumentar, clics reales en una pantalla virtual privada, 96 ppp. |
| Tres pestañas principales y estados del editor | 36/36 y 36/36 | [Windows en repetición](results/windows/visual.json) y [Ubuntu](results/linux/visual.json). 25 controles y dos planos RGB en cada tamaño. |
| Menús, edición y navegación | 43/43 | [Ubuntu X11](results/linux/general.json). Tres tamaños, incluida la vista de sesión. |
| Primera pasada de Windows | 33/36 | [Registro completo](results/windows/primera.json). La referencia notificó también un temporizador pendiente tras destruir un control. |

La serie final contiene **130 parejas idénticas**. El visor añade las diez parejas previas a la corrección y las 36 de la primera pasada de Windows. En total conserva 163 coincidencias y 13 diferencias en 176 parejas. En la primera pasada cambiaron 13.180 píxeles por vista en tres estados del panel de muestras a 1800 × 1020. El rectángulo de la diferencia va de (12, 72) a (1788, 112), en la barra de progreso. Se mantuvieron los valores y las acciones. La repetición se realizó sin cambiar el programa. Ninguna región se excluye del recuento. El tamaño solicitado 1366 × 768 puede crecer hasta el mínimo del contenido.

## Pruebas funcionales

| Medición | Windows x64 | Ubuntu en WSL2 |
| --- | ---: | ---: |
| Pruebas Rust de consola y editor, incluido NEF | [43 + 44](results/windows/checks.json) | [43 + 45](results/linux/checks.json) |
| Casos de argumentos y de procesos | [1.492](results/windows/arguments.json) + [32](results/windows/processes.json) | [1.492](results/linux/arguments.json) + [32](results/linux/processes.json) |
| TIFF iguales byte a byte | [38/38](results/windows/images.json) | [38/38](results/linux/images.json) |
| Auditorías NPZ de NEF | [5/5](results/windows/nef.json) | [5/5](results/linux/nef.json) |
| Procesos con el mismo código de salida | 39/39 | 39/39 |
| Procesos idénticos incluyendo todos los archivos y la salida | 36/39 | 38/39 |
| Exportaciones con verificación de Proof y C2PA | [6/6](results/windows/firmas.json) | [6/6](results/linux/firmas.json) |
| Paquete extraído, consola, editor, inspector y sesiones | [678 archivos](results/windows/packages.json) · [regresión](results/windows/regression.json) | [208 archivos](results/linux/packages.json) · [regresión](results/linux/regression.json) |

La sonda de firma usa una autoridad de tiempo local y una carpeta temporal. Para cada identidad se reveló un TIFF, un DNG y un lote de DNG. La segunda identidad utiliza la clave Proof cifrada generada en el propio diálogo y una clave privada C2PA protegida. Se verificaron los doce resultados y no se detectó delegación. Las comprobaciones de identidad incluyen huella SHA-256 de la clave pública, firma y verificación, rechazo de una contraseña errónea, reutilización sin sobrescritura y ausencia del secreto en las preferencias tras reiniciar.

Rust Anything validó 775/775 grabaciones de Proof, 193/193 casos nuevos con semilla 38029565 y 46 reservados con semilla 523443015. Esas grabaciones cubren 210 de 418 líneas de la referencia de Proof. La comprobación de las 18 unidades suma [11.942 grabaciones](../units.json). La medida de la llamada completa funcionó. La medición aislada del banco generado falló al interpretar un objeto como ruta. No se deduce de ella un rendimiento del núcleo. Clippy pasó con `--deny clippy::all`. El enlazador de las sondas Windows avisó de `.drectve` al enlazar bibliotecas nativas.

## Por qué continúa abierto el objetivo

- Con la hora documental común coinciden los tres lotes de imagen por sistema y los 11 casos Proof válidos. En tiempo real hay diferencias en tres lotes en Windows y uno en Ubuntu. De las 27 pruebas de Proof, en [Windows](results/windows/proof.json) difieren 11 documentos y en [Ubuntu](results/linux/proof.json) difieren 4. Coinciden los 16 rechazos en cada sistema.
- De las 22 pruebas C2PA por sistema coinciden los 13 rechazos. Los nueve resultados firmados independientemente difieren en bytes en [Windows](results/windows/variants.json) y [Ubuntu](results/linux/variants.json). El diagnóstico sigue indicando la biblioteca nativa real, mientras que Python indica su módulo y sus bibliotecas. Salida estándar e informe difieren en `module_path` y `native_libraries`. Se mantienen los [resultados Windows](results/windows/diagnostics.json) y los [de Ubuntu](results/linux/diagnostics.json).
- El inventario de Rust Anything mantiene 1.288 entradas sin acreditar en Windows y 1.289 en Ubuntu, sin exenciones. Incluye scripts y elementos que no se corresponden individualmente con funciones de usuario. Las rutas fuera de cobertura de la consola autónoma mantienen el código 125.
- Continúan abiertas las diferencias temporales de [las pruebas de nitidez](../distribucion/RESULTADO.md), el tratamiento de identidades incompletas o enlaces, el uso de monitores físicos, la instalación y desinstalación y la ejecución nativa de macOS. El DEB comparte las rutas de la referencia. No se ha instalado ni publicado ninguna versión. No se han aceptado diferencias en nombre del usuario.
