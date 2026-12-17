# ProbRAW · Miniaturas, color de pantalla y TIFF

16 de diciembre de 2026. Windows x64 y Ubuntu 22.04 amd64 en WSL2. Se ha aplazado la validación de macOS y se mantiene su soporte previsto.

[Paquetes](../README.md) · [Comparador de 96 pares](../target/miniaturas-c27rvrnw/ProbRAW-comparacion.html) · [Huellas](paquetes.sha256) · [Windows](results/windows) · [Ubuntu](results/linux) · [Entrega anterior](../tira/RESULTADO.md)

## Resultado para quien edita las fotos

- La miniatura recupera detalle al pasar de 72 a 220 píxeles. Vuelve a tener el mismo aspecto al abrir la carpeta otra vez. Antes, la primera escala pedida podía mantenerse aunque se moviera el deslizador. Al reabrir se entregaba la imagen de disco a Qt con otro tamaño. En la carta se observaron 1.838 píxeles distintos entre aperturas.
- La miniatura cambia con el perfil de pantalla. Se conserva en caché una imagen sin esa conversión, de hasta 220 píxeles. Cada trabajador aplica el perfil activo sobre una copia antes de calcular el tamaño solicitado. Se vuelve a pedir cada miniatura visible cuando cambia el perfil y se descartan las entregas antiguas. El perfil solo afecta a la presentación.
- El explorador ya muestra los dos TIFF RGB de 16 bits de 8.288 × 5.520. El lector anterior descartaba las fotos de más de 40 millones de píxeles. La vía alternativa de Qt tampoco mostraba estos dos archivos. En Windows quedaban además sin imagen dos grises, dos transparencias y un TIFF girado.
- Dos cartas con los mismos niveles de gris daban resultados distintos en la beta. En una se escribe cada nivel de 8 bits `n` y en la otra `257 × n` en 16 bits, con orden de bytes inverso. La fracción de la escala es idéntica. La imagen de la segunda carta que Python guardaba en caché tenía el centro casi blanco (`#fdfdfd`). Rust conserva los tonos. Ahora los dos mapas RGB completos coinciden y el centro es `#0b0b0b`. El original y los datos de revelado se mantienen separados de la miniatura.

El [lector TIFF](../desktop/src/thumbnail/tiff_reader.rs) procesa filas en una banda única sin comprimir y usa el decodificador TIFF para las bandas comprimidas. Se prueban una sola banda de 274.498.560 bytes y bandas Deflate de 47 filas con los canales intercambiados. El generador coteja cada banda de la segunda imagen con la primera. El [reductor](../shared/lanczos.rs) es común a la consola y la interfaz. La orientación se aplica antes de reducir. La transparencia se compone sobre blanco.

El lector limita la vía nativa a 100 millones de píxeles y a 100.000 por eje. Una banda comprimida o una imagen en mosaico puede requerir hasta 256 MiB de decodificación. El giro puede requerir una copia RGB de 8 bits completa. Los archivos que salen de esta vía dependen del lector que admita Qt. El ensayo de 45,75 megapíxeles no acredita todos los formatos, sensores ni configuraciones de memoria.

## Qué se midió

Se conservan la [beta](../../src/probraw/ui/window/browser.py), el [programa anterior](../tira/RESULTADO.md), la versión actual y una comparación con cálculos independientes. Se ejecutaron con los mismos archivos dentro de cada plataforma. Las pruebas guardan huellas y dimensiones. Verifican de nuevo las huellas de entrada después de cada sesión. Los binarios de prueba del escritorio incorporan una sonda de Qt y se identifican aparte de los binarios de distribución. Las ventanas completas, la cámara y la instalación se prueban también con binarios sin la sonda.

| Comprobación por sistema | Windows | Ubuntu |
| --- | ---: | ---: |
| Imágenes que coinciden con Python al abrir por primera vez | 17/18 | 17/18 |
| Imágenes que recibe el icono con los píxeles esperados | 360/360 | 360/360 |
| Pares de tiras idénticas al reiniciar Rust tras completar la carga | 30/30 | 30/30 |
| Tiras completas idénticas a la beta en esos recorridos | 5/60 | 5/60 |
| Primera captura general que ya incluye la tira definitiva | 3/8 | 1/8 |
| Capturas posteriores de la tira idénticas en los dos órdenes | 32/32 | 32/32 |
| Ventanas completas idénticas a la beta | 8/48 | 8/48 |
| Comparaciones directas de consola sin diferencias | 86/91 | 87/91 |
| Pruebas de escritorio en Rust | 128/128 | 129/129 |
| Pruebas unitarias de consola en Rust | 48/48 | 47/47 |

