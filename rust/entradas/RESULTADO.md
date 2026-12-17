# ProbRAW 0.4.4 · Lectura de imágenes y lotes interrumpidos

**16 de diciembre de 2026. Migración en validación.** En la serie de 74 pruebas de entrada por sistema la versión anterior coincidía con Python en 36. La nueva coincide en 72 en Windows x64 y en 74 en Ubuntu 22.04 amd64 sobre WSL2. En ambos sistemas se ha eliminado la salida 125 en los 36 casos de esta serie que antes carecían de respuesta autónoma.

[Paquetes y fuentes](../README.md) · [Comparador sin conexión](../target/entradas-3850ov1d/ProbRAW-entradas.html) · [Huellas](paquetes.sha256) · [Revisión del visor](../aumento/RESULTADO.md) · [Matriz de funciones](../migration/matriz.html)

## Pruebas sobre los ejecutables

| Casos idénticos a la referencia | Windows | Ubuntu |
| --- | ---: | ---: |
| Entradas con ExifTool, versión anterior | [22/48](results/windows/base.json) | [22/48](results/linux/base.json) |
| Entradas sin ExifTool, versión anterior | [14/26](results/windows/base_sin.json) | [14/26](results/linux/base_sin.json) |
| Entradas con ExifTool, versión nueva | [47/48](results/windows/final.json) | [48/48](results/linux/final.json) |
| Entradas sin ExifTool, versión nueva | [25/26](results/windows/final_sin.json) | [26/26](results/linux/final_sin.json) |
| Repetición con ExifTool desde ZIP o DEB | [47/48](results/windows/paquete.json) | [48/48](results/linux/paquete.json) |
| Cabeceras adicionales, TIFF renombrado y nombres con guion | [7/9](results/windows/adicional.json) | [7/9](results/linux/adicional.json) |
| NEF real, dos nombres y lectura sin ExifTool | [2/3](results/windows/nombres.json) | [3/3](results/linux/nombres.json) |
| Mensajes finales de error por lote, versión anterior | [0/7](results/windows/lote0.json) | [0/7](results/linux/lote0.json) |
| Mensajes finales de error por lote, versión nueva | [7/7](results/windows/lote.json) | [7/7](results/linux/lote.json) |

La medición sigue el [método Craft Anything aplicado a este proyecto](../functional/INFORME.md) y las [reglas de equivalencia de Rust Anything](../RULES.md). La línea base usa los binarios de la revisión del visor. Las filas de repetición y las series independientes se cuentan por separado. [La prueba de entradas](diferencial.py) compara el código, la salida estándar, la salida de errores y los nombres y SHA-256 de los archivos producidos. Ambos procesos utilizan copias con los mismos nombres y fechas de entrada. La fecha del último acceso forma parte del informe de ExifTool. En Windows se restaura antes de leer la copia y en Linux se fija de antemano para evitar que cambie por la lectura. Se compara el informe completo sin editar su contenido.

En la serie principal coinciden **los 74 códigos de salida, los 20 informes de metadatos y los seis TIFF por sistema**. De los 74 códigos, 42 corresponden a ejecuciones correctas y 32 a errores esperados. El revelado de un PNG sin extensión, el de otro con extensión arbitraria y el de un JPEG renombrado generan sus tres TIFF finales y tres de auditoría. La serie adicional incluye un TIFF con otro sufijo y seis errores de cabecera. La identificación por contenido cubre las familias ensayadas. No se ha acreditado la totalidad de formatos y variantes admitidos por Pillow o tifffile.

### Cambios de producción

