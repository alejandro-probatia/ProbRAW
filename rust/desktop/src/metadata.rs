//! Native equivalent of metadata_viewer.metadata_display_sections.
//! Keep the presentation separate from the original, ordered CLI report.
use qa_rs::port::{dump_unicode, python_number};
use serde_json::{Value as V, json};

fn present(v: &V) -> bool {
    !v.is_null() && v != "" && !v.as_array().is_some_and(Vec::is_empty)
}
fn first<'a>(map: &'a V, keys: &[&str]) -> &'a V {
    for key in keys {
        if present(&map[*key]) {
            return &map[*key];
        }
        if let Some((_, v)) = map
            .as_object()
            .and_then(|m| m.iter().rev().find(|(k, _)| k.eq_ignore_ascii_case(key)))
            && present(v)
        {
            return v;
        }
    }
    &V::Null
}
fn sorted(map: &V) -> Vec<(&String, &V)> {
    let mut entries: Vec<_> = map.as_object().into_iter().flatten().collect();
    entries.sort_by_key(|(k, _)| *k);
    entries
}
fn inline(v: &V) -> String {
    match v {
        V::Array(a) => format!("[{}]", a.iter().map(inline).collect::<Vec<_>>().join(", ")),
        V::Object(_) => format!(
            "{{{}}}",
            sorted(v)
                .into_iter()
                .map(|(k, v)| format!("{}: {}", json!(k), inline(v)))
                .collect::<Vec<_>>()
                .join(", ")
        ),
        V::Number(n) => python_number(n),
        _ => v.to_string(),
    }
}
fn plain(v: &V) -> String {
    match v {
        V::Null => String::new(),
        V::String(s) => s.clone(),
        V::Bool(b) => if *b { "True" } else { "False" }.into(),
        _ => inline(v),
    }
}
fn decimal(s: String) -> String {
    s.trim_end_matches('0').trim_end_matches('.').into()
}
fn six(n: f64) -> String {
    if n == 0.0 {
        return "0".into();
    }
    let raw = format!("{n:.5e}");
    let Some((mantissa, power)) = raw.split_once('e') else {
        return raw;
    };
    let Ok(e) = power.parse::<i32>() else {
        return raw;
    };
    if !(-4..6).contains(&e) {
        format!("{}e{e:+03}", decimal(mantissa.into()))
    } else if e == 5 {
        format!("{n:.0}")
    } else {
        decimal(format!("{n:.p$}", p = (5 - e) as usize))
    }
}
fn number(v: &V) -> Option<f64> {
    v.as_f64()
        .or_else(|| v.as_str()?.trim().parse().ok())
        .filter(|n| n.is_finite())
}
fn formatted(v: &V) -> String {
    match number(v) {
        Some(0.0) => "0".into(),
        Some(n) if !(0.001..1000.0).contains(&n.abs()) => six(n),
        Some(n) => decimal(format!("{n:.4}")),
        None => plain(v),
    }
}
fn field(v: &V) -> String {
    if v.is_f64() { formatted(v) } else { plain(v) }
}
fn bytes(v: &V) -> String {
    let Some(mut n) = number(v) else {
        return field(v);
    };
    if n < 1024.0 {
        return format!("{} B", n as i64);
    }
    for unit in ["KB", "MB", "GB", "TB"] {
        n /= 1024.0;
        if n < 1024.0 || unit == "TB" {
            return format!("{n:.2} {unit}");
        }
    }
    unreachable!()
}
fn exposure(v: &V) -> String {
    match number(v) {
        Some(n) if n >= 1.0 => format!("{} s", decimal(format!("{n:.3}"))),
        Some(n) if n > 0.0 => format!("1/{:.0} s ({} s)", 1. / n, six(n)),
        _ => field(v),
    }
}
fn aperture(v: &V) -> String {
    number(v)
        .map(|n| decimal(format!("f/{n:.1}")))
        .unwrap_or_else(|| field(v))
}
fn with_unit(v: &V, unit: &str) -> String {
    let text = field(v);
    if text.is_empty() || text.to_lowercase().contains(unit) {
        text
    } else {
        format!("{text} {unit}")
    }
}
fn dimensions(raw: &V) -> String {
    let side = |name: &str| {
        plain(first(
            raw,
            &[
                &format!("EXIF:{name}"),
                &format!("File:{name}"),
                &format!("Composite:{name}"),
            ],
        ))
    };
    let w = side("ImageWidth");
    let h = side("ImageHeight");
    if w.is_empty() || h.is_empty() || w == "0" || h == "0" {
        field(first(raw, &["Composite:ImageSize"]))
    } else {
        format!("{w} x {h} px")
    }
}