**Denominadores.** Dos recorridos empiezan en 132 y 72 con cinco fotos cada uno. El tercero contiene ocho controles, entre ellos un BMP con extensión TIFF para probar el lector alternativo. Son 13 archivos distintos y 18 observaciones iniciales. Se miden diez estados en cada recorrido tras abrir una carpeta sin caché y después de reiniciar con la caché de disco. Los estados cubren cuatro tamaños, salida y regreso a la carpeta, ProPhoto en dos escalas, sRGB y vuelta al perfil automático. El control del gris de 16 bits comparte la imagen de referencia de 8 bits. Por eso se guardan siete huellas de imagen distintas en el recorrido de ocho archivos de Rust.

Para cada archivo se toma la imagen sin perfil recuperada de la caché de la beta y se verifica que coincida con la imagen de Rust, salvo la corrección indicada del gris. El [cálculo de control](probar.py) aplica ImageCms con intención colorimétrica relativa y después OpenCV con área o interpolación lineal. Se comprueban dimensiones y SHA-256 de cada plano RGB antes de las decoraciones del icono. Al aplicar este criterio a los programas antiguos se obtienen 55/360 y 60/360 en Python, y 35/360 y 43/360 en el Rust anterior, respectivamente. Una imagen que Qt escalaba únicamente al pintar cuenta como distinta si el plano entregado no tenía el tamaño solicitado. Estos recuentos no expresan el porcentaje de fotos reconocibles ni la cobertura global de la aplicación.

**NEF.** En Windows el recorrido habitual emplea ExifTool con la biblioteca presente y coincide con Python a 220 × 146 y 1.620 × 1.080. En Ubuntu usa LibRaw y coincide a 220 × 147 y 2.600 × 1.733. Con la misma ruta de LibRaw en ambos sistemas se obtienen los mismos píxeles y dimensiones. Se conservan rutas con tilde, sin tilde, DNG sin miniatura, archivo truncado y archivo ausente. Ver [Windows](results/windows/camara.json) y [Ubuntu](results/linux/camara.json).

## Diferencias pendientes de revisión

**Carga y diseño.** La prueba con ventanas completas usa una espera fija. La primera captura puede recoger el icono provisional antes de que acabe la lectura. Los [recortes de Windows](results/windows/tiras.json) y los [de Ubuntu](results/linux/tiras.json) registran las cinco capturas en el orden 3, 5, 6, 7, 4. En los cuatro tamaños y los dos órdenes las cuatro capturas posteriores coinciden dentro de cada tamaño. La prueba de iconos espera a que terminen los trabajos antes de medir. Se conserva la primera captura y sigue pendiente evaluar el tiempo de carga percibido en pantallas físicas.

El comparador presenta las tres pestañas en cuatro tamaños y doce estados por tamaño. Sesión y cola coinciden. En el editor siguen pendientes las diferencias de la tira, controles, texto y paneles. Se contrastan 25 posiciones por tamaño y difieren dos controles de detalle, el paso de píxel y el enfoque. El visor mantiene sus valores RGB y su zona medida no aporta píxeles distintos. El ensayo de Muestras registra las 17 diferencias directas anteriores por tamaño. Las [galerías ICC y de pantallas compactas](../README.md) proceden de revisiones anteriores y se comprueba su integridad.

**Consola.** La compilación autónoma supera los 40 casos de referencia, con 20 éxitos y 20 errores previstos, las ocho comparaciones de cuatro archivos byte a byte y seis pruebas de sesiones por plataforma. Por separado, en las 91 comparaciones directas coinciden los códigos de salida y la salida de error. Permanecen diferencias en el informe C2PA, la política de rendimiento, la escritura de esa política y el CGATS. En Windows también difieren los metadatos del archivo firmado. Son los mismos casos, campos y nombres de salida que en la [comparación anterior](../lecturas_lab/RESULTADO.md). Se mantienen los resultados completos en [Windows](results/windows/actual.json) y [Ubuntu](results/linux/actual.json).

