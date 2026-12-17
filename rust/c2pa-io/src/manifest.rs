//! Construct the two assertions from the precise recipe and ICC already
//! selected for Proof. The RAW link is a JSON string in the C2PA document.
use super::{Asset, Config};
use core_rs::port::sha256_file;
use probraw_canonical::compact;
use serde_json::{Value, json};
use sha2::{Digest, Sha256};

const LINK: &str = "org.probatia.probraw.raw-link.v1";
fn fields(input: &Value, keys: &[&str]) -> Value {
    Value::Object(
        keys.iter()
            .map(|&k| (k.to_owned(), input[k].clone()))
            .collect(),
    )
}

fn summary(settings: &Value) -> Value {
    let mut output = fields(
        settings,
        &[
            "settings_sha256",
            "detail_adjustments",
            "render_adjustments",
            "color_management",
            "context",
        ],
    );
    output["recipe_parameters"] = fields(
        &settings["recipe_parameters"],
        &[
            "raw_developer",
            "demosaic_algorithm",
            "black_level_mode",
            "white_balance_mode",
            "wb_multipliers",
            "exposure_compensation",
            "tone_curve",
            "working_space",
            "output_space",
            "output_linear",
            "profile_engine",
            "argyll_colprof_args",
        ],
    );
    output["complete_render_settings_embedded"] = json!(true);
    output
}

fn camera(data: &Value) -> Value {
    let mut out = fields(
        data,
        &[
            "camera_model",
            "lens_model",
            "iso",
            "exposure_time_seconds",
            "capture_datetime",
            "dimensions",
            "cfa_pattern",
            "available_white_balance",
            "black_level",
            "black_level_per_channel",
            "white_level",
            "intermediate_working_space",
            "embedded_profile_description",
            "embedded_profile_source",
        ],
    );
    out["white_balance_multipliers"] = data["wb_multipliers"].clone();
    out
}

fn mime(ext: &str) -> Result<&'static str, String> {
    Ok(match ext {
        ".dng" => "image/x-adobe-dng",
        ".cr2" => "image/x-canon-cr2",
        ".cr3" => "image/x-canon-cr3",
        ".nef" => "image/x-nikon-nef",
        ".arw" => "image/x-sony-arw",
        ".raf" => "image/x-fuji-raf",
        ".rw2" => "image/x-panasonic-rw2",
        ".orf" => "image/x-olympus-orf",
        ".pef" => "image/x-pentax-pef",
        ".tif" | ".tiff" => "image/tiff",
        ".png" => "image/png",
        ".jpg" | ".jpeg" => "image/jpeg",
        _ => return Err("Formato de original C2PA no reconocido".into()),
    })
}

pub(crate) struct Manifest {
    pub json: String,
    pub ingredient: Option<(&'static str, String)>,
}

pub(crate) fn make(asset: &Asset<'_>, config: &Config) -> Result<Manifest, String> {
    let settings = asset.settings;
    let color = &settings["color_management"];
    let recipe = &settings["recipe_parameters"];
    let raw = asset.source;
    let name = raw
        .file_name()
        .and_then(|s| s.to_str())
        .ok_or("Ruta RAW no válida")?;
    let ext = format!(
        ".{}",
        raw.extension()
            .unwrap_or_default()
            .to_string_lossy()
            .to_lowercase()
    );
    let format = mime(&ext)?;
    let raw_sha = sha256_file(raw).map_err(|e| e.to_string())?;
    if asset.metadata["input_sha256"] != raw_sha {
        return Err("El original cambió antes de la firma C2PA".into());
    }
    let raw_len = raw.metadata().map_err(|e| e.to_string())?.len();
    let technical = config.technical.as_ref().filter(|p| p.exists());
    let technical_sha = technical
        .map(|p| sha256_file(p))
        .transpose()
        .map_err(|e| e.to_string())?;
    let version = env!("CARGO_PKG_VERSION");
    let recipe_sha = format!("{:x}", Sha256::digest(compact(recipe, true).as_bytes()));
    let instant = chrono::Utc::now().to_rfc3339_opts(chrono::SecondsFormat::Secs, true);
    let link = json!({
        "schema":LINK,"schema_version":1,
        "raw_identity":{
            "sha256":raw_sha,"size_bytes":raw_len,"basename":name,"extension":ext,
            "mime_type":format,"path_auxiliary":raw,"path_auxiliary_role":"non_probative_locator"
        },
        "camera_metadata":camera(asset.metadata),
        "probraw":{
            "software_name":"ProbRAW","software_version":version,
            "recipe_sha256":recipe_sha,"icc_profile_sha256":color["icc_profile_sha256"],
            "icc_profile_role":color["icc_profile_role"],"raw_backend":recipe["raw_developer"],
            "demosaicing_algorithm":recipe["demosaic_algorithm"],"output_space":recipe["output_space"],
            "color_management_mode":color["mode"],"render_settings_sha256":settings["settings_sha256"],
            "render_settings_summary":summary(settings),"technical_manifest_sha256":technical_sha,
            "technical_manifest_path_auxiliary":technical,"session_id":config.session,"generated_at_utc":instant,
        },
        "render_settings":settings,
        "forensic_notes":{
            "raw_sha256_is_probative_identifier":true,"raw_path_is_probative_identifier":false,
            "signed_output_hash_is_external_only":true,"raw_original_modified":false
        }
    });
    let agent = json!({"name":config.signer,"version":version});
    let manifest = json!({
        "claim_generator":format!("ProbRAW/{version}"),"title":asset.title()?,"format":"image/tiff",
        "assertions":[
            {"label":"c2pa.actions.v2","created":true,"data":{"actions":[
                {"action":"c2pa.created","digitalSourceType":"http://cv.iptc.org/newscodes/digitalsourcetype/digitalCapture",
                 "softwareAgent":agent,"parameters":{
                    "description":"Rendered TIFF generated by ProbRAW from a camera RAW source.",
                    "raw_sha256":raw_sha,"raw_link_assertion":LINK}},
                {"action":"org.probatia.probraw.rendered","softwareAgent":agent,"parameters":{
                    "raw_sha256":raw_sha,"recipe_sha256":recipe_sha,
                    "icc_profile_sha256":color["icc_profile_sha256"],"demosaicing_algorithm":recipe["demosaic_algorithm"],
                    "output_space":recipe["output_space"],"color_management_mode":color["mode"],
                    "render_settings_sha256":settings["settings_sha256"]
                }}
            ]}},
            {"label":LINK,"created":true,"kind":"Json","data":compact(&link,true)}
        ]
    });
    let ingredient = matches!(
        format,
        "image/tiff" | "image/jpeg" | "image/png" | "image/x-adobe-dng"
    )
    .then(|| {
        (
            format,
            json!({"title":name,"format":format,"relationship":"parentOf"}).to_string(),
        )
    });
    Ok(Manifest {
        json: manifest.to_string(),
        ingredient,
    })
}
