# Procedencia, firmas y archivos auxiliares

Estudio inicial de la referencia Python. Consultar [el mapa de implementación](../MAP.md) para conocer las funciones ya integradas y sus límites.

Referencia de Python en `ec38bcf` (ProbRAW 0.4.4). El primer objetivo verificable es que Rust lea pruebas existentes y reproduzca el resultado de la verificación con archivos sintéticos. La emisión de pruebas nuevas requiere comprobar después la interoperabilidad en ambos sentidos. Las dependencias citadas son candidatas pendientes de integración.

## Tres representaciones que deben distinguirse

| Dato | Bytes sobre los que se calcula SHA-256 |
| --- | --- |
| `recipe_sha256` | `asdict(recipe)` completo, claves ordenadas, JSON compacto, caracteres no ASCII escapados. |
| `settings_sha256` | Ajustes normalizados, incluido `context`, sin la propia clave `settings_sha256`. Claves ordenadas, JSON compacto y UTF-8 directo. |
| `signed_payload_sha256` | Documento Proof completo sin el bloque superior `signature`, con la misma codificación que los ajustes. Ed25519 firma directamente estos bytes. |
| `proof_sha256`, RAW, TIFF e ICC | Bytes del archivo. El Proof guardado lleva firma, sangría de dos espacios y UTF-8 directo. La conversión de saltos de línea al escribir en Windows puede cambiar su huella. |

Las funciones originales son `recipe_sha256`, `_json_sha256` y `build_render_settings` de [c2pa.py](../../src/probraw/provenance/c2pa.py), y `_canonical_json` y `sign_probraw_proof` de [probraw_proof.py](../../src/probraw/provenance/probraw_proof.py). La normalización transforma rutas en texto, tuplas en listas y escalares de NumPy mediante `.item()`. Una ruta auxiliar incluida en el documento también está firmada. Para verificar un archivo trasladado se conserva el texto firmado y se aporta la nueva ubicación por separado.