**Distribución.** Se han recompilado la consola y el escritorio. Son los únicos elementos con contenido distinto en cada inventario de la aplicación. Se probaron los contenidos del ZIP, TAR.GZ y DEB extraídos, dos ciclos de instalación aislada con dpkg, teclado y ejecución sin privilegios en Ubuntu. Se comprobó la estructura y la huella de Inno Setup. Falta la instalación interactiva en Windows. Verificar en equipos físicos y revisar las diferencias con el usuario antes de cerrar la migración. El inventario [de 34 grupos](../estado/cobertura.html) conserva la evaluación anterior.

## Comprobación reproducible

Desde la raíz, con el entorno de pruebas activado, la primera orden valida las pruebas y los inventarios. La segunda comprueba además las distribuciones y comparadores de esta entrega en `rust/target/miniaturas-c27rvrnw`. La tercera debe devolver 1 mientras sigan abiertas diferencias en Windows o Ubuntu.

```text
python rust/miniaturas/comprobar.py
python rust/miniaturas/comprobar.py --packages
python rust/miniaturas/comprobar.py --strict
```

Para repetir la ejecución, preparar el [entorno de pruebas](../monitor/REPRODUCIR.md) y las [dependencias nativas](../color_nef/RESULTADO.md#comprobación-reproducible). Usar directorios privados nuevos, el entorno virtual de la beta, el SDK de Qt y las herramientas de compilación. Fijar `QT_QPA_PLATFORM=offscreen`, `QT_SCALE_FACTOR=1`, `PROBRAW_NATIVE_ONLY=1`, `PROBRAW_QA_VISOR=1`, `ICC_DETERMINISTIC=1` y `C2PA_TIMESTAMP_URL=http://127.0.0.1:1/stamp`. La prueba ampliada requiere el NEF local con la huella indicada en [probar.py](probar.py). No se distribuye la fotografía privada. Las versiones de Qt, los perfiles ICC y los lectores disponibles pueden cambiar los resultados.

```text
python rust/build_local.py --standalone
python rust/manual_nativo/paquete.py COMPILACION PRUEBA/distribucion
python rust/distribucion/probar.py PRUEBA/distribucion PRUEBA/extraidos
cargo test --manifest-path rust/app/Cargo.toml --locked --offline --release --features standalone --bin probraw-local
cargo test --manifest-path rust/desktop/Cargo.toml --locked --offline --release --features standalone -- --include-ignored
cargo clippy --manifest-path rust/desktop/Cargo.toml --locked --offline --release --features standalone --all-targets -- -D warnings
```

En Ubuntu añadir `--bundle-qt` a la construcción. COMPILACION es la ruta impresa por el constructor. Apuntar `PROBRAW_NATIVE_CLI` y `PROBRAW_NATIVE_GUI` a los ejecutables de la compilación evaluada. Repetir la comparación de consola con la [entrada de control](../recorridos/RESULTADO.md) y el ejecutable CLI extraído del paquete. El comparador guarda `direct.json` y devuelve 1 al detectar diferencias.

```text
python rust/recorridos/comparar.py CLI ENTRADA PRUEBA/consola
python rust/incrustada/camara.py PRUEBA/camara.json
python rust/miniaturas/probar.py PRUEBA/beta132 python
python rust/miniaturas/probar.py PRUEBA/beta72 python --small
python rust/miniaturas/probar.py PRUEBA/betaT python --tiff
python rust/miniaturas/compilar.py
python rust/miniaturas/probar.py PRUEBA/nuevo132 rust
python rust/miniaturas/probar.py PRUEBA/nuevo72 rust --small
python rust/miniaturas/probar.py PRUEBA/nuevoT rust --tiff
```

Para la comparación con la versión anterior ejecutar `compilar.py` con el ZIP de [fuentes anterior](../target/probraw-0.4.4-rust-fuentes-tira-9x727q12.zip) como argumento. Seleccionar sus ejecutables y repetir las tres pruebas de Rust en carpetas con el prefijo `prev`. Cada recorrido deja `prueba.json`. La sonda de escritorio se construye en una copia temporal. No ejecutar en paralelo compilaciones de sondas que usen el mismo destino.

Con la compilación actual repetir la [comparación de ventanas](../tira/RESULTADO.md#comprobación-reproducible) en los dos órdenes frente al escritorio anterior. Usar las carpetas impresas por `diseno.py` en el mismo orden en las dos instrucciones siguientes. La segunda comprueba las huellas de las capturas completas antes de recortar la zona de la tira.

```text
python rust/tira/orden.py PRUEBA/pares COMUN INVERSA
python rust/miniaturas/estables.py PRUEBA/pares COMUN INVERSA
```
