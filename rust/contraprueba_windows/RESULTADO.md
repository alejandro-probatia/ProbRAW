# Comprobación de firmas en Windows

17 de diciembre de 2026 · [Panel actualizado de 34 grupos](analisis.html) · Complemento al [análisis funcional](../cache_visible/RESULTADO.md) · [Resultados por prueba](firmas200.json) · [Programa de ensayo](verificar_firmas.py)

El `probraw.exe` del ZIP portátil y la referencia `python -m probraw` se ejecutaron con los mismos argumentos de `verify-proof`, sobre los mismos archivos temporales y desde el mismo directorio en cada comparación. La comprobación de la consola se añade al análisis de los 34 grupos. En esta prueba complementaria se repitió la parte de verificación del grupo 27, «Identidades y Proof».

Se partió de los **50 pares de TIFF y Proof** de las [ocho secuencias de recorte, giro y nivelado](../cache_visible/results/windows/casos). La prueba toma un DNG sintético. Se compara cada par intacto y con tres cambios independientes, uno por ejecución. Se usaron rutas con espacios y caracteres acentuados.

| Entrada | Firma | TIFF | RAW | Código en ambos programas | Casos |
| --- | --- | --- | --- | --- | ---: |
| Los tres archivos originales de la prueba | Válida | Coincide | Coincide | 0 | 50 |
| Un bit del TIFF cambiado en una copia | Válida | Difiere | Coincide | 2 | 50 |
| Segundo DNG en la verificación | Válida | Coincide | Difiere | 2 | 50 |
| Un carácter del valor de firma cambiado | Inválida | Coincide | Coincide | 2 | 50 |

**En las 200 comparaciones coinciden byte a byte la salida estándar y la salida de error.** También coinciden los códigos de salida. Son 200 pares de ejecuciones, 400 procesos de consola. En los 150 rechazos la respuesta identifica el elemento que no coincide. Se comprobaron las huellas de las entradas antes y después. Los registros conservan los SHA-256 de los flujos sin publicar las rutas privadas ni el material de firma.

La verificación de un mismo documento está separada de su generación. Al exportar de nuevo se producen documentos Proof distintos. Una firma válida por sí sola no acredita la identidad de una persona. Quedan por probar la configuración de claves discordantes, los permisos, las contraseñas y otras cámaras. Este ensayo no evalúa los sellos de tiempo de C2PA.

## Reconstrucción del paquete de fuentes

El ZIP de fuentes se extrajo en un directorio temporal sin las carpetas de compilación ni el catálogo de pruebas local. Se recuperaron los 1.306 identificadores de Rust Anything sin altas ni bajas. La comprobación de los paquetes y sus registros pasó. El control estricto devuelve 1 por los pendientes documentados.

La recompilación de consola y escritorio completó 40 casos de consola, ocho comparaciones de imágenes y seis ensayos de sesión. El DNG de referencia coincide. Las huellas de los dos ejecutables recompilados difieren de las de distribución. El archivo [de reconstrucción](reconstruccion.json) recoge las huellas y el resultado. El NEF opcional de la compilación original queda fuera del ZIP. Al exigirlo sin haberlo aportado, el programa de compilación devolvió 2 como estaba previsto.

## Reproducción

Extraer el [complemento](../target/probraw-0.4.4-rust-firmas-cache-windows-4lsyyw6k.zip) junto a las [fuentes](../target/probraw-0.4.4-rust-fuentes-cache-windows-4lsyyw6k.zip) respetando la estructura de carpetas. Desde la raíz, `python rust/contraprueba_windows/comprobar.py` coteja el registro conservado con los 50 pares del análisis.

Para repetir la ejecución completa, preparar el entorno de la [prueba de caché](../cache_visible/RESULTADO.md#comprobación-reproducible), con la compilación local del escritorio y la consola del mismo ZIP. Los archivos de ensayo incluyen rutas temporales y firmas locales. Utilizar una ubicación de pruebas privada. En PowerShell se puede generar un directorio nuevo así.

```powershell
$prueba = Join-Path $env:TEMP ([guid]::NewGuid().ToString())
New-Item -ItemType Directory -Path $prueba | Out-Null
python rust/recorte/sonda.py "$prueba/sonda"
foreach ($orden in "interior 100","frontera 100","frontera 125","frontera 150","frontera 175","frontera 200","nivel 150","vertical 125") {
    $caso, $escala = $orden.Split(" ")
    python rust/recorte/probar.py "$prueba/nuevo$caso$escala" $caso $escala "$prueba/sonda"
    if ($LASTEXITCODE) { throw "Falló el ensayo de recorte" }
}
python rust/contraprueba_windows/verificar_firmas.py $prueba $env:PROBRAW_NATIVE_CLI "$prueba/comparacion.json"
```

El ensayo exige los TIFF de referencia, toma los documentos Proof de la nueva ejecución y compara los flujos completos antes de calcular sus huellas. Los SHA-256 de esos flujos cambian al cambiar las rutas de prueba. El resultado que debe repetirse es la igualdad entre ambos programas en cada ejecución.
