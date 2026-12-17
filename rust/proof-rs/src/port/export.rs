//! Export side of ProbRAW Proof. Preparation reads the exact bytes that
//! will be published but does not write. Applications can sign their staged
//! TIFF before committing the final TIFF and sidecar together.
use super::{
    UNHANDLED, canonical, compact, default_proof_sidecar_path, errors::os_error, file_sha256,
    fingerprint, normalized, public_key, sha256,
};
use base64::{Engine, engine::general_purpose::STANDARD};
use ed25519_dalek::{Signer, SigningKey};
use pkcs8::{DecodePrivateKey, EncodePublicKey, LineEnding};
use serde_json::{Value, json};
use std::{
    fs,
    path::{Path, PathBuf},
};
use zeroize::Zeroizing;

/// Deliberately no Debug or Serialize implementation for signing credentials.
pub struct SigningConfig<'a> {
    pub private_key_path: &'a Path,
    pub public_key_path: Option<&'a Path>,
    pub key_passphrase: Option<&'a str>,
    pub signer_name: &'a str,
    pub signer_id: Option<&'a str>,
}

/// The recipe is the full dataclass representation, including default values.
pub struct Render<'a> {
    pub recipe: &'a Value,
    pub profile_path: Option<&'a Path>,
    pub color_management_mode: &'a str,
}

pub struct Export<'a> {
    pub source_raw: &'a Path,
    pub output_tiff: &'a Path,
    pub raw_metadata: &'a Value,
    pub render: Render<'a>,
    pub render_settings: &'a Value,
    pub c2pa_status: Option<&'a Value>,
    pub c2pa_embedded: bool,
    pub software_version: &'a str,
    /// UTC, whole seconds, e.g. 2026-01-02T03:04:05Z.
    pub generated_at_utc: &'a str,
}

pub struct SignedProof {
    pub path: PathBuf,
    pub body: String,
    pub result: Value,
}

impl SignedProof {
    /// Match the file-writing protocol of sign_probraw_proof. A batch caller
    /// may also stage body itself and retain responsibility for both renames.
    pub fn write(self) -> Result<Value, String> {
        if let Some(parent) = self.path.parent() {
            fs::create_dir_all(parent).map_err(|e| os_error(parent, e))?;
        }
        fs::write(&self.path, self.body).map_err(|e| os_error(&self.path, e))?;
        Ok(self.result)
    }
}

fn normalized_json(data: &Value) -> Value {
    let mut result = data.clone();
    result.sort_all_objects();
    result
}
fn settings_block(value: Option<&Value>) -> Value {
    value
        .filter(|v| super::truthy(v))
        .map(normalized_json)
        .unwrap_or_else(|| json!({}))
}

fn raw_mime(suffix: &str) -> Result<&'static str, String> {
    Ok(match suffix {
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
        // Python uses system MIME registrations for other extensions.
        _ => return Err(UNHANDLED.into()),
    })
}

fn subject(
    logical: &Path,
    physical: &Path,
    tiff: bool,
    stream: Option<&mut fs::File>,
) -> Result<Value, String> {
    let name = logical
        .file_name()
        .and_then(|s| s.to_str())
        .ok_or(UNHANDLED)?;
    let ext = logical
        .extension()
        .and_then(|s| s.to_str())
        .filter(|s| !s.is_empty())
        .map_or_else(String::new, |s| format!(".{}", s.to_lowercase()));
    let mime = if tiff { "image/tiff" } else { raw_mime(&ext)? };
    let (digest, size) = if let Some(file) = stream {
        use std::io::Seek;
        let err = |e| os_error(logical, e);
        file.rewind().map_err(err)?;
        (
            super::stream_sha256(file, logical)?,
            file.metadata().map_err(err)?.len(),
        )
    } else {
        (
            file_sha256(physical)?,
            fs::metadata(physical)
                .map_err(|e| os_error(physical, e))?
                .len(),
        )
    };
    Ok(
        json!({"sha256":digest,"size_bytes":size,"basename":name,"extension":ext,
        "mime_type":mime,"path_auxiliary":logical,"path_auxiliary_role":"non_probative_locator"}),
    )
}

fn private_key(config: &SigningConfig<'_>) -> Result<SigningKey, String> {
    let path = normalized(config.private_key_path);
    if !path.exists() {
        return Err(format!(
            "FileNotFoundError: No existe clave privada ProbRAW Proof: {}",
            path.display()
        ));
    }
    let pem = Zeroizing::new(fs::read_to_string(&path).map_err(|e| os_error(&path, e))?);
    let password = config.key_passphrase.filter(|p| !p.is_empty());
    match password {
        Some(p) => SigningKey::from_pkcs8_encrypted_pem(&pem, p.as_bytes()),
        None => SigningKey::from_pkcs8_pem(&pem),
    }
    .map_err(|_| UNHANDLED.into())
}

