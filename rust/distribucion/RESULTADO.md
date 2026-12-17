# ProbRAW 0.4.4 en Rust · Distribución local

15 de diciembre de 2026 · Migración en curso · Referencia Python `ec38bcf8cd220bcbe6ed025a5c147c5bb5ebe0f8`

[Guía de uso](USO.md) · [Pruebas reproducibles](REPRODUCIR.md) · [Verificador](comprobar.py) · [Comparador de ventanas](../target/probraw-distribucion-c1mnu_1l.html) · [Fuentes y evidencia](../target/probraw-0.4.4-rust-fuentes-c1mnu_1l.zip) · [SHA-256 de la entrega](paquetes.sha256)

## Paquetes y alcance

| Plataforma | Descarga local | Verificado en esta revisión |
| --- | --- | --- |
| Windows x64 | [ZIP](../target/ProbRAW-0.4.4-rust-windows-x64.zip) · [Instalador](../target/ProbRAW-0.4.4-rust-windows-x64-Setup.exe) | Extracción del ZIP en ruta Unicode, 678 archivos más inventario, consola, editor, herramientas e identidad de los ejecutables. Compilación y huella del instalador. |
| Ubuntu 22.04 amd64 en WSL2 | [TAR.GZ](../target/ProbRAW-0.4.4-rust-ubuntu-22.04-amd64.tar.gz) · [DEB](../target/probraw_0.4.4~rust1_amd64.deb) | 208 archivos más inventario en ambos formatos. Extracción del DEB sin privilegios, enlaces de los lanzadores, recursos, 65 binarios ELF y [49 dependencias](results/linux/control). |
| macOS | [Ensamblador de la aplicación](macos.py) · [Inspección de dependencias](results/macos/inspection.json) | Inspección estática de nueve bibliotecas arm64 y cinco Intel. LibRaw en Intel sigue como fuente. No hay un ejecutable de macOS validado. |

Se han conservado los programas originales y los cambios locales. Ningún instalador se ha ejecutado en el equipo de trabajo. El instalador de Windows usa un identificador y una carpeta de usuario propios. El DEB emplea las rutas y el nombre de paquete de la versión original. No instalarlo encima de una copia de referencia que se necesite conservar. La instalación, actualización, desinstalación y el uso de monitores físicos quedan por comprobar. Los paquetes son para evaluación local, sin publicación.

## Correcciones verificadas

