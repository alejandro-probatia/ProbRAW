# ProbRAW en Rust · Tamaño real en el visor y comparación A/B

16 de diciembre de 2026 · Windows x64 y Ubuntu 22.04 amd64 en WSL2

[Paquetes de prueba](../README.md) · [198 parejas a la misma escala](../target/escala-ddl3s9o/ProbRAW-escala.html) · [56 capturas en ventanas compactas](../target/escala-ddl3s9o/ProbRAW-compacto.html) · [Fuentes y ensayos](../target/probraw-0.4.4-rust-fuentes-ddl3s9o.zip) · [Huellas de los paquetes](paquetes.sha256)

**Resultado.** La lupa mantiene la escala 1:1 en las 42 mediciones por sistema. Sigue abierta la equivalencia de toda la aplicación. La validación nativa de macOS se aplaza por decisión del usuario y queda fuera de las cifras de esta fase. Los paquetes utilizan Rust con un adaptador de Qt 6 en C++ y las bibliotecas nativas de procesamiento. Las pruebas de referencia se ejecutan aparte con Python.

## Qué corregimos

Al activar 1:1 se calculaba el aumento necesario para compensar el encaje en ese instante. Si se movía el divisor, se ocultaban los laterales o se abría A/B, el visor volvía a aplicar ese mismo aumento a unas dimensiones distintas. En dos paneles con un píxel de diferencia de ancho podía verse cada lado a una escala diferente. En la beta, el porcentaje de pantalla discrepaba de la transformación de la imagen en 22 de 40 pasos por sistema.

La [regla de Rust](../desktop/src/viewport.rs) fija la escala de la imagen en 1 y calcula el aumento relativo al encaje de cada panel por separado. El [visor](../desktop/src/viewport.inc) conserva ese modo al redimensionar, comparar, girar y cambiar de foto. Encajar vuelve a utilizar el área disponible. Ampliar y reducir recuperan el zoom manual. Una prueba intermedia detectó que reducir desde 1:1 en una imagen de 16 × 12 píxeles podía agrandarla por el límite mínimo de zoom. En la entrega actual, la secuencia de tamaño real, reducir y ampliar muestra 100 %, 80 % y 100 %.

### Comprobación independiente del rótulo

El [ensayo](probar.py) recorre 40 estados con dos TIFF de 1440 × 960 y 16 × 12 y un DNG generado de 720 × 480. La [sonda](dialog.inc) mide la transformación del visor, la región dibujada y los píxeles RGB visibles. Se desactiva la superposición de avisos de recorte. Para cotejar las coordenadas se contemplan los dos redondeos posibles de un origen fraccionario. En la vista simple se excluye un píxel de marco por lado. Se comprueban las dimensiones completas de la zona interior. En A/B se cuenta todo el contenido visible de ambos paneles. Las capturas de ventana completa se comparan sin recortar.

| Medición del tamaño real | Windows | Ubuntu |
| --- | ---: | ---: |
| Beta, TIFF y DNG a escala correcta y con todas las muestras | 8/33 | 8/33 |
| [Rust anterior](../barra/RESULTADO.md), mismo ensayo | 8/33 | 8/33 |
| Rust actual, mismo ensayo | 33/33 | 33/33 |
| Píxeles visibles comprobados en TIFF y DNG | 8 683 773 | 8 791 073 |
| Rust actual, paneles medidos en el NEF | 9/9 | 9/9 |
| Píxeles visibles comprobados en el NEF | 3 401 482 | 3 451 142 |
| Píxeles distintos de sus coordenadas de origen en Rust | 0 | 0 |

Los 24 327 470 píxeles corresponden a la suma de observaciones, incluidas las zonas que reaparecen al cambiar de estado. Se usó Qt fuera de pantalla a escala 1. Queda por comprobar la relación con los píxeles físicos a otras escalas, el cambio de monitor y la interacción con recortes.

