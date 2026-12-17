# Vocabulario de ProbRAW

Los nombres en Rust de la última columna son propuestas para los módulos pendientes.

| Concepto | Significado en ProbRAW | Nombre |
| --- | --- | --- |
| Receta | Parámetros de procesamiento normalizados desde YAML o JSON | `Recipe` |
| Guarda científica | Avisos por ajustes no neutros en modo de perfilado | `ScientificGuard` |
| Auditoría lineal | Imagen anterior a exposición y curva en el espacio lineal de la cámara | `audit_linear` |
| Región de muestra | Zona interior de cada parche que se usa para medir RGB | `sample_region` |
| Perfil de revelado | Balance de blancos y densidad estimados con parches neutros | `DevelopmentProfile` |
| ICC de sesión | Transformación de entrada asociada a las condiciones de captura | `SessionProfile` |
| ΔE2000 | Diferencia de color CIEDE2000 entre referencia y predicción | `delta_e2000` |
| Archivo auxiliar | JSON vinculado a un original o derivado, con ajustes o datos de procedencia | `sidecar` |
| Delegación | Petición que aún necesita el programa original para completarse | `fallback` |
| Imagen lineal | Anchura, altura, muestras RGB de precisión simple y perfil opcional | `core_rs::port::Raster` |
| Informe de exportación | Relación ordenada de imágenes, auditorías, versiones y huellas | `batch_manifest.json` |
| Prueba Proof | Documento firmado que enlaza fuente, TIFF y ajustes | `proof_rs::port::export::SignedProof` |
| Modo nativo | Bloqueo del retorno a Python, con código 125 para casos pendientes | `PROBRAW_NATIVE_ONLY` |
| Inspector | Lectura de metadatos, verificación Proof y diagnóstico de pantalla y color | `Editor::start_inspection` |
