# Verificación C2PA de ProbRAW

[El código de datos](src/port.rs) selecciona el manifiesto activo y acepta las etiquetas actuales y heredadas de la aserción RAW. Verifica la huella del original, los ajustes de revelado y la entrada del manifiesto externo. Para la huella de ajustes usa la misma [serialización compacta](../proof-rs/canonical/src/lib.rs) que ProbRAW Proof. El orden de búsqueda de la entrada externa da preferencia a la primera ruta coincidente. Si falta, prevalece la última coincidencia por huella de origen.

La respuesta distingue la validez técnica y la confianza. Un estado formado solo por `signingCredential.untrusted` mantiene la aceptación técnica prevista por ProbRAW y deja constancia de que la credencial carece de confianza independiente. Los demás fallos de validación impiden el resultado correcto. La falta de manifiesto externo también impide ese resultado.

## Lector nativo

[El adaptador](../app/src/c2pa.rs) acepta TIFF, JPEG, PNG y DNG locales y comparte con los metadatos `read_manifest_store`. Antes de cargar la biblioteca C comprueba la ruta absoluta, su SHA-256 y las versiones de compilación. Consulta además la versión efectiva del SDK. El lector utiliza un flujo de solo lectura y un contexto que desactiva las descargas de manifiestos remotos y de OCSP.

| Entorno comprobado | c2pa-python | SDK C y Rust |
| --- | --- | --- |
| Windows | 0.32.3 | 0.80.0 |
| Linux en WSL | 0.39.1 | 0.92.4 |

La biblioteca nativa debe permanecer en la ubicación inventariada. Las versiones incompatibles, formatos fuera del alcance y representaciones numéricas no admitidas dejan la operación al motor de referencia. La lectura fallida conserva el error del SDK. Ningún fallo de carga equivale a una verificación positiva ni acredita que falte una firma.

## Repetición

Con el entorno de [ProbRAW](../README.md) activo y `src` en `PYTHONPATH`, ejecutar desde la raíz. Añadir `.exe` al último argumento en Windows.

```sh
python -B rust/fixtures/c2pa_inputs.py
rust-anything record rust/c2pa-rs --messages --inputs rust/fixtures/c2pa.jsonl
rust-anything build rust/c2pa-rs
rust-anything diff rust/c2pa-rs
rust-anything fuzz rust/c2pa-rs --cases 1200 --seed 74191
rust-anything gate rust/c2pa-rs
rust-anything bench rust/c2pa-rs
python -B rust/fixtures/c2pa_verify.py rust/app/target/debug/probraw-local
```

[El generador de casos](../fixtures/c2pa_inputs.py) verifica que los bloques ejecutables de la referencia coinciden con [c2pa.py](../../src/probraw/provenance/c2pa.py). Con `--write` actualiza los bloques y genera las entradas sintéticas. La prueba de datos sustituye la lectura de archivos, las rutas, el cálculo de las huellas de archivo y el SDK por sus resultados observables. El informe conserva las expresiones del Python original y sus mensajes de error.

[La prueba integral](../fixtures/c2pa_verify.py) genera dos certificados de prueba y firma TIFF temporales mediante una función local con clave efímera en memoria, sin TSA. Compara el código de salida y ambos canales con la CLI Python en el mismo sistema. Incluye aserciones modificadas, credencial sin confianza, RAW alterado, archivos truncados y manifiestos ausentes o mal formados. El SDK 0.92.4 rechaza un manifiesto sin acción inicial durante la firma. En 0.80.0 el lector detecta el mismo defecto al verificar. Esta prueba emplea archivos sintéticos y no activa la firma de producción desde Rust.