Entre ambas versiones de Rust coinciden los datos de monitor y sRGB en 40 de 40 pasos. Entre la beta y Rust coinciden en 37. En tres estados de A/B la beta muestra el resultado reducido a 560 × 373 y el original a 1440 × 960. Rust utiliza la resolución completa para ambos. Si se compara lo que aparece en el área de resultado, incluidas las transformaciones, coinciden 17 de las 40 vistas. Los casos distintos se conservan para revisión de acuerdo con las [reglas de migración](../RULES.md).

## Prueba de cámara y rutas con tilde

En cada sistema se abre una copia temporal del mismo NEF de 8288 × 5520 con huella verificada antes y después. Se pulsa la lupa, se estrecha el visor, se ocultan y restauran los laterales, se abre A/B, se vuelve a pulsar la lupa y se regresa al visor simple antes de encajar. Hay nueve estados. Siete de ellos están en modo 1:1 y dos de esos siete tienen dos paneles.

En **Windows**, con la carpeta «Sesión», la beta se quedó en 1620 × 1080 y el panel «Antes» siguió vacío en ambas observaciones tras esperar 65 segundos en cada una. El [control de lectura](rutas.py) reproduce el fallo con rawpy 0.10.1 al entregar la ruta a LibRaw. La misma copia se puede desempaquetar mediante un archivo ya abierto o cambiando únicamente el nombre de la carpeta a «Sesion». Rust produjo los mismos nueve estados por ambas rutas. El control sin tilde se registra aparte y se conserva el fallo en la comparación original.

En **Ubuntu**, rawpy 0.28.0 desempaquetó la copia en ambas carpetas y por ambos métodos. Esas versiones de rawpy y sus entornos difieren. El ensayo no permite atribuir el fallo a todas las versiones de Windows o de LibRaw.

En la ruta que funciona en cada beta, la primera vista mide 1800 × 1199. Rust carga 8288 × 5520. Después de pulsar la lupa coinciden los datos de monitor y sRGB en los ocho estados restantes en su respectivo sistema. Las vistas de resultado coinciden en cuatro de nueve estados. Hay que evaluar el tiempo hasta la primera imagen y el uso de memoria con RAW grandes antes de decidir la política de previsualización. La cámara se documenta mediante dimensiones, huellas y mediciones. La fotografía y los registros privados quedan fuera de las entregas.

## Qué sigue abierto en Windows y Linux

La [comparación visual](comparar.py) reúne 96 ventanas de las tres pestañas y sus controles en seis tamaños por sistema. En 22 coincide cada píxel. En 30 solo difiere el porcentaje, en 12 la diferencia queda en la barra a 1280 píxeles de ancho y en las otras 32 alcanza a Nitidez o Muestras. En el rectángulo de imagen se miden cero píxeles distintos. Coinciden también las 26 superposiciones de cartas. Las otras 76 parejas pertenecen al ensayo específico de escala y barra, incluidas las versiones anteriores e intermedias. Presentan diferencias a ventana completa. Estos recuentos tienen escenarios y denominadores distintos.

| Control | Windows | Ubuntu |
| --- | ---: | ---: |
| Pruebas del escritorio de Rust | 115/115 | 116/116 |
| Serie autónoma de compilación | 40/40 | 40/40 |
| Salida completa de consola idéntica | 87/91 | 87/91 |
| Códigos de salida y errores estándar coincidentes | 91/91 | 91/91 |
| Puntos interiores de botones comprobados | 6048 | 6048 |
| Pulsaciones de la barra, incluidas nueve de caché | 60 | 60 |
| Estados de Nitidez y pulsaciones | 57 y 28 | 57 y 28 |