La revisión sigue los contratos de [Rust Anything](https://github.com/erkamyaman/rust-anything) y el trabajo por recorridos completos de Craft Anything. Para cada caso se registra la entrada, los procesos, sus salidas y lo que ve el usuario. La versión Python permanece como referencia de comparación. La versión distribuida usa Rust, un adaptador C++ para Qt Widgets y bibliotecas nativas. Python interviene en la construcción y las pruebas.

- **Exportación desde el escritorio.** Al cambiar los nombres de los ejecutables de desarrollo a los públicos, la versión anterior dejaba de generar el TIFF. Se reprodujo el fallo en [Windows](results/windows/base.json) y [Ubuntu](results/linux/base.json). Ahora `probraw-ui` localiza a su lado `probraw`. En [Windows](results/windows/isolated.json) y [Ubuntu](results/linux/isolated.json) genera las dos imágenes RGB, los ajustes y el TIFF sin Python en la ruta y sin una variable que indique dónde encontrar la consola.
- **Herramientas y perfiles.** El escritorio y la consola localizan ArgyllCMS en la carpeta de la aplicación. En Windows se incluye la distribución de ExifTool con Perl. En Ubuntu se usa ExifTool del sistema. Con el PATH de prueba sin ArgyllCMS se recuperan los perfiles estándar y coinciden con la selección de Python. Windows prefiere AdobeRGB1998.icc cuando existe y utiliza ClayRGB1998.icm en su ausencia. La comparación entre sRGB y ProPhoto coincide en los 602 puntos Lab de cada superficie, las 600 caras, los indicadores de valores extremos y los recuentos en ambos sentidos, 602 y 2. Se comprueba el contenido exacto de las dos mallas. [ZIP](results/windows/packages.json) · [TAR.GZ y DEB](results/linux/packages.json).
- **C2PA.** La comprobación anterior podía devolver éxito sin biblioteca válida. En la versión autónoma se valida la huella y versión del SDK instalado. Una biblioteca ausente o dañada produce código 2 e informe de indisponibilidad. Con el SDK disponible coinciden estado, código, disponibilidad, versión de referencia, API ausente, mensaje y canal de errores. Cambian `module_path` y `native_libraries`, que apuntan a la biblioteca real. La salida estándar y el informe escrito se registran como diferentes hasta su revisión. [Windows](results/windows/diagnostics.json) · [Ubuntu](results/linux/diagnostics.json).
- **AMaZE.** Coinciden informe, mensajes y código de salida. Windows devuelve 0 y Ubuntu devuelve 2 porque su LibRaw carece del paquete de demosaico GPL3. El diagnóstico de ausencia en Linux no acredita el uso de AMaZE en esa plataforma.

## Resultados de consola y escritorio

| Prueba | Windows | Ubuntu en WSL2 |
| --- | ---: | ---: |
| Pruebas Rust de consola y escritorio | [43 + 43](results/windows/checks.json) | [43 + 43](results/linux/checks.json) |
| Comprobaciones de ensamblado | [9/9](results/windows/assembly.json) | [9/9](results/linux/assembly.json) |
| Argumentos y ayuda | [1.492/1.492](results/windows/arguments.json) | [1.492/1.492](results/linux/arguments.json) |
| Procesos con flujos y códigos de salida | [32/32](results/windows/processes.json) | [32/32](results/linux/processes.json) |
| Proof, creación de perfiles, ICC, lotes y argumentos | [5/5](results/windows/battery.json) | [5/5](results/linux/battery.json) |
| Comparación directa de procesos de imagen | [37/39](results/windows/images.json) | [38/39](results/linux/images.json) |
| TIFF de imagen exactos en esa serie | 38/38 | 38/38 |
| Regiones NPZ de NEF, 230 × 308 × 3 | [5/5](results/windows/nef.json) | [5/5](results/linux/nef.json) |
| Ajustes y resultados del editor tras extraer | [40/40](results/windows/regression.json) | [40/40](results/linux/regression.json) |
| Informes del inspector y sesiones reabiertas | 5 + 6 | 5 + 6 |
| Intentos de retorno a Python rechazados | 23/23 | 23/23 |

Los 39 procesos de imagen por sistema coinciden en el código de salida y en stderr. Con reloj civil real difieren stdout, documentos Proof y el manifiesto de los lotes con y sin ExifTool en Windows y del lote sin ExifTool en Ubuntu. Al usar la misma hora documental en los tres controles de lote se obtiene igualdad exacta. La prueba sin ExifTool usa los ejecutables autónomos antes de añadir las herramientas al paquete.

Las [22 variantes C2PA en Windows](results/windows/variants.json) y [Ubuntu](results/linux/variants.json) incluyen nueve casos firmados y trece rechazos. Se probaron siete algoritmos con certificados temporales y sellado en un servidor local. Para las firmas correctas coinciden imagen, profundidad y perfil. Las verificaciones cruzadas de C2PA y Proof pasan, con la salvedad de la confianza en el certificado de prueba. En cada pareja los bytes del TIFF firmado y sus documentos derivados son diferentes.

En los [27 ensayos de Proof de Windows](results/windows/proof.json) y [Ubuntu](results/linux/proof.json) coinciden los dieciséis rechazos. De las once ejecuciones sin error, difieren once en Windows y ocho en Ubuntu con reloj real. Al compartir la hora coinciden las once por sistema. El caso con clave pública ajena conserva el fallo posterior al verificar. No se incluyen originales privados, secretos ni claves de prueba.

## Diseño e interacción

El [comparador](../target/probraw-distribucion-c1mnu_1l.html) contiene 343 parejas de ventanas completas a la misma escala. Se han recorrido las once series, la separación por teclado, el modo 1∶1 y la carga de las 686 imágenes con [Playwright](results/visor.json). El verificador vuelve a contar las diferencias sobre los PNG sin recortes ni máscaras.

| Serie | Ventanas idénticas |
| --- | ---: |
| [Windows Qt](results/windows/visual.json) y [Ubuntu Qt](results/linux/visual.json) | 72/72 |
| [TIFF](results/linux/general.json), [JPEG](results/linux/jpeg.json) y [PNG](results/linux/png.json) en X11 | 129/129 |
| [Muestras](results/linux/real.json) y [muestras a hora fija](results/linux/control.json) | 70/70 |
| Nitidez con [hora real](results/linux/nitidez.json) y [hora fija](results/linux/mtf_control.json) | 9/18 y 12/18 |
| Repetición aislada con [hora real](results/linux/nitidez2.json) y [hora fija](results/linux/mtf_control2.json) | 13/18 y 13/18 |
| **Total** | **318/343** |

En cada plataforma coinciden 25 controles y dos planos RGB para cada una de las tres dimensiones solicitadas. Las vistas incluyen las tres pestañas, menús y acciones de edición. Las cinco vistas adicionales por tamaño usan una compilación instrumentada de prueba. X11 usa los programas extraídos y un servidor Xvfb privado a 96 ppp y escala 1. La altura mínima efectiva puede superar los 768 píxeles solicitados. El visor muestra las dimensiones reales.

Las 25 diferencias afectan a indicadores de tiempo o mensajes temporales de estado. En las dos repeticiones aisladas varían 140 píxeles de la franja de duración en cinco estados cada vez. La hora civil compartida no congela el cronómetro de ejecución. Las curvas y los valores MTF coinciden. En la prueba con reloj real difieren las fechas de los trece archivos de muestras y los dos de nitidez. Con reloj civil común los quince coinciden.

## Condición de cierre

`rust-anything obligations . --check --json` devuelve 1. Hay 1.288 entradas sin acreditar en Windows y 1.289 en Ubuntu, sin exenciones. El inventario incluye scripts, traducciones y casos que la herramienta no enlaza automáticamente. No equivale al número de funciones pendientes. La compilación autónoma devuelve 125 ante operaciones sin cobertura. Clippy pasó con `--deny clippy::all`. En Windows consta el aviso de importación sin uso de `expand` y en la compilación instrumentada el aviso del enlazador de `chart-pixels`.

Siguen pendientes las diferencias anteriores, la ejecución física en los sistemas de destino, las pruebas de macOS, otros equipos de captura y las condiciones detalladas en [HANDOFF](../HANDOFF.md). El comprobador de integridad puede devolver 0 mientras el control estricto devuelve 1. No se ha aprobado ninguna excepción nueva ni se han sustituido los lanzadores de producción.