fn item(label: &str, value: String) -> V {
    json!({"label":label,"value":value})
}
fn group(title: &str, items: Vec<V>) -> V {
    json!({"title":title,"items":items})
}
fn rows(title: &str, items: &[(&str, String)]) -> V {
    group(
        title,
        items
            .iter()
            .filter(|(_, s)| !s.is_empty())
            .map(|(k, s)| item(k, s.clone()))
            .collect(),
    )
}
fn dict(title: &str, values: &V, empty: &str) -> V {
    let mut items: Vec<_> = sorted(values)
        .into_iter()
        .map(|(k, v)| item(k, field(v)))
        .collect();
    if items.is_empty() && !empty.is_empty() {
        items.push(item("Estado", empty.into()));
    }
    group(title, items)
}
fn render(out: &mut Vec<V>, title: &str, data: &V) {
    if !data.as_object().is_some_and(|m| !m.is_empty()) {
        out.push(rows(title, &[("Estado", "No registrado".into())]));
        return;
    }
    let recipe = &data["recipe_parameters"];
    let color = &data["color_management"];
    let pipeline = &color["raw_color_pipeline"];
    let repro = &data["reproducibility"];
    out.push(rows(
        &format!("{title}: receta RAW"),
        &[
            ("Hash ajustes", field(&data["settings_sha256"])),
            ("RAW developer", field(&recipe["raw_developer"])),
            ("Demosaicing", field(&recipe["demosaic_algorithm"])),
            ("Black level", field(&recipe["black_level_mode"])),
            ("WB modo", field(&recipe["white_balance_mode"])),
            ("WB multiplicadores", field(&recipe["wb_multipliers"])),
            (
                "Exposicion receta EV",
                field(&recipe["exposure_compensation"]),
            ),
            ("Curva receta", field(&recipe["tone_curve"])),
            ("Espacio trabajo", field(&recipe["working_space"])),
            ("Espacio salida", field(&recipe["output_space"])),
            ("Salida lineal", field(&recipe["output_linear"])),
            ("Motor perfil", field(&recipe["profile_engine"])),
            ("Args Argyll colprof", field(&recipe["argyll_colprof_args"])),
        ],
    ));
    out.push(dict(
        &format!("{title}: detalle y nitidez"),
        &data["detail_adjustments"],
        "Sin ajustes de detalle declarados",
    ));
    out.push(dict(
        &format!("{title}: contraste, tono y render"),
        &data["render_adjustments"],
        "Sin ajustes de render declarados",
    ));
    out.push(rows(
        &format!("{title}: gestion de color"),
        &[
            ("Modo", field(&color["mode"])),
            ("Rol ICC", field(&color["icc_profile_role"])),
            ("ICC auxiliar", field(&color["icc_profile_path_auxiliary"])),
            ("ICC SHA-256", field(&color["icc_profile_sha256"])),
            ("Espacio trabajo", field(&color["working_space"])),
            ("Espacio salida", field(&color["output_space"])),
            ("Salida lineal", field(&color["output_linear"])),
            ("Motor RAW", field(&pipeline["raw_engine"])),
            ("Camera RGB -> XYZ/RGB", field(&pipeline["camera_to_xyz"])),
            (
                "Transformacion exportacion",
                field(&pipeline["export_transform"]),
            ),
            (
                "Transformacion monitor",
                field(&pipeline["display_transform"]),
            ),
            ("Pasos LibRaw", field(&pipeline["libraw_linear_steps"])),
        ],
    ));
    out.push(rows(
        &format!("{title}: reproducibilidad"),
        &[
            (
                "Ajustes completos incrustados",
                field(&repro["complete_settings_embedded"]),
            ),
            ("Rol del hash", field(&repro["settings_sha256_role"])),
            (
                "Entradas para reproduccion",
                field(&repro["experimental_replay_inputs"]),
            ),
            ("Contexto", field(&data["context"])),
        ],
    ));
}

