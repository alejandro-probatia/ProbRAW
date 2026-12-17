# ProbRAW · Del segundo recorte al TIFF firmado

17 de diciembre de 2026 · Windows x64 y Ubuntu 22.04 en WSL2. La validación de macOS queda aplazada y se excluye de los resultados.

[Comparar TIFF](comparar.html) · [Cobertura de las funciones](cobertura.html) · [Comparar las ventanas](../target/recorte-fd228owr/ProbRAW-comparacion.html) · [Informe del zoom](../pixel_real/RESULTADO.md) · [Continuación](../HANDOFF.md)

## Qué cambia en esta versión

Al revelar dos veces un recorte de 179 × 133 se guarda la región seleccionada desde (126, 123), incluso con el escritorio al 175 %. Girar a la derecha guarda el mismo giro que se ve en pantalla. Encajar conserva la orientación. Se mantienen la composición y los controles de la interfaz. La equivalencia estricta continúa abierta.

| Operación | Resultado anterior | Comprobación actual por sistema |
| --- | --- | --- |
| Segundo recorte con arrastre inverso | Tanto la beta como Rust exportaban 180 × 134 desde (125, 122). | Los cinco factores de escala entre el 100 y el 200 % dan el mismo TIFF de 179 × 133. |
| Giro a la derecha del recorte interior | Beta y Rust guardaban el giro contrario desplazado una fila. La primera era negra. Diferían 9.469 de 9.880 píxeles. | El TIFF de 65 × 152 conserva todos los valores RGB en su posición esperada. |
| Encajar después del giro | Rust quitaba visualmente la rotación aunque seguía guardada. | Se conserva la transformación durante el ajuste de zoom, el cambio de foto y la reapertura. |
| Nivelar una línea inclinada | Rust aplicaba +9,462° en la prueba horizontal y −11,310° en la vertical. | Se aplican −9,462° y +11,310°. Las dos líneas de referencia quedan sobre el eje elegido. |
| Volver a exportar la foto | Riesgo de cambio de coordenadas o de aplicar la transformación dos veces. | En los ocho casos principales el TIFF es idéntico byte a byte tras abrir otro proceso. Abrir ese TIFF como foto muestra el tamaño de la salida y carece de geometría pendiente. |

[Geometría en Rust](../desktop/src/geometry.rs) usa los mismos límites para la vista y el TIFF. Al convertir una coordenada normalizada en píxeles solo ajusta el error de redondeo próximo a un entero. Las fracciones reales siguen abarcando los píxeles que tocan. Los múltiplos de 90° reordenan las tripletas directamente. Para el resto se calcula el mapa inverso entre centros de píxel. [Las herramientas](../desktop/src/edit_tools.inc) aplican la corrección más próxima al eje elegido y [Encajar](../desktop/src/widgets.cpp) conserva el giro.

## Prueba de principio a fin

Se generó el mismo DNG de 720 × 480 por sistema. Su SHA-256 es 4dc3af94d45547c0d287dec42ff7f3b8fad771b2edf0deededabd7a03a781832. La carpeta también contiene originales de control y un destino ya ocupado. Se comprobaron sus huellas y el contenido del archivo preexistente después de cada proceso.

La [sonda de escritorio](ensayo.inc) añade un controlador a una copia de prueba. Opera los controles de Qt, envía los arrastres y dispara la acción vinculada a Ctrl+R. La prueba de geometría no simula el teclado físico. En [Python](referencia.py) se entregan las mismas coordenadas a la función que recibe la selección. Para la beta se probaron el recorte y el giro de 90°. Encajar, nivelar y abrir un segundo proceso se contrastan entre versiones de Rust. La acción de exportar se ejecutó con el motor correspondiente a cada aplicación. Los paquetes distribuidos no incorporan el controlador.

| Serie por sistema | Casos | TIFF verificados | Evidencia |
| --- | ---: | ---: | --- |
| Rust actual con el ICC de su sistema | 8 | 50 | [Windows](results/windows/casos/nuevofrontera175/resultado.json) · [Ubuntu](results/linux/casos/nuevofrontera175/resultado.json) |
| Rust anterior | 4 | 22 | [Windows](results/windows/casos/previofrontera175/resultado.json) · [Ubuntu](results/linux/casos/previofrontera175/resultado.json) |
| Beta de Python | 2 | 6 | [Windows](results/windows/casos/betainterior100/resultado.json) · [Ubuntu](results/linux/casos/betainterior100/resultado.json) |
| Rust actual con el perfil del otro sistema | 1 | 7 | [Windows](results/windows/casos/cruceinterior100/resultado.json) · [Ubuntu](results/linux/casos/cruceinterior100/resultado.json) |
| Beta con el perfil del otro sistema | 1 | 3 | [Windows](results/windows/casos/controlinterior100/resultado.json) · [Ubuntu](results/linux/casos/controlinterior100/resultado.json) |

