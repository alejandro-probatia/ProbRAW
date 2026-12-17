# ProbRAW Proof

La referencia es [probraw_proof.py](../../src/probraw/provenance/probraw_proof.py). El módulo nativo atiende `proof-keygen` y `verify-proof`. El enlace de Rust Anything compara las funciones de localización del archivo Proof y de verificación. La generación aleatoria de claves y la firma se comprueban aparte mediante ejemplos nativos sin delegación a Python.

## Firma de una exportación

[El módulo de exportación](src/port/export.rs) reproduce los ajustes de [c2pa.py](../../src/probraw/provenance/c2pa.py) y la firma Ed25519 del archivo auxiliar. `Render::settings` recibe la receta completa, el perfil de salida, los ajustes y el contexto de [export.py](../../src/probraw/profile/export.py). `Export::prepare` recibe metadatos, fecha UTC sin fracciones, versión del programa, estado C2PA y claves explícitas. Calcula la firma sin escribir y admite el TIFF temporal como origen de los bytes. La ruta incluida en la firma es la del destino final. Tras preparar la firma se puede guardar el archivo con `SignedProof::write`.

El llamador debe aportar el estado C2PA real y gestionar la publicación o retirada conjunta de los dos archivos. El comando `develop` original solo produce el TIFF y su auditoría opcional. La integración de la firma en la exportación por lotes, la gestión de la identidad persistente y la incrustación C2PA son tareas independientes.

## Repetición desde la raíz

Usar el entorno de [ProbRAW](../README.md) y añadir `src` a `PYTHONPATH`. Crear una grabación local por sistema. El generador utiliza una clave efímera en memoria. Guarda únicamente datos sintéticos, firmas y claves públicas. Al regenerar las entradas hay que volver a grabar la referencia antes de comparar.

```sh
python -B rust/fixtures/proof_inputs.py
rust-anything record rust/proof-rs --messages --inputs rust/proof-rs/.rust-anything/inputs/proof.jsonl
rust-anything build rust/proof-rs
rust-anything diff rust/proof-rs
rust-anything bench rust/proof-rs
rust-anything fuzz rust/proof-rs --cases 1200 --seed 54732
rust-anything gate rust/proof-rs
cargo build --locked --manifest-path rust/proof-rs/Cargo.toml --examples
python -B rust/fixtures/proof_verify.py
python -B rust/fixtures/proof_sign_verify.py
```

La prueba directa crea dos pares de claves dentro de un directorio temporal y verifica su huella pública sobre DER SubjectPublicKeyInfo. Python carga los PEM de Rust y firma documentos con ellos. El verificador Rust vuelve a comprobar cada documento y sus archivos asociados. La prueba comprueba el cifrado PKCS#8 de la versión de referencia de `cryptography`, la contraseña incorrecta, la sobrescritura, la selección de clave externa, los ajustes de revelado y la alteración del TIFF. Los datos de imagen son sintéticos, con los metadatos simulados para evitar procesos externos.

La segunda prueba utiliza claves temporales generadas por Python, seis cifradas y seis sin cifrar. Ambas implementaciones firman los mismos datos con fecha fija. Se comparan todos los bytes del documento, los ajustes y el resultado de la firma. La verificación original comprueba los archivos antes y después de alterar el RAW. El campo C2PA usa datos simulados.

## Límites actuales

Los errores de análisis de PEM o JSON, las claves débiles, las representaciones numéricas fuera del dominio de `serde_json`, determinadas formas de Base64 y las opciones no reconocidas se remiten al original antes de escribir. El ejemplo aislado devuelve 125 en estos casos. La verificación con la clave pública incrustada deja pendiente acreditar la identidad del firmante. La comprobación del RAW o TIFF requiere indicar sus rutas.

Las métricas que incluyen el enlace PyO3 se obtienen con `bench`. La prueba aislada generada por Rust Anything 6.0.0 intenta leer el marcador de ruta como una cadena y falla. No se dispone de una medición aislada.
