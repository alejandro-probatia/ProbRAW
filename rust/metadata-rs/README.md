# Metadatos EXIF, GPS, ProbRAW Proof y C2PA

[port.rs](src/port.rs) divide las claves con grupo, agrupa etiquetas EXIF y GPS y selecciona un manifiesto dentro de un objeto ya decodificado. El adaptador [metadata_source.py](../fixtures/metadata_source.py) extrae las cinco funciones puras de [metadata_viewer.py](../../src/probraw/metadata_viewer.py) sin modificarlas. Antes de las pruebas, `inspect` comprueba su igualdad con el módulo actual.

El [comando metadata](../app/src/metadata.rs) lee la fecha UTC y tamaño del archivo, invoca ExifTool con grupos, conserva el orden de las advertencias y comprueba las firmas mediante `proof-rs`. Admite `--no-c2pa`, incluido `--out`. El JSON de consola conserva Unicode y el archivo escapa los caracteres no ASCII de acuerdo con Python. La falta de archivo se comprueba antes de resolver C2PA.

Cuando se solicita C2PA, [el lector compartido](../app/src/c2pa.rs) consulta el SDK local sobre TIFF, PNG, JPEG o DNG. Un resultado `ok` en metadatos indica que el SDK pudo leer el almacén. El informe conserva el estado de validación del SDK y la información de la firma. La comprobación del vínculo con el RAW corresponde a `verify-c2pa`. Si el lector informa de un error, el comando conserva la razón recibida y devuelve `absent_or_invalid`. La opción `--no-c2pa` omite por completo esta lectura.

Para un TIFF firmado con acciones de ProbRAW, el lector de Python produjo tres serializaciones distintas en tres lecturas consecutivas del mismo archivo en Windows con el SDK 0.80.0. Cambió el orden de las claves en `actions[].parameters`. En WSL con el SDK 0.92.4 se observó una sola serialización en tres lecturas. Para conservar el contrato común se delegan en ambos sistemas los manifiestos con mapas `parameters` de varias claves. No se reordena el JSON. También se delegan los formatos y versiones del SDK sin soporte, las variantes de Proof no representables, las salidas de ExifTool no UTF-8 o de más de 64 MiB y los diagnósticos no reproducidos. La delegación ocurre antes de escribir. Con `PROBRAW_NATIVE_ONLY=1` se devuelve 125.

## Comprobación

Desde la raíz con el entorno de referencia, `PYTHONPATH=src`, ExifTool y el CLI compilado. Se puede seleccionar un ejecutable distinto con `PROBRAW_NATIVE_CLI`.

```text
python rust/fixtures/metadata_source.py
rust-anything build rust/metadata-rs
rust-anything diff rust/metadata-rs
rust-anything gate rust/metadata-rs
rust-anything fuzz rust/metadata-rs --cases 1500 --seed 20261214
python rust/fixtures/metadata_verify.py
```

El ensayo del CLI pasó 25 de 25 comparaciones en Windows y en Ubuntu bajo WSL. Usa copias temporales y compara todos los bytes de salida, incluidas las fechas de acceso. Cubre TIFF, NEF, nombres Unicode, archivo ausente, ExifTool no disponible, Proof válido y alterado, esquemas heredados y JSON erróneo. Con el SDK instalado también compara cinco archivos sin manifiesto válido y dos controles firmados. Una identidad efímera de prueba firma un TIFF con acciones sin parámetros. Después se altera una copia y se comprueba el resultado real de ambas lecturas. Otros dos casos confirman que se conserva un archivo testigo cuando se delega.