fn proof_status(proof: &V) -> String {
    match proof["status"].as_str().unwrap_or_default() {
        "ok" => "ProbRAW Proof valido",
        "absent" => "Sin sidecar ProbRAW Proof",
        "invalid" => "ProbRAW Proof no valido",
        "error" => "Error de lectura/verificacion Proof",
        "not_probraw_proof" => "JSON no es ProbRAW Proof",
        "failed" => "ProbRAW Proof fallido",
        s => s,
    }
    .into()
}
fn status(c: &V) -> String {
    match c["status"].as_str().unwrap_or_default() {
        "ok" if untrusted(c) => "Manifiesto C2PA legible con identidad local",
        "ok" => "Manifiesto C2PA legible",
        "absent_or_invalid" => "Ausente o no valido",
        "unavailable" => "Soporte C2PA no instalado",
        "error" => "Error de lectura C2PA",
        "skipped" => "Lectura C2PA omitida",
        s => s,
    }
    .into()
}
fn signature(c: &V) -> String {
    let sig = &c["signature_info"];
    if !sig.is_object() {
        return String::new();
    }
    let name = first(sig, &["common_name", "issuer"])
        .as_str()
        .unwrap_or("firmante no declarado");
    let mut parts = vec![name.to_owned()];
    for key in ["alg", "time"] {
        if present(&sig[key]) {
            parts.push(plain(&sig[key]));
        }
    }
    parts.join(" / ")
}
fn untrusted(c: &V) -> bool {
    c["validation_status"].as_array().is_some_and(|a| {
        !a.is_empty()
            && a.iter().all(|v| {
                v["code"] == "signingCredential.untrusted" || v == "signingCredential.untrusted"
            })
    })
}
fn validation(c: &V) -> String {
    if c["status"] != "ok" {
        return c["reason"]
            .as_str()
            .filter(|s| !s.is_empty())
            .unwrap_or("No hay manifiesto C2PA validable")
            .into();
    }
    if untrusted(c) {
        return "Firma tecnica legible; firmante local no incluido en lista de confianza CAI"
            .into();
    }
    let checks = &c["validation_status"];
    if !present(checks) {
        return "Sin errores declarados".into();
    }
    match checks.as_array() {
        Some(a) => a
            .iter()
            .map(|v| plain(v.get("code").unwrap_or(v)))
            .collect::<Vec<_>>()
            .join("; "),
        None => field(checks),
    }
}
fn link_summary(c: &V, link: &V) -> String {
    if c["status"] != "ok" {
        return String::new();
    }
    if !c["manifest_store"].is_object() {
        return "No evaluable".into();
    }
    if !link.is_object() {
        return "No encontrado".into();
    }
    let raw = &link["raw_identity"];
    if let Some(sha) = raw["sha256"].as_str().filter(|s| !s.is_empty()) {
        let name = raw["basename"]
            .as_str()
            .filter(|s| !s.is_empty())
            .unwrap_or("RAW");
        return format!(
            "{name} / SHA-256 {}...",
            sha.chars().take(16).collect::<String>()
        );
    }
    "Asercion presente".into()
}