impl Render<'_> {
    fn role(&self) -> Option<&'static str> {
        self.profile_path?;
        Some(match self.color_management_mode {
            "camera_rgb_with_input_icc" => "session_input_icc",
            m if ["standard_", "assigned_", "converted_"]
                .iter()
                .any(|p| m.starts_with(p)) =>
            {
                "generic_output_icc"
            }
            _ => "icc_profile",
        })
    }

    fn profile_hash(&self, staged: Option<&Path>) -> Result<Option<String>, String> {
        staged
            .or(self.profile_path)
            .filter(|p| p.exists())
            .map(file_sha256)
            .transpose()
    }

    fn trace(&self) -> Result<Value, String> {
        let output = self.recipe["output_space"]
            .as_str()
            .ok_or(UNHANDLED)?
            .trim();
        let (to_xyz, transform) = match self.color_management_mode {
            "camera_rgb_with_input_icc" => (
                "deferred_to_embedded_session_input_icc",
                "embed_session_input_icc_without_output_conversion".to_string(),
            ),
            mode if mode.starts_with("standard_") => (
                "LibRaw_camera_profile_to_standard_rgb",
                format!("LibRaw_to_{output}_then_embed_standard_output_icc"),
            ),
            mode if mode.starts_with("converted_") => (
                "session_input_icc_used_by_ArgyllCMS_cctiff",
                format!("ArgyllCMS_cctiff_to_{output}_and_embed_output_icc"),
            ),
            "no_profile" => ("not_applied", "write_pixels_without_icc".to_string()),
            mode => ("mode_specific", mode.to_owned()),
        };
        Ok(json!({
            "raw_engine":"LibRaw/rawpy",
            "metadata_read":["camera_model","cfa_pattern","black_level","white_level","as_shot_white_balance","camera_matrix_if_available","embedded_profile_if_available"],
            "libraw_linear_steps":["raw_unpack","black_subtraction","white_normalization","white_balance_in_camera_space","demosaicing"],
            "probraw_linear_editing":{"working_space":self.recipe["working_space"],"domain":"float32_linear"},
            "display_transform":"preview_sRGB_to_monitor_ICC_with_LittleCMS_ImageCms",
            "export_transform":transform,"camera_to_xyz":to_xyz,
        }))
    }

    /// Build settings once, for use by both the C2PA stage and Proof.
    /// The caller supplies the actual export context, including compression.
    pub fn settings(
        &self,
        detail: Option<&Value>,
        adjustments: Option<&Value>,
        context: Option<&Value>,
    ) -> Result<Value, String> {
        self.settings_with_profile(detail, adjustments, context, None)
    }

    /// Hash the staged profile while retaining its final path in the signed data.
    pub fn settings_with_profile(
        &self,
        detail: Option<&Value>,
        adjustments: Option<&Value>,
        context: Option<&Value>,
        staged_profile: Option<&Path>,
    ) -> Result<Value, String> {
        let mut settings = json!({
            "schema":"org.probatia.probraw.render-settings.v1","schema_version":1,
            "recipe_parameters":normalized_json(self.recipe),
            "detail_adjustments":settings_block(detail),
            "render_adjustments":settings_block(adjustments),
            "color_management":{
                "mode":self.color_management_mode,"icc_profile_role":self.role(),
                "icc_profile_path_auxiliary":self.profile_path.map(normalized),
                "icc_profile_sha256":self.profile_hash(staged_profile)?,
                "output_space":self.recipe["output_space"],"working_space":self.recipe["working_space"],
                "output_linear":self.recipe["output_linear"],"raw_color_pipeline":self.trace()?,
            },
            "reproducibility":{
                "complete_settings_embedded":true,
                "settings_sha256_role":"integrity_check_over_recipe_detail_render_and_color_management",
                "experimental_replay_inputs":["recipe_parameters","detail_adjustments","render_adjustments","color_management"],
            },
            "context":settings_block(context),
        });
        settings["settings_sha256"] = json!(sha256(canonical(&settings).as_bytes()));
        Ok(settings)
    }
}

