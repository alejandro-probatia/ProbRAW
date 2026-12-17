# Control de color del DNG de geometría

**17 de diciembre de 2026 · Complemento al [informe de recorte](../recorte/RESULTADO.md).** Con DCB, el mismo DNG, el mismo perfil ICC por pareja y LibRaw 0.22.2, los 29 TIFF de la compilación de ensayo de Windows coinciden byte a byte con sus equivalentes de Ubuntu. Los paquetes de aplicación conservan su comportamiento anterior. Se mantiene la diferencia de la versión distribuible para revisión.

## Localización de la diferencia

La carpeta [results](results) conserva la [receta](receta.json) aplicada en la prueba, las versiones, los valores de [las etapas medidas](results/valores.npz), las huellas de consola, las pruebas de la interfaz y las comparaciones de TIFF. La muestra es un DNG sintético de 720 × 480. Se eligió una foto con matriz de cámara presente para distinguir este resultado del [caso NEF sin matriz](../color_nef/RESULTADO.md).

| Etapa | Windows habitual frente a Ubuntu | Windows de ensayo frente a Ubuntu |
| --- | --- | --- |
| Mosaico visible del sensor | Idéntico | Idéntico |
| TIFF lineal de auditoría en RGB de cámara | Idéntico | Idéntico |
| ProPhoto lineal con DCB y sin etiqueta ICC | 43.168 de 345.600 píxeles distintos, máximo de 1 en 16 bits | TIFF idéntico |
| Revelado con la receta y los ajustes de interfaz | 29.238 píxeles distintos, máximo de 3 en 16 bits | Todas las muestras RGB de 16 bits idénticas |

El primer resultado distinto entre las etapas observadas aparece al solicitar la salida ProPhoto de LibRaw. Las [dos consolas nativas](lineal.py) reproducen las mismas muestras de cámara y de ProPhoto que las respectivas bibliotecas de referencia. Windows usa LibRaw 0.18.7 para esta foto con matriz válida. Ubuntu usa 0.22.2. La consola de ensayo cambia únicamente la selección del segundo revelador en una copia de compilación para este control. Conserva la ruta de auditoría de cámara. El directorio de instalación, la referencia Python y el código de la aplicación permanecen intactos.

La comprobación independiente [pasos.py](pasos.py) sigue la misma receta y aplica dos parámetros distintos del juego de pruebas. La exposición de la receta es −0,25 EV antes de gamma 1,8. El brillo del panel es −0,25 EV después de gamma. Con el mismo revelador y NumPy 2.4.6 los cálculos intermedios de gamma aún difieren en tres píxeles de coma flotante. Las diferencias desaparecen al redondear a 16 bits. El criterio sobre el archivo final es igualdad de todos los bytes.

## Control de la salida real

Se usaron el mismo escritorio de ensayo de Windows, la misma muestra, la misma receta y una segunda consola compilada de forma aislada. El [control de recorte](../recorte/probar.py) valida las firmas con el TIFF y el RAW. Se compara cada salida con el mismo caso de Ubuntu.

| Control | Perfil común | TIFF iguales |
| --- | --- | ---: |
| [Interior](results/ensayo/igual.json) | Windows | 7 de 7 |
| [Interior](results/ensayo/perfil.json) | Ubuntu | 7 de 7 |
| [Recorte inverso](results/ensayo/limites.json) | Ubuntu | 7 de 7 |
| [Nivelado horizontal](results/ensayo/nivel.json) | Ubuntu | 4 de 4 |
| [Nivelado vertical](results/ensayo/vertical.json) | Ubuntu | 4 de 4 |

Los 29 archivos incluyen reaperturas y repeticiones. Son una serie de diagnóstico independiente de las 50 exportaciones principales por plataforma. La coincidencia se limita al TIFF. Cada documento firmado incorpora sus propias rutas y su hora. Las dos distribuciones aportan ficheros ProPhoto.icm diferentes. Para igualar los bytes del contenedor se debe comparar con el mismo perfil.

La elección del revelador afecta a los resultados históricos de Windows. La prueba documenta una opción de corrección. Antes de usarla de forma predeterminada quedan pendientes la revisión de esa diferencia y la comprobación de otras cámaras, matrices, algoritmos de interpolación y perfiles. Mantener el comportamiento de los métodos que solo admite el motor anterior. No usar la sonda de diagnóstico como aplicación de producción.

## Repetición

Extraer este complemento junto al [ZIP de fuentes](../target/probraw-0.4.4-rust-fuentes-recorte-fd228owr.zip), con las dos carpetas rust/color_dng y rust/recorte al mismo nivel. Desde la raíz, ejecutar `python rust/color_dng/comprobar.py`. Se verifican las muestras archivadas, los registros de la consola y las huellas de los TIFF conservados en la prueba de recorte. Para generar de nuevo los datos, preparar una carpeta privada por sistema y copiar allí receta.json. Seguir la [configuración de la prueba de recorte](../recorte/RESULTADO.md#comprobación-reproducible), con LibRaw 0.18.7 en el entorno original de Windows y 0.22.2 en Ubuntu. Usar windows o linux como SISTEMA.

```text
python rust/color_dng/pasos.py PRIVADO SISTEMA
python rust/color_dng/lineal.py PRIVADO SISTEMA
```

En Windows repetir pasos.py con un tercer argumento referencia y el entorno de rawpy 0.28.0 de la [prueba NEF](../color_nef/RESULTADO.md). El archivo raw_r.dll tiene la misma huella que la biblioteca de color ya incluida en el paquete. Utilizar el entorno de compilación original y la consola de referencia en PROBRAW_NATIVE_CLI para ejecutar `python rust/color_dng/sonda.py PRIVADO`. Apuntar después PROBRAW_NATIVE_CLI a PRIVADO/app/probraw-local.exe y ejecutar `python rust/color_dng/lineal.py PRIVADO referencia`.

Con la consola de ensayo repetir en Windows el recorrido interior 100 del escritorio con el perfil original. Repetir interior 100, frontera 175, nivel 150 y vertical 125 pasando --profiles con la carpeta de perfiles de Ubuntu. Utilizar el mismo controlador de interfaz de rust/recorte. Cada salida requiere una carpeta privada nueva. Comparar por parejas con los registros de Ubuntu indicados en [comprobar.py](comprobar.py).