fn evidence(proof: &V, c: &V, link: &V) -> Vec<V> {
    let doc = &proof["proof"];
    let process = &doc["process"];
    let source = &doc["subject"]["source_raw"];
    let tiff = &doc["subject"]["output_tiff"];
    let signer = &doc["signer"];
    let mut out = vec![
        rows(
            "ProbRAW Proof",
            &[
                ("Estado", proof_status(proof)),
                ("Sidecar", field(&proof["proof_path"])),
                (
                    "Firma",
                    if proof["signature_valid"] == true {
                        "valida".into()
                    } else {
                        field(&proof["signature_error"])
                    },
                ),
                (
                    "Clave publica SHA-256",
                    field(&proof["public_key_sha256_actual"]),
                ),
                ("Firmante", field(&signer["name"])),
            ],
        ),
        rows(
            "Vinculo RAW-TIFF Proof",
            &[
                ("RAW SHA-256", field(&source["sha256"])),
                ("RAW", field(&source["basename"])),
                ("TIFF SHA-256", field(&tiff["sha256"])),
                ("TIFF", field(&tiff["basename"])),
                ("Hash receta", field(&process["recipe_sha256"])),
                ("Hash ajustes", field(&process["render_settings_sha256"])),
                ("Demosaicing", field(&process["demosaicing_algorithm"])),
                ("Modo color", field(&process["color_management_mode"])),
            ],
        ),
    ];
    render(
        &mut out,
        "Ajustes TIFF ProbRAW Proof",
        &process["render_settings"],
    );
    if c["status"] != "ok" {
        let (result, next) = match c["status"].as_str().unwrap_or_default() {
            "unavailable" => (
                "No se puede evaluar C2PA porque falta el extra c2pa.",
                "Instalar el extra opcional c2pa y volver a leer el archivo.",
            ),
            "absent_or_invalid" => (
                "Este archivo no contiene un manifiesto C2PA legible o el lector lo considera invalido.",
                "Los TIFF finales de ProbRAW deben exportarse con C2PA; vuelve a renderizar con firma configurada.",
            ),
            "skipped" => (
                "La lectura C2PA fue omitida para esta consulta.",
                "Activar la lectura C2PA para inspeccionar credenciales embebidas.",
            ),
            _ => (
                "No se ha podido obtener una credencial C2PA verificable.",
                "Revisar el motivo mostrado y conservar el manifiesto externo de ProbRAW.",
            ),
        };
        out.push(rows(
            "Estado C2PA",
            &[
                ("Estado", status(c)),
                ("Codigo interno", field(&c["status"])),
                ("Motivo", field(&c["reason"])),
                ("Validacion", validation(c)),
            ],
        ));
        out.push(rows(
            "Interpretacion forense",
            &[
                ("Resultado", result.into()),
                ("Vinculo RAW-TIFF C2PA", "No disponible".into()),
                ("Siguiente paso", next.into()),
            ],
        ));
        return out;
    }
    let raw = &link["raw_identity"];
    let info = &link["probraw"];
    out.push(rows(
        "Estado C2PA",
        &[
            ("Estado", field(&c["status"])),
            ("Manifiesto activo", field(&c["active_manifest_id"])),
            ("Firma", signature(c)),
            ("Validación", validation(c)),
        ],
    ));
    out.push(dict("Firma", &c["signature_info"], "No disponible"));
    out.push(group(
        "Aserciones",
        c["assertion_labels"]
            .as_array()
            .into_iter()
            .flatten()
            .enumerate()
            .map(|(i, label)| item(&(i + 1).to_string(), field(label)))
            .collect(),
    ));
    out.push(rows(
        "Vínculo RAW ProbRAW",
        &[
            ("RAW SHA-256", field(&raw["sha256"])),
            ("RAW", field(&raw["basename"])),
            ("Tamaño RAW", bytes(&raw["size_bytes"])),
            ("MIME RAW", field(&raw["mime_type"])),
            ("Hash receta", field(&info["recipe_sha256"])),
            ("Hash ICC", field(&info["icc_profile_sha256"])),
            (
                "Hash ajustes render",
                field(&info["render_settings_sha256"]),
            ),
            ("Backend RAW", field(&info["raw_backend"])),
            ("Demosaicing", field(&info["demosaicing_algorithm"])),
            ("Espacio salida", field(&info["output_space"])),
            ("Modo color", field(&info["color_management_mode"])),
            ("Generado UTC", field(&info["generated_at_utc"])),
        ],
    ));
    render(
        &mut out,
        "Ajustes TIFF ProbRAW C2PA",
        &link["render_settings"],
    );
    let status = &c["validation_status"];
    let checks = if !present(status) {
        vec![item("Estado", "Sin errores declarados".into())]
    } else if let Some(list) = status.as_array() {
        list.iter()
            .enumerate()
            .map(|(i, entry)| {
                let key = field(&entry["code"]);
                let fallback = format!("Validación {}", i + 1);
                let detail = first(entry, &["explanation", "url"]);
                item(
                    if key.is_empty() { &fallback } else { &key },
                    field(if present(detail) { detail } else { entry }),
                )
            })
            .collect()
    } else {
        vec![item("Estado", field(status))]
    };
    out.push(group("Validacion", checks));
    out
}