Las 88 salidas por sistema incluyen repeticiones deliberadas. Hay 54 [TIFF distintos](results/tiff) en total, identificados por el SHA-256 del archivo. [La ejecución](probar.py) comprueba cada prueba firmada con verify-proof, el TIFF y el RAW antes de retirar la sesión temporal. La firma local usa una identidad de ensayo y se desactiva el servicio externo de sello de tiempo. Se archivan el código de salida, las huellas, la geometría declarada, los informes con rutas sustituidas, las capturas y los TIFF. Las claves y los documentos de prueba originales con rutas locales quedan fuera del ZIP. La verificación posterior de los archivos archivados comprueba los registros. Para volver a realizar la verificación criptográfica hay que generar otra sesión.

[El contraste independiente](contrastar.py) lee las muestras de 16 bits, el perfil y las dimensiones directamente del TIFF. En seis casos de la serie principal se exportaron la imagen completa, el segundo recorte tras deshacer y rehacer, el giro de 90°, su repetición y otros tres giros sucesivos hasta volver al inicio. Las 36 salidas transformadas por plataforma coinciden píxel a píxel con la extracción y permutación de las muestras del TIFF completo. Se contrastaron también las 20 capturas de detalle de los ocho casos principales con el plano de previsualización de Qt.

Para los ángulos oblicuos se calculó una referencia adicional con OpenCV a partir del TIFF de 16 bits ya redondeado. El revelado interpola antes del redondeo final. La comparación horizontal da 1.275 píxeles distintos en Windows y 1.277 en Ubuntu. En vertical son 1.054 y 1.061. La diferencia máxima es 1 en un canal. Se conserva el recuento exacto. Esta comprobación auxiliar deja abierta la equivalencia estricta. La comparación entre exportaciones de cada proceso exige los mismos bytes.

## Diferencia de color entre sistemas

La imagen completa ya difiere en 29.238 de 345.600 píxeles entre plataformas, con una diferencia máxima de 3 en un canal de 16 bits. En cada sistema la beta y Rust producen el mismo TIFF completo. Las versiones de ProPhoto.icm miden 2.748 y 2.948 bytes y sus huellas coinciden con las de los respectivos paquetes. Al intercambiar los perfiles mediante PROBRAW_STANDARD_ICC_DIR se intercambió el ICC incrustado y los valores RGB de las siete exportaciones permanecieron iguales dentro de cada sistema. Con un mismo ICC y un mismo DNG se mantiene la diferencia entre sistemas. Falta aislar el primer paso de revelado donde aparece. El ensayo de intercambio se limita a estos dos perfiles ROMM y a la muestra interior.

## Revisión pendiente

La beta se conserva como referencia. Los defectos reproducidos permiten proponer una corrección y medirla. Siguen pendientes de revisión el cambio en los TIFF de recetas antiguas, la orientación, la respuesta al encajar y la compensación de inclinación. No se modificaron los originales de usuario ni se convirtieron en bloque archivos auxiliares. Un giro conservado en una receta anterior puede generar un TIFF diferente al volver a revelar. La corrección se comprueba en el DNG sintético. Queda probar selecciones en RAW de alta resolución, cambios de monitor y de perfil durante el recálculo. También continúan abiertos los puntos del [informe de continuidad](../HANDOFF.md).

## Alcance de las comprobaciones

| Prueba | Windows | Ubuntu |
| --- | --- | --- |
| Pruebas de escritorio de Rust | [169 ordinarias y 2 con NEF](results/windows/escritorio.json) | [171 ordinarias y 2 con NEF](results/linux/escritorio.json) |
| Casos de consola | [20 éxitos y 20 errores esperados](results/windows/autonomia.json) | [20 éxitos y 20 errores esperados](results/linux/autonomia.json) |
| Capturas completas idénticas frente a la beta | [8 de 48](results/windows/visual.json) | [8 de 48](results/linux/visual.json) |
| Estados con coincidencia en la zona medida del visor | [48 de 48](results/windows/zonas.json) | [48 de 48](results/linux/zonas.json) |
| Entrega local de prueba | [ZIP](results/windows/packages.json) · [Datos de Inno Setup](results/windows/instalador.json) | [TAR y DEB](results/linux/packages.json) · [Ciclo 1](results/linux/deb1/result.json) · [Ciclo 2](results/linux/deb2/result.json) |

En diez ensayos de salida por sistema coincidieron byte a byte los 40 archivos comparados. El registro recoge el resultado de la comparación. Se verificaron además las huellas TIFF de referencia de DNG y NEF, cinco informes del inspector y seis recorridos de sesión. Las pruebas del paquete usan el ejecutable nativo. Python interviene en la preparación, la beta y la validación. Se repitió la selección de archivos en 28 estados por sistema. El bloque de datos del instalador de Windows se reprodujo desde el ZIP. La instalación y desinstalación interactivas en una máquina Windows independiente quedan pendientes. Los dos ciclos de dpkg se realizaron en raíces aisladas sin cambiar el estado de paquetes del anfitrión. La prueba de Ctrl+R mantiene diferencias de píxeles en Ajustar en ambos ciclos. La verificación en Windows utilizó Qt fuera de pantalla.