El identificador `json-rfc8785-like-sort-keys-v1` exige reproducir [json.dumps de CPython](https://docs.python.org/3.12/library/json.html#json.dumps). Aplicar [JCS, RFC 8785](https://www.rfc-editor.org/rfc/rfc8785.html#section-3.2) cambiaría números y el orden de algunas claves Unicode. Evaluar [serde_json::Value](https://docs.rs/serde_json/latest/serde_json/value/enum.Value.html) con orden de inserción para documentos de presentación y una ordenación recursiva explícita para las huellas. Revisar el [formato de flotantes y cadenas](https://docs.rs/serde_json/latest/serde_json/ser/trait.Formatter.html) con casos de `1`, `1.0`, `-0.0`, exponentes, caracteres fuera del plano básico y valores no finitos. Un valor no representable que se convierta en `null` altera la prueba.

### Vector de control

Dos codificaciones de un mismo objeto sintético calculadas con CPython 3.12, sin salto final, con `sort_keys=True` y separadores compactos. Permiten comprobar el serializador antes de introducir claves.

| `ensure_ascii` | Texto exacto | SHA-256 de UTF-8 |
| --- | --- | --- |
| `True` | `{"ev":1e-07,"g":1.0,"id":"L\u00e1mpara","z":-0.0}` | `3dd78d47fe52b2a92362938208a654f3d2efa82b0c3793f8a09f9db93c2daa34` |
| `False` | `{"ev":1e-07,"g":1.0,"id":"Lámpara","z":-0.0}` | `dd40147cbfdc88136227b35c61ecb2f22b0ce482b79813870198c5c02ff5be19` |

## ProbRAW Proof

- Usar [sha2::Sha256](https://docs.rs/sha2/latest/sha2/) por bloques y hexadecimal en minúsculas. La huella del firmante se calcula sobre la clave pública DER en formato SubjectPublicKeyInfo. El documento incrusta su PEM. Evaluar [ed25519-dalek](https://docs.rs/ed25519-dalek/latest/ed25519_dalek/#pkcs8-key-encoding) y [pkcs8](https://docs.rs/pkcs8/latest/pkcs8/trait.DecodePrivateKey.html) con PEM privado cifrado y sin cifrar. Contrastar las dos direcciones con `cryptography`, incluida la contraseña incorrecta.
- La firma usa [Base64 estándar con relleno](https://docs.rs/base64/latest/base64/engine/general_purpose/constant.STANDARD.html). Contrastar entradas dañadas y saltos de línea con [b64decode de Python](https://docs.python.org/3.12/library/base64.html#base64.b64decode), que usa `validate=False` por defecto. Documentar antes de cambiar el criterio de aceptación.
- `verify_probraw_proof` prefiere la clave indicada mediante `--public-key`. El resultado separa firma, huella del firmante, hash del contenido firmado, ajustes y archivos. Omitir `--tiff` o `--raw` produce `checked=false, ok=true` para ese archivo. Indicar una ruta inexistente produce un fallo. Una verificación con la clave incluida en el documento deja pendiente la atribución independiente de identidad.

## C2PA y exportación

[c2pa-python](https://github.com/contentauth/c2pa-python) utiliza el SDK Rust. Probar el mismo SDK directamente con [Builder](https://docs.rs/c2pa/latest/c2pa/struct.Builder.html), [Reader](https://docs.rs/c2pa/latest/c2pa/struct.Reader.html) y el [controlador TIFF](https://github.com/contentauth/c2pa-rs/blob/main/sdk/src/asset_handlers/tiff_io.rs). Registrar la versión del SDK y su configuración de confianza. Para la cadena local RSA de raíz y certificado final, contrastar extensiones y usos de clave con [X509Builder](https://docs.rs/openssl/latest/openssl/x509/struct.X509Builder.html).

1. En [export.py](../../src/probraw/profile/export.py), completar el TIFF temporal e incrustar C2PA si procede. El cliente Python requiere URL de sellado temporal. El original incluye DNG, TIFF, PNG y JPEG como ingrediente `parentOf`. Para NEF y demás RAW propietarios, comprobar la aserción `org.probatia.probraw.raw-link.v1` sin añadir ingrediente. Conservar las etiquetas heredadas y admitir datos JSON como texto u objeto.
2. Calcular la huella del TIFF después de la firma C2PA. Crear Proof sobre la salida definitiva y registrar las huellas finales. Un fallo de firma obligatoria impide dejar el TIFF definitivo. La identidad local permite continuar ante `C2PASigningError` con `local_c2pa_failed` y Proof. Si falla Proof, el original elimina el TIFF recién producido y su Proof.
3. `verify-c2pa` requiere que coincidan RAW, ajustes y TIFF con el manifiesto externo. Aunque el argumento `--manifest` es opcional en la [CLI](../../src/probraw/cli.py), omitirlo da `external_manifest_not_provided` y estado `failed`. Comprobar varias exportaciones del mismo RAW. Se prioriza la ruta del TIFF y después la última entrada con el SHA-256 de la fuente.
4. Conservar el aviso de credencial no confiable cuando solo aparece `signingCredential.untrusted`. Otros códigos en `validation_status` invalidan el resultado técnico en Python. Contrastar el informe original con `Reader::validation_status` y `validation_state` antes de decidir cómo mostrarlo.

## Pruebas de migración pendientes

| Referencia local | Casos que deben contrastarse |
| --- | --- |
| [Sidecars](../../tests/test_sidecar.py) y [escritura](../../src/probraw/sidecar.py) | Conservar extensión original y prioridad de sufijos `.probraw.json`, `.nexoraw.json`, `.iccraw.json`. Al guardar, escribir el nombre actual, preservar análisis MTF, muestras y perfiles. Tras añadir la salida 51, verificar las últimas 50. Comprobar rutas relativas con `/`, tamaño y `mtime_ns` entero al reutilizar la huella. |
| [Proof](../../tests/test_probraw_proof.py) y [visor](../../tests/test_metadata_viewer.py) | Comprobar `.probraw.proof.json` y nombres heredados. Firmar en un lenguaje y verificar en el otro. Alterar por separado un byte de TIFF, RAW, ajustes, firma y clave. Comparar cada campo y el código de salida 0 o 2. |
| [C2PA](../../tests/test_c2pa_provenance.py), [exportación](../../tests/test_export.py) y [lotes](../../tests/test_batch_develop_parallel.py) | Simular primero éxito, fallo y falta del SDK. El cliente simulado añade bytes de prueba. Validar después un TIFF auténtico con ambos lectores y una infraestructura de prueba aislada. Comprobar que el RAW sigue intacto, incluidos los fallos en paralelo. |

Para grabar casos de Rust Anything, usar copias sintéticas, directorios temporales, `PROBRAW_HOME` aislado y variables de identidad `PROBRAW_*` y `NEXORAW_*` sin heredar. En los lotes, `--no-c2pa` mantiene Proof activo. Evitar que grabaciones, registros y repositorio contengan credenciales, rutas reales o claves privadas. Comparar exactamente los bytes firmados con entradas fijas. Para emisiones con reloj o certificados variables comprobar también las relaciones criptográficas de cada resultado sin ocultar diferencias mediante comodines.