impl Export<'_> {
    /// If staged_tiff is present, use its bytes for the hash and size. The
    /// signed path is always output_tiff, which must receive those same bytes.
    pub fn prepare(
        &self,
        config: &SigningConfig<'_>,
        proof_path: Option<&Path>,
        staged_tiff: Option<&Path>,
    ) -> Result<SignedProof, String> {
        self.prepare_with_profile(config, proof_path, staged_tiff, None)
    }

    /// Hash the staged profile while retaining its final path in the signed data.
    pub fn prepare_with_profile(
        &self,
        config: &SigningConfig<'_>,
        proof_path: Option<&Path>,
        staged_tiff: Option<&Path>,
        staged_profile: Option<&Path>,
    ) -> Result<SignedProof, String> {
        self.prepare_staged(config, proof_path, staged_tiff, staged_profile, None)
    }

    /// Hash the actual temporary file even when it has no filesystem name.
    /// Only the intended final path appears in the Proof.
    pub fn prepare_with_stream(
        &self,
        config: &SigningConfig<'_>,
        tiff: &mut fs::File,
        staged_profile: &Path,
    ) -> Result<SignedProof, String> {
        self.prepare_staged(config, None, None, Some(staged_profile), Some(tiff))
    }

    fn prepare_staged(
        &self,
        config: &SigningConfig<'_>,
        proof_path: Option<&Path>,
        staged_tiff: Option<&Path>,
        staged_profile: Option<&Path>,
        stream: Option<&mut fs::File>,
    ) -> Result<SignedProof, String> {
        let output = normalized(self.output_tiff);
        let source = normalized(self.source_raw);
        let path = match proof_path {
            Some(p) => normalized(p),
            None => default_proof_sidecar_path(output.clone())?,
        };
        let physical = staged_tiff.unwrap_or(&output);
        if stream.is_none() && !physical.exists() {
            return Err(format!(
                "FileNotFoundError: No existe TIFF final para firmar con ProbRAW Proof: {}",
                output.display()
            ));
        }
        if !source.exists() {
            return Err(format!(
                "FileNotFoundError: No existe RAW fuente para ProbRAW Proof: {}",
                source.display()
            ));
        }
        let key = private_key(config)?;
        let public = match config.public_key_path {
            Some(file) => public_key(&Value::Null, Some(file.into()))?,
            None => key.verifying_key(),
        };
        let pem = public
            .to_public_key_pem(LineEnding::LF)
            .map_err(|_| UNHANDLED)?;
        let public_hash = fingerprint(&public)?;
        let raw = subject(&source, &source, false, None)?;
        let tiff = subject(&output, physical, true, stream)?;
        let metadata = self.raw_metadata;
        let recipe = self.render.recipe;
        let mut data = json!({
            "schema":"org.probatia.probraw.proof.v1","schema_version":1,"proof_type":"probraw-ed25519-sidecar-v1",
            "generated_at_utc":self.generated_at_utc,
            "subject":{"source_raw":raw,"output_tiff":tiff},
            "camera_metadata":{
                "camera_model":metadata["camera_model"],"lens_model":metadata["lens_model"],"iso":metadata["iso"],
                "exposure_time_seconds":metadata["exposure_time_seconds"],
                "capture_datetime":metadata["capture_datetime"],"dimensions":metadata["dimensions"],"cfa_pattern":metadata["cfa_pattern"],
            },
            "process":{
                "software_name":"ProbRAW","software_version":self.software_version,
                "raw_backend":recipe["raw_developer"],"demosaicing_algorithm":recipe["demosaic_algorithm"],
                "recipe_sha256":sha256(compact(recipe,true).as_bytes()),"recipe_parameters":normalized_json(recipe),
                "icc_profile_role":self.render.role(),"icc_profile_path_auxiliary":self.render.profile_path.map(normalized),
                "icc_profile_sha256":self.render.profile_hash(staged_profile)?,
                "color_management_mode":self.render.color_management_mode,
                "render_settings":normalized_json(self.render_settings),
                "render_settings_sha256":self.render_settings["settings_sha256"],
            },
            "c2pa":{"embedded":self.c2pa_embedded,"status":settings_block(self.c2pa_status),"is_required_for_probraw_proof":false},
            "forensic_notes":{
                "raw_original_modified":false,"raw_sha256_is_probative_identifier":true,
                "raw_path_is_probative_identifier":false,"output_tiff_sha256_signed_in_sidecar":true,
                "trust_model":"La confianza depende de la custodia/publicacion de la clave publica del firmante.",
            },
            "signer":{"name":config.signer_name,"signer_id":config.signer_id,"public_key_algorithm":"Ed25519",
                      "public_key_sha256":public_hash,"public_key_pem":pem},
        });
        let signed = canonical(&data);
        let sig = key.sign(signed.as_bytes());
        data["signature"] = json!({
            "algorithm":"Ed25519","canonicalization":"json-rfc8785-like-sort-keys-v1",
            "signed_payload_sha256":sha256(signed.as_bytes()),"value":STANDARD.encode(sig.to_bytes())
        });
        let body = json_rs::dump_unicode(&data);
        let result = json!({"proof_path":path,"proof_sha256":sha256(body.as_bytes()),
            "output_tiff_sha256":tiff["sha256"],"raw_sha256":raw["sha256"],
            "signer_public_key_sha256":public_hash,"c2pa_embedded":self.c2pa_embedded});
        Ok(SignedProof { path, body, result })
    }
}