fn gps_data(gps: &V) -> Vec<V> {
    if gps.as_object().is_none_or(|m| m.is_empty()) {
        return vec![rows("GPS", &[("Estado", "No hay coordenadas GPS".into())])];
    }
    let lat = first(gps, &["GPS:GPSLatitude", "Composite:GPSLatitude"]);
    let lon = first(gps, &["GPS:GPSLongitude", "Composite:GPSLongitude"]);
    let map = if present(lat) && present(lon) {
        format!("https://maps.google.com/?q={},{}", plain(lat), plain(lon))
    } else {
        String::new()
    };
    vec![
        rows(
            "Coordenadas",
            &[
                (
                    "Latitud",
                    field(first(gps, &["GPS:GPSLatitude", "Composite:GPSLatitude"])),
                ),
                (
                    "Longitud",
                    field(first(gps, &["GPS:GPSLongitude", "Composite:GPSLongitude"])),
                ),
                (
                    "Altitud",
                    with_unit(
                        first(gps, &["GPS:GPSAltitude", "Composite:GPSAltitude"]),
                        "m",
                    ),
                ),
                (
                    "Fecha GPS",
                    field(first(gps, &["GPS:GPSDateStamp", "Composite:GPSDateTime"])),
                ),
                ("Hora GPS", field(first(gps, &["GPS:GPSTimeStamp"]))),
                ("Mapa", map),
            ],
        ),
        dict("Todos los campos GPS", gps, ""),
    ]
}

