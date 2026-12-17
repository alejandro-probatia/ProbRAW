# Revelado RAW, TIFF y colorimetría

Estudio inicial de la referencia Python. Consultar [el mapa de implementación](../MAP.md) para conocer las funciones ya integradas y sus límites.

Referencia de ProbRAW `ec38bcf` (0.4.4), revisada el 14 de diciembre de 2026 en Windows. Se analizaron el código, las dependencias instaladas y los archivos de prueba. Las bibliotecas Rust que se citan son candidatas. La equivalencia queda pendiente de medición.

## Qué debe quedar registrado

En cada ejecución conviene guardar la entrada y la receta por SHA-256, las versiones y capacidades de los motores, la salida estándar, los errores, el código de salida, los archivos creados y sus hashes. Usar copias de prueba y controlar el estado inicial de la caché. [Rust Anything](https://github.com/erkamyaman/rust-anything/blob/main/docs/whole-apps.md) permite registrar y reproducir los comandos. Para localizar divergencias en los binarios conviene comparar también etiquetas, canales y muestras decodificadas.

Los tres archivos `testdata/batch_images/session_001.tiff`, `session_002.tiff` y `testdata/charts/synthetic_colorchecker.tiff` dieron el mismo SHA-256 con `Get-FileHash`.

```text
9e8f73d43e9288713fc17634af77abea82dbb23ed87bc8e203332c22e93a23cc
```

El [manifiesto](../../testdata/regression/MANIFEST.json) exige ese mismo valor para las dos salidas y las dos auditorías. Hay **dos casos y un solo contenido de entrada**. La [prueba de regresión](../../tests/regression/test_canonical_hashes.py) protege los bytes del archivo completo. Hay que conservarla y añadir imágenes independientes con ajustes que cambien los píxeles.

## LibRaw y rawpy

El [proyecto](../../pyproject.toml) declara `rawpy>=0.26`. La consulta de `importlib.metadata`, `rawpy.libraw_version` y `rawpy.flags` en el entorno local mostró `rawpy-demosaic 0.10.1`, LibRaw 0.18.7 y los paquetes GPL2 y GPL3 activos. [compat.py](../../src/probraw/raw/compat.py) contempla diferencias en la apertura de archivos con este paquete. Registrar esa combinación antes de cambiar el motor.

El primer candidato es la [API C de LibRaw](https://www.libraw.org/docs/API-C.html) con una biblioteca de la misma versión y capacidades. [rsraw-sys 0.1.1](https://docs.rs/rsraw-sys/0.1.1/rsraw_sys/) contiene LibRaw 0.21.3 según el encabezado `LibRaw/libraw/libraw_version.h` del paquete consultado, y su [compilación rechaza MSVC](https://github.com/Hexilee/rsraw/blob/aa40118ef58029aa8e0c6fe38bea45b3d9e3c388/rsraw-sys/build.rs#L12-L14). [Rawler](https://docs.rs/rawler/latest/rawler/) ofrece otro decodificador para una comparación independiente. Cada cambio de motor requiere una serie propia de mediciones.

En [pipeline.py](../../src/probraw/raw/pipeline.py) se fijan 16 bits, orientación sin giro, demosaico, balance, negro, saturación, gamma y brillo. Varios difieren de los [valores por defecto de rawpy](https://letmaik.github.io/rawpy/api/rawpy.Params.html). La auditoría captura RGB lineal de cámara antes de exposición y curva. Con un RAW y salida RGB estándar, el revelado para exportar puede requerir otra conversión.

**Prueba propuesta.** Reproducir [los casos de LibRaw](../../tests/test_pipeline_libraw.py) y añadir el NEF real del repositorio con balance fijo y de cámara, DCB y AMaZE, salida lineal y sRGB, con y sin caché. Comprobar dimensiones, orientación, muestras de cada canal, recorte de bordes y respuesta ante un algoritmo ausente. Separar los archivos simulados de pocos bytes para los errores de lectura.

## NumPy, OpenCV y TIFF

El entorno local tiene NumPy 2.4.6, OpenCV 4.13.0.92, tifffile 2026.5.15 e imagecodecs 2026.5.10.

La [medición del original](../fixtures/reference_tiff.py) confirmó que en el TIFF con compresión JPEG, la etiqueta `BitsPerSample` indica 12 y el espacio es YCbCr. La matriz devuelta por el lector es de tipo `uint16`. Comprobar solo el tipo ocultaría esta diferencia. Las [huellas de control](../fixtures/tiff.json) cubren ese resultado, los otros cuatro modos, la etiqueta 34675 y la cuantización. El límite en [utils.py](../../src/probraw/core/utils.py) se compara con `source.size`, que incluye los canales, y las filas por bloque se calculan con la anchura.

- [utils.py](../../src/probraw/core/utils.py) recorta en `float32`, multiplica por 65535 y redondea con [numpy.rint](https://numpy.org/doc/stable/reference/generated/numpy.rint.html). Con [ndarray](https://docs.rs/ndarray/latest/ndarray/) o un búfer RGB contiguo, usar [f32::round_ties_even](https://doc.rust-lang.org/std/primitive.f32.html#method.round_ties_even). Ensayar empates, extremos y el cambio de procesamiento por bloques al superar cuatro millones de píxeles.
- [sampling.py](../../src/probraw/chart/sampling.py) redondea coordenadas, rellena el polígono, marca saturación si algún canal alcanza 0,999 y recupera los píxeles originales si todos se excluyen. [opencv::imgproc::fill_poly](https://docs.rs/opencv/latest/opencv/imgproc/fn.fill_poly.html) permite conservar la rasterización de OpenCV. Contrastar la máscara completa, los píxeles del borde, las proporciones excluidas y la media recortada con [los casos de muestreo](../../tests/test_detection_sampling.py).
- La lectura con `tifffile.TiffFile` del TIFF canónico mostró RGB de 720 × 480, 16 bits por canal, una tira sin comprimir en el desplazamiento 224 y etiqueta de software `tifffile.py`. Cambiar la disposición o la etiqueta puede alterar la huella aun con píxeles idénticos. El [escritor TIFF de Rust](https://docs.rs/tiff/latest/tiff/encoder/enum.Compression.html) ofrece LZW, Deflate, PackBits y salida sin comprimir. Para JPEG y Zstd evaluar [libtiff-sys](https://docs.rs/libtiff-sys/latest/libtiff_sys/) y comprobar los códecs realmente disponibles a 16 bits. Verificar los [cuatro modos de compresión exigidos](../../tests/test_utils.py), el perfil ICC de la [etiqueta 34675](https://libtiff.gitlab.io/libtiff/functions/TIFFSetField.html) cuando corresponda y el versionado de salidas existentes.

## ArgyllCMS y Colour

Conviene mantener [colprof](https://www.argyllcms.com/doc/colprof.html) y [xicclu](https://www.argyllcms.com/doc/xicclu.html) mediante [std::process::Command](https://doc.rust-lang.org/std/process/struct.Command.html), conservando la búsqueda de ejecutables y la ejecución sin ventana de [external.py](../../src/probraw/core/external.py). [builder.py](../../src/probraw/profile/builder.py) escribe [TI3](https://www.argyllcms.com/doc/ti3_format.html) en ASCII, con `INPUT`, `XYZ_RGB`, escala porcentual, seis decimales y orden de parches estable. Los argumentos predeterminados de creación son `-qm -al -u -R`. La validación consulta el ICC generado con `-v0 -ff -ir -pl` y RGB en 0–1. La matriz de mínimos cuadrados tiene su propio diagnóstico. [LittleCMS en Rust](https://docs.rs/lcms2/latest/lcms2/) es un candidato para transformaciones entre perfiles.

[Colour 0.4.7](https://colour.readthedocs.io/en/latest/generated/colour.Lab_to_XYZ.html) usa D65 por defecto en esa función. ProbRAW especifica D50 y observador de 2°, con `xy = [0.3457, 0.3585]` y `XYZ = [0.9642956764295677, 1, 0.8251046025104605]` en la instalación observada. Probar [palette en f64 para CIEDE2000](https://docs.rs/palette/latest/palette/color_difference/trait.Ciede2000.html) frente a [Colour](https://colour.readthedocs.io/en/latest/generated/colour.difference.delta_E_CIE2000.html), y [SVD de nalgebra](https://docs.rs/nalgebra/latest/nalgebra/linalg/struct.SVD.html) frente a `numpy.linalg.lstsq`, incluyendo matrices de rango deficiente.

**Prueba propuesta.** Reutilizar [test_colorimetry.py](../../tests/test_colorimetry.py) con ΔE76 de 13 y ΔE2000 de 2,0425 ± 0,0005 para sus parejas concretas. Comparar por parche, media, mediana, máximo y [percentil 95 con interpolación lineal](https://numpy.org/doc/stable/reference/generated/numpy.percentile.html). Añadir un perfil real con las mismas versiones de ArgyllCMS, parches sin referencia Lab y errores de herramienta ausente o salida incompleta. Documentar las diferencias de tiempo de creación de TI3 por separado. Las tolerancias de una prueba concreta solo se aplican a esa prueba.