- [Lectura RAW](../app/src/raw.rs) y [adaptador LibRaw](../app/src/libraw.rs). Se conserva el error de apertura o decodificación hasta la salida de consola y la interrupción del lote. La ausencia de etiquetas EXIF permite calcular la huella y revelar la fotografía. Con ExifTool ausente, el campo de dimensiones de los metadatos queda vacío en las dos implementaciones.
- [Consulta de metadatos](../app/src/metadata.rs). Se procesan carpetas, informes vacíos, tipos JSON inesperados y errores de salida. El nombre del archivo llega a ExifTool después del separador de opciones.
- [Lectura de imágenes](../chart-rs/src/raster.rs) y [revelado](../app/src/develop.rs). Se distingue una firma inválida de una versión incorrecta o una cabecera truncada de TIFF y BigTIFF. La lectura de imágenes sin extensión de TIFF conserva la conversión a RGB de ocho bits de la referencia en los casos comprobados.
- [Procesamiento por lotes](../app/src/batch.rs). Se comprueba el estado del disco después de un fallo, incluida la presencia del directorio de auditoría. Los siete lotes devuelven 2 y no crean un manifiesto de éxito. En los tres con trabajo parcial se conservan seis TIFF idénticos en cada sistema, la mochila de la fotografía y la prueba de firma correspondiente. El ensayo comprueba las huellas de los originales y de un TIFF preexistente. Se genera una identidad desechable local para la prueba y se desactiva C2PA en estos lotes.

### Diferencias pendientes de revisión

1. **Rutas Unicode en Windows.** La referencia devuelve `Input/output error` al abrir `cámara ñ.NEF`. Rust abre el archivo y genera el mismo TIFF que con `camera.NEF`, con SHA-256 `8fda6121e46938ee5b71f464db286d7260f9ab06f7c8254ddc8acffebcb2df5d`. Con `cámara ñ.raw` dañado, ambos devuelven 2. Rust identifica el formato incorrecto y la referencia indica fallo de acceso, tanto con ExifTool como sin él. Se mantienen los tres desacuerdos.
2. **Guion inicial.** Al pasar `-- -carta.tiff` a `raw-info` o `metadata`, la referencia entrega el nombre a ExifTool como opción. Rust lo trata como archivo y obtiene las etiquetas. Cambian dos resultados adicionales en cada sistema. La prueba usa un nombre fijo y conserva las huellas de ambas respuestas.
3. **Salidas de los lotes.** Los procesos paralelos de Python en Windows añaden dos avisos de Colour por la ausencia de Matplotlib en cada uno de los dos lotes. El último mensaje coincide en todos los lotes. Con relojes independientes difieren cinco de seis documentos en Windows y uno de seis en Ubuntu. Las diferencias afectan a fechas de creación, actualización y revelado, hora firmada, huella del contenido firmado y firma. Se conservan las comparaciones de bytes directas y las rutas JSON afectadas.
4. **Entorno y plataformas.** En el diagnóstico C2PA difieren `module_path` y `native_libraries`. AMaZE da resultado positivo en Windows y devuelve `missing_gpl3` y código 2 en Ubuntu igual que Python. Faltan macOS y la comprobación en escritorios físicos. En Windows se ensayó la aplicación extraída del ZIP y se comprobó la estructura de Inno Setup. El instalador no se ejecutó en el sistema del usuario.

## Escritorio y distribución

| Ensayo | Windows | Ubuntu |
| --- | ---: | ---: |
| Pruebas Rust de consola e integración | 46/46 | 46/46 |
| Pruebas de lectura y carta | 5/5 | 5/5 |
| Pruebas de escritorio Rust | 88/88 | 89/89 |
| Consola autónoma, con 20 errores esperados | 40/40 | 40/40 |
| Revelado con balance del NEF de 8.288 × 5.520, archivos idénticos | 4/4 | 4/4 |
| Tres pestañas y estados del escritorio a tres tamaños | [36/36](results/windows/visual.json) | [36/36](results/linux/visual.json) |
| Aplicación y Ctrl+R en X11 a escala 1 | Sin X11 | 46/46 |
| Visor, ventana completa en X11 con tiempo de ajuste | Sin X11 | [1/11](results/linux/pantalla.json) |
| Estados de carpeta, selección y cola al cambiar el orden de entrada | 28/28 | 28/28 |
| TIFF del lote desde la interfaz | 4/4 | 4/4 |
| Informes del panel | 2/2 | 2/2 |

El [comparador](comparar.py) conserva 185 pares directos y 56 controles de navegación con tiempos comunes. De los directos, **163 tienen los mismos píxeles**. Las 22 diferencias se limitan a las cifras del tiempo de ajuste. Los 56 controles coinciden íntegramente. Se comprueba el RGB de las ventanas completas sin excluir las cifras. Las pruebas de navegación muestran las fechas y firmas directas y la repetición con el mismo reloj por separado. La interfaz utiliza Rust y el adaptador C++ de Qt 6 Widgets. Las pruebas de las tres pestañas se realizaron en segundo plano a 1.800 × 1.020, 1.440 × 900 y 1.366 × 768.