La comparación directa se hizo en cuatro tamaños por sistema con 12 escenas y las tres pestañas. Coincidieron 22 de los 25 controles por tamaño. El visor y la ventana completa son mediciones distintas. Las 19 discrepancias directas de lecturas por tamaño se conservaron en los resultados. Los totales incluyen la comparación de la tabla cuando cambia la referencia y el campo de marcador manual. La [galería](results/navegador.json) y los [filtros del panel](results/panel.json), junto con [los doce casos del comparador de recortes](results/visor.json), se ensayaron a 1440 y 390 píxeles de ancho.

Los 34 grupos del manual y las 1.306 entradas del inventario de Rust Anything miden cosas distintas. Los ensayos de interfaz no asignan cobertura automática a todas las funciones internas. El panel conserva los vínculos históricos, con 1.137 entradas sin vínculo en Windows y 1.146 en Ubuntu. Se mantienen los originales en Python y las desviaciones sin aceptar.

Con Rust Anything se mantuvo el inventario inicial y la comparación estricta. Con Craft Anything se reprodujo la experiencia en el visor, se midió el defecto antes de modificarlo y se repitieron las pruebas en ambas plataformas.

## Comprobación reproducible

Antes de probar MTF, copiar el directorio native completo de la compilación local verificada en rust/desktop/target/release/deps/native, junto a los binarios de prueba. En Ubuntu, tres pruebas MTF fallaron sin esas bibliotecas y pasaron tras colocarlas. Desde la raíz del proyecto, con las [dependencias de desarrollo](../distribucion/REPRODUCIR.md), usar en Windows y Ubuntu las órdenes siguientes. Para `--packages`, colocar los diez archivos de [paquetes.sha256](paquetes.sha256) en `rust/target/recorte-fd228owr`. El control de integridad sin opciones usa las fuentes y los resultados archivados. El control estricto debe devolver 1 mientras haya discrepancias.

```text
python rust/recorte/cobertura.py --check
python rust/recorte/comprobar.py
python rust/recorte/comprobar.py --packages
python rust/recorte/comprobar.py --strict
python rust/fixtures/check_native.py EJECUTABLE_CONSOLA
rust-anything obligations . --evidence --json
cargo test --release --features standalone --locked --offline --manifest-path rust/desktop/Cargo.toml
cargo test --release --features standalone --locked --offline --manifest-path rust/desktop/Cargo.toml -- --ignored
```

Seguir la [compilación desde fuentes](../informes_qa/RESULTADO.md#compilación-desde-el-zip) y la [configuración de Qt y bibliotecas nativas](../marcadores_lab/RESULTADO.md#comprobación-reproducible). El NEF original debe estar disponible localmente para los ensayos opcionales. El ZIP de fuentes lo excluye. Para repetir la comparación utilizar una carpeta privada nueva en cada sistema y ejecutar las sondas en serie porque comparten el destino de compilación. Establecer `PROBRAW_NATIVE_CLI` y `PROBRAW_NATIVE_GUI` según la revisión contrastada, `QT_QPA_PLATFORM=offscreen`, `PROBRAW_QA_VISOR=1`, `PROBRAW_NATIVE_ONLY=1`, `ICC_DETERMINISTIC=1` y `PYTHONPATH` dirigido a `src`. En Ubuntu definir `TMPDIR` con una ruta privada y corta. Usar `C2PA_TIMESTAMP_URL=http://127.0.0.1:1/stamp` y un directorio de configuración aislado. ANTERIOR es el [ZIP previo](../target/probraw-0.4.4-rust-fuentes-pixel-real-alit7daa.zip). Las carpetas de salida deben ser nuevas.

~~~text
python rust/recorte/sonda.py PRIVADO/actual
python rust/recorte/probar.py PRIVADO/nuevoFrente frontera 175 PRIVADO/actual
python rust/recorte/probar.py PRIVADO/nuevoInterior interior 100 PRIVADO/actual
python rust/recorte/probar.py PRIVADO/horizontal nivel 150 PRIVADO/actual
python rust/recorte/probar.py PRIVADO/vertical vertical 125 PRIVADO/actual
python rust/recorte/probar.py PRIVADO/betaFrente frontera 175
python rust/recorte/probar.py PRIVADO/betaInterior interior 100
python rust/recorte/sonda.py PRIVADO/anterior ANTERIOR
python rust/recorte/probar.py PRIVADO/antesFrente frontera 175 PRIVADO/anterior
python rust/recorte/contrastar.py
~~~

Repetir frontera al 100, 125, 150 y 200 % con la versión actual. Para el testigo de Rust anterior utilizar la consola y el escritorio de esa versión, repetir también interior, nivel y vertical. Para el intercambio de perfiles repetir interior en la versión actual y la beta con la opción --profiles apuntando al directorio tools/argyll/ref del paquete del otro sistema. Los controles de la [fase anterior](../pixel_real/RESULTADO.md#comprobación-reproducible) documentan el zoom y el cuentagotas. Para la galería se miden las mismas cuatro ventanas y las tres pestañas. Las comprobaciones web se conservan en [comparar.js](comparar.js) y [panel.js](panel.js).