Los TIFF, PNG e ICM cotejados en la serie de consola coinciden byte a byte. Las diferencias comunes afectan al diagnóstico de C2PA, la fecha de CGATS y el momento de generación de ajustes. En [Windows](results/windows/diferencias.json) también difiere el orden de parámetros del manifiesto firmado. En [Ubuntu](results/linux/diferencias.json) la memoria disponible afecta a dos ensayos de ajustes. AMaZE devuelve `missing_gpl3` y código 2 en Ubuntu en ambas aplicaciones. Queda pendiente revisar estas diferencias y el [resto de los recorridos](../HANDOFF.md).

En los inventarios de los paquetes solo cambia el ejecutable del escritorio respecto a la [entrega anterior](../barra/RESULTADO.md). Se comprobaron ambos portátiles tras la extracción. Dos ciclos del DEB con X11 virtual privado incluyeron instalación, reinstalación, retirada, nueva instalación y purga. Se revisó la estructura y la huella del instalador Inno Setup. Quedan pendientes el ciclo completo de instalación en Windows, los diálogos de sistema y la evaluación del diseño con los controles reales.

## Comprobación reproducible

Desde la raíz de los fuentes extraídos, colocar los seis archivos de [paquetes.sha256](paquetes.sha256) en `rust/target/escala-ddl3s9o`. Para verificar solo los registros y las huellas de fuentes puede omitirse `--packages`. El segundo comando devuelve 1 porque se conservan las discrepancias y las funciones sin validar. El inventario de Rust Anything permite detectar cambios de alcance. El número de entradas inventariadas no mide el porcentaje de funciones verificadas.

```text
python rust/escala/comprobar.py --packages
python rust/escala/comprobar.py --strict
rust-anything obligations . --evidence --json
```

Para repetir los recorridos, consultar la [preparación del entorno](../monitor/REPRODUCIR.md) y el [empaquetado](../distribucion/REPRODUCIR.md). Definir PROBRAW_NATIVE_GUI y PROBRAW_NATIVE_CLI con rutas absolutas, QT_QPA_PLATFORM=offscreen, PROBRAW_NATIVE_ONLY=1, ICC_DETERMINISTIC=1, PYTHONPATH=src y C2PA_TIMESTAMP_URL=http://127.0.0.1:1/stamp. Elegir un directorio privado nuevo PRUEBA en una ruta ASCII en cada sistema. Las sondas se insertan en copias temporales de los fuentes de escritorio y se ejecutan en orden.

```text
python rust/escala/compilar.py
python rust/escala/probar.py PRUEBA/actual
python rust/escala/revision.py PRUEBA/actual/record.json
python rust/barra/compilar.py
python rust/barra/probar.py PRUEBA/barra
```

Para repetir la comparación histórica de escala, usar `python rust/escala/compilar.py --anterior rust/target/probraw-0.4.4-rust-fuentes-x7501ddg.zip` y luego `python rust/escala/probar.py PRUEBA/anterior` con los ejecutables de aquella entrega. La opción comprueba la huella del archivo anterior antes de leerlo. Los registros de la etapa intermedia conservan el fallo al reducir.

El ensayo de cámara requiere el NEF local `testdata/raw/batch/AMG_20190709_TRASIEGO_0004.NEF` y verifica su SHA-256. Las dos últimas órdenes repiten ambos recorridos con la ruta de control en Windows. Los registros de cámara y los controles de ruta incluidos permiten revisar el resultado sin disponer del original.

```text
python rust/escala/compilar.py --nef
python rust/escala/rutas.py PRUEBA/rutas.json
python rust/escala/camara.py PRUEBA/camara python
python rust/escala/camara.py PRUEBA/camara rust
python rust/escala/camara.py PRUEBA/sin-tildes python --ascii
python rust/escala/camara.py PRUEBA/sin-tildes rust --ascii
```

[Registros de Windows](results/windows/) · [Registros de Ubuntu](results/linux/) · [Ensayo de altura](../altura/RESULTADO.md#comprobación-reproducible) · [Pruebas de Nitidez](../panel_mtf/RESULTADO.md#comprobación-reproducible) · [Cobertura por función](../estado/cobertura.html)