En los [paquetes Windows](results/windows/packages.json) se verifican 678 archivos y en los [paquetes Ubuntu](results/linux/packages.json), 208. Los ejecutables autónomos ensayados no delegan en un intérprete Python. La aplicación Python sigue disponible como referencia de comprobación. Se repitieron dos ciclos aislados de instalación, reinstalación, retirada, instalación y purga del DEB, con los archivos del usuario y el estado de dpkg del anfitrión preservados. La firma de escritorio se probó aparte con identidades efímeras y una autoridad de tiempo local.

## Comprobación reproducible

Desde la raíz del proyecto con las fuentes de esta revisión y el entorno de referencia, ejecutar las siguientes órdenes. El primer control comprueba las huellas y los datos de las mediciones. El segundo requiere los paquetes y el HTML juntos en `rust/target/entradas-3850ov1d`. El tercero devuelve 1 mientras falte acreditar la equivalencia. El inventario de Rust Anything conserva [1.288 entradas en Windows](results/windows/obligaciones.json) y [1.289 en Ubuntu](results/linux/obligaciones.json) sin cobertura acreditada, sin exenciones ni declaraciones de aceptación. Cada entrada corresponde a un elemento del código que necesita evidencia de cobertura.

```text
python rust/entradas/comprobar.py
python rust/entradas/comprobar.py --packages
python rust/entradas/comprobar.py --strict
python rust/verify_units.py --sources
rust-anything obligations . --check --json
```

Para generar nuevas mediciones utilizar las [dependencias de compilación](../monitor/REPRODUCIR.md), la referencia original y las muestras locales de `testdata`. Los RAW privados quedan fuera del archivo de fuentes. En Ubuntu añadir `--bundle-qt` a la compilación. Sustituir `CLI` y `EXIFTOOL` por rutas absolutas y `PRIVADO` por una carpeta de pruebas nueva con acceso restringido. Las órdenes que detectan diferencias guardan primero el resultado y después devuelven 1. Los registros completos pueden contener rutas locales. Los resultados guardados en esta carpeta contienen huellas y datos de prueba.

```text
python rust/build_local.py --standalone --nef
cargo test --manifest-path rust/app/Cargo.toml --release --locked --offline --features standalone -- --test-threads=2 --include-ignored
cargo test --manifest-path rust/chart-rs/Cargo.toml --release --locked --offline
cargo test --manifest-path rust/desktop/Cargo.toml --release --locked --offline --features standalone -- --test-threads=2 --include-ignored
python rust/entradas/diferencial.py CLI PRIVADO/final --exiftool EXIFTOOL
python rust/entradas/diferencial.py CLI PRIVADO/final_sin
python rust/entradas/diferencial.py CLI PRIVADO/adicional --adicional --exiftool EXIFTOOL
python rust/entradas/rutas.py CLI PRIVADO/nombres --exiftool EXIFTOOL
python rust/entradas/lotes.py CLI PRIVADO/lote --exiftool EXIFTOOL
```

Repetir la primera serie de 48 entradas con el ejecutable extraído del paquete en `PRIVADO/paquete`. Para comparar con la línea base usar las dos primeras series y los lotes con la versión del visor en carpetas distintas. Las condiciones del [recorrido de carpetas](../aumento/RESULTADO.md#comprobación-reproducible) incluyen una sonda separada, los dos órdenes de entrada y la ventana completa del visor en X11 privado. Los [pasos de firma y pantalla](../monitor/REPRODUCIR.md) y los [de distribución](../distribucion/RESULTADO.md) completan la prueba. Para reconstruir el comparador con los PNG originales se usan las carpetas de Windows en la raíz y las de Linux en `ubuntu/` dentro de `PRIVADO`, con `python rust/entradas/comparar.py PRIVADO`. Cada ejecución nueva requiere conservar sus propios tiempos y huellas.