fn summary(file: &V, raw: &V, gps: &V, proof: &V, c: &V, link: &V) -> Vec<V> {
    vec![
        rows(
            "Archivo",
            &[
                ("Nombre", field(&file["basename"])),
                ("Ruta", field(&file["path"])),
                (
                    "Tipo",
                    match first(raw, &["File:MIMEType", "File:FileType"]) {
                        V::Null => field(&file["extension"]),
                        v => field(v),
                    },
                ),
                ("Tamaño", bytes(&file["size_bytes"])),
                ("Modificado UTC", field(&file["modified_utc"])),
            ],
        ),
        rows(
            "Cámara",
            &[
                ("Marca", field(first(raw, &["EXIF:Make", "IFD0:Make"]))),
                ("Modelo", field(first(raw, &["EXIF:Model", "IFD0:Model"]))),
                (
                    "Número de serie",
                    field(first(
                        raw,
                        &[
                            "EXIF:SerialNumber",
                            "MakerNotes:SerialNumber",
                            "Composite:SerialNumber",
                        ],
                    )),
                ),
                (
                    "Firmware / software",
                    field(first(raw, &["EXIF:Software", "IFD0:Software"])),
                ),
                (
                    "Autor / propietario",
                    field(first(
                        raw,
                        &["EXIF:Artist", "IFD0:Artist", "EXIF:OwnerName"],
                    )),
                ),
            ],
        ),
        rows(
            "Captura",
            &[
                (
                    "Fecha/hora original",
                    field(first(
                        raw,
                        &[
                            "EXIF:DateTimeOriginal",
                            "EXIF:CreateDate",
                            "Composite:SubSecDateTimeOriginal",
                        ],
                    )),
                ),
                (
                    "Exposición",
                    exposure(first(raw, &["EXIF:ExposureTime", "Composite:ShutterSpeed"])),
                ),
                (
                    "Apertura",
                    aperture(first(raw, &["EXIF:FNumber", "Composite:Aperture"])),
                ),
                ("ISO", field(first(raw, &["EXIF:ISO", "Composite:ISO"]))),
                (
                    "Compensación EV",
                    field(first(
                        raw,
                        &[
                            "EXIF:ExposureCompensation",
                            "Composite:ExposureCompensation",
                        ],
                    )),
                ),
                (
                    "Programa / modo",
                    field(first(raw, &["EXIF:ExposureProgram", "EXIF:ExposureMode"])),
                ),
                ("Medición", field(first(raw, &["EXIF:MeteringMode"]))),
                ("Flash", field(first(raw, &["EXIF:Flash"]))),
                (
                    "Balance de blancos",
                    field(first(raw, &["EXIF:WhiteBalance", "Composite:WhiteBalance"])),
                ),
                (
                    "Fuente de luz",
                    field(first(raw, &["EXIF:LightSource", "Composite:LightSource"])),
                ),
            ],
        ),
        rows(
            "Óptica",
            &[
                (
                    "Lente",
                    field(first(
                        raw,
                        &["Composite:LensID", "EXIF:LensModel", "MakerNotes:Lens"],
                    )),
                ),
                (
                    "Focal",
                    with_unit(
                        first(raw, &["EXIF:FocalLength", "Composite:FocalLength"]),
                        "mm",
                    ),
                ),
                (
                    "Focal equivalente 35 mm",
                    with_unit(
                        first(
                            raw,
                            &["EXIF:FocalLengthIn35mmFormat", "Composite:FocalLength35efl"],
                        ),
                        "mm",
                    ),
                ),
                (
                    "Distancia de enfoque",
                    field(first(
                        raw,
                        &["Composite:FocusDistance", "MakerNotes:FocusDistance"],
                    )),
                ),
            ],
        ),
        rows(
            "Imagen",
            &[
                ("Dimensiones", dimensions(raw)),
                (
                    "Megapíxeles",
                    formatted(first(raw, &["Composite:Megapixels"])),
                ),
                (
                    "Orientación",
                    field(first(raw, &["EXIF:Orientation", "IFD0:Orientation"])),
                ),
                (
                    "Bits por muestra",
                    field(first(raw, &["EXIF:BitsPerSample"])),
                ),
                ("Compresión", field(first(raw, &["EXIF:Compression"]))),
                (
                    "Espacio color",
                    field(first(raw, &["EXIF:ColorSpace", "Composite:ColorSpace"])),
                ),
                (
                    "Perfil ICC",
                    field(first(
                        raw,
                        &["ICC_Profile:ProfileDescription", "EXIF:ProfileName"],
                    )),
                ),
            ],
        ),
        rows(
            "Localización",
            &[
                (
                    "Estado GPS",
                    if gps.as_object().is_some_and(|m| !m.is_empty()) {
                        "presente"
                    } else {
                        "sin GPS"
                    }
                    .into(),
                ),
                (
                    "Latitud",
                    field(first(gps, &["GPS:GPSLatitude", "Composite:GPSLatitude"])),
                ),
                (
                    "Longitud",
                    field(first(gps, &["GPS:GPSLongitude", "Composite:GPSLongitude"])),
                ),
                (
                    "Altitud",
                    with_unit(
                        first(gps, &["GPS:GPSAltitude", "Composite:GPSAltitude"]),
                        "m",
                    ),
                ),
            ],
        ),
        rows(
            "Prueba forense",
            &[
                ("ProbRAW Proof", proof_status(proof)),
                ("Proof sidecar", field(&proof["proof_path"])),
                ("Estado", status(c)),
                ("Motivo", field(&c["reason"])),
                ("Manifiesto activo", field(&c["active_manifest_id"])),
                ("Firma", signature(c)),
                ("Validación", validation(c)),
                ("Vinculo RAW", link_summary(c, link)),
            ],
        ),
    ]
}
fn sections(mut input: V) -> V {
    let exif = &input["exif_gps"];
    let raw = &exif["all"];
    let gps = &exif["gps"];
    let c = &input["c2pa"];
    let proof = &input["probraw_proof"];
    let link = probraw_c2pa_io::extract_link(&c["manifest_store"]).unwrap_or(V::Null);
    let groups: Vec<V> = sorted(&exif["groups"])
        .into_iter()
        .map(|(name, map)| dict(name, map, ""))
        .collect();
    let mut view = json!({
        "summary":summary(&input["file"],raw,gps,proof,c,&link),
        "exif":groups, "gps":gps_data(gps), "c2pa":evidence(proof,c,&link)
    });
    // Only the Todo page is sorted, exactly like _json_text in the original viewer.
    input.sort_all_objects();
    view["all"] = V::String(dump_unicode(&input).replace("\r\n", "\n"));
    view
}
pub fn metadata_display(payload: &str) -> Result<String, String> {
    let input = serde_json::from_str(payload).map_err(|e| e.to_string())?;
    Ok(sections(input).to_string())
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn summary_preserves_units_and_precision() {
        assert_eq!(exposure(&json!(0.003125)), "1/320 s (0.003125 s)");
        assert_eq!(bytes(&json!(1536)), "1.50 KB");
        assert_eq!(six(0.00005), "5e-05");
        assert_eq!(six(999999.99), "1e+06");
        assert_eq!(
            field(&json!({"z":[0.77,1],"a":"ñ"})),
            r#"{"a": "ñ", "z": [0.77, 1]}"#
        );
    }
    #[test]
    fn no_coordinate_is_invented() {
        let view = sections(
            json!({"exif_gps":{"gps":{"GPS:GPSLatitude":0.0}},"c2pa":{"status":"skipped"}}),
        );
        assert_eq!(
            view["gps"][0]["items"],
            json!([{"label":"Latitud","value":"0"}])
        );
        assert_eq!(view["c2pa"][3]["items"][0]["value"], "Lectura C2PA omitida");
    }
}
