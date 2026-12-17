use base64::{Engine, engine::general_purpose::STANDARD};
use ed25519_dalek::{Signer, SigningKey, pkcs8::EncodePublicKey};
use proof_rs::port::{
    default_proof_sidecar_path, existing_proof_sidecar_path, verify_probraw_proof,
};

use serde_json::json;
use sha2::{Digest, Sha256};
use std::fs;
use std::path::PathBuf;

fn hash(data: &[u8]) -> String {
    hex::encode(Sha256::digest(data))
}

struct Temp(PathBuf);
impl Temp {
    fn new() -> Self {
        let path = std::env::temp_dir().join(format!(
            "probraw-proof-test-{}-{:?}",
            std::process::id(),
            std::thread::current().id()
        ));
        fs::create_dir(&path).unwrap();
        Self(path)
    }
}
impl Drop for Temp {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.0);
    }
}

#[test]
fn sidecar_precedence_and_suffixes() {
    let temp = Temp::new();
    let image = temp.0.join("foto.v1.tiff");
    let select = || existing_proof_sidecar_path(image.clone()).unwrap();
    let default = default_proof_sidecar_path(image.clone()).unwrap();
    assert_eq!(default, temp.0.join("foto.v1.tiff.probraw.proof.json"));
    assert_eq!(select(), default);
    for label in ["iccraw", "nexoraw", "probraw"] {
        let path = temp.0.join(format!("foto.v1.tiff.{label}.proof.json"));
        fs::write(&path, b"{}").unwrap();
        assert_eq!(select(), path);
    }
    assert!(default_proof_sidecar_path(".".into()).is_err());
}

#[test]
fn signed_payload_and_external_key() {
    let temp = Temp::new();
    let mut seed = zeroize::Zeroizing::new([0_u8; 32]);
    getrandom::fill(seed.as_mut()).unwrap();
    let key = SigningKey::from_bytes(&seed);
    let public = key.verifying_key();
    let pem = temp.0.join("public.pem");
    fs::write(
        &pem,
        public.to_public_key_pem(pkcs8::LineEnding::LF).unwrap(),
    )
    .unwrap();
    let fingerprint = hash(public.to_public_key_der().unwrap().as_bytes());
    // CPython json.dumps(sort_keys=True, separators=(",",":"), ensure_ascii=False).
    let settings = r#"{"ev":1e-07,"g":1.0,"id":"Lámpara","z":-0.0}"#;
    assert_eq!(
        hash(settings.as_bytes()),
        "dd40147cbfdc88136227b35c61ecb2f22b0ce482b79813870198c5c02ff5be19"
    );
    let message = format!(
        r#"{{"process":{{"render_settings":{settings},"render_settings_sha256":"{}"}},"signer":{{"public_key_sha256":"{fingerprint}"}}}}"#,
        hash(settings.as_bytes())
    );
    let mut data: serde_json::Value = serde_json::from_str(&message).unwrap();
    data["signature"] = json!({"value":STANDARD.encode(key.sign(message.as_bytes()).to_bytes()),
        "signed_payload_sha256":hash(message.as_bytes())});
    let path = temp.0.join("proof.json");
    fs::write(&path, data.to_string()).unwrap();
    let verify = || verify_probraw_proof(path.clone(), None, None, Some(pem.clone())).unwrap();
    let output = verify();
    assert_eq!(output["status"], "ok");
    assert_eq!(output["signature_valid"], true);
    assert_eq!(output["output_tiff"]["checked"], false);
    assert_eq!(output["source_raw"]["checked"], false);
    data["process"]["render_settings"]["ev"] = json!(10.0);
    fs::write(&path, data.to_string()).unwrap();
    let tampered = verify();
    assert_eq!(tampered["status"], "failed");
    assert_eq!(tampered["signature_error"], "invalid_signature");
    assert_eq!(tampered["render_settings_hash"]["ok"], false);
}

#[test]
fn missing_file_and_signature() {
    let temp = Temp::new();
    let path = temp.0.join("absent.json");
    let verify = || verify_probraw_proof(path.clone(), None, None, None).unwrap_err();
    assert!(verify().contains("FileNotFoundError"));
    fs::write(&path, b"{}").unwrap();
    assert!(verify().contains("El proof no contiene bloque de firma"));
    fs::write(&path, br#"{"signature":{}}"#).unwrap();
    assert!(verify().contains("El proof no contiene clave publica embebida"));
}

#[test]
fn render_settings_and_staged_export_fail_before_publication() {
    use proof_rs::port::export::{Export, Render, SigningConfig};
    let recipe = json!({
        "raw_developer":"libraw","demosaic_algorithm":"dcb","output_space":"srgb",
        "working_space":"scene_linear_camera_rgb","output_linear":true
    });
    let render = Render {
        recipe: &recipe,
        profile_path: None,
        color_management_mode: "no_profile",
    };
    let settings = render.settings(None, None, None).unwrap();
    // Original build_render_settings with the five fields above.
    assert_eq!(
        settings["settings_sha256"],
        "0f5976fa9051dd574eb962fbe42bb6e487edb46b9fcda9075daa157fe4936b0a"
    );
    let temp = Temp::new();
    let output = temp.0.join("result.tif");
    let staged = temp.0.join("stage.tif");
    let source = temp.0.join("image.nef");
    let private = temp.0.join("absent.pem");
    let config = SigningConfig {
        private_key_path: &private,
        public_key_path: None,
        key_passphrase: None,
        signer_name: "Test",
        signer_id: None,
    };
    let job = Export {
        source_raw: &source,
        output_tiff: &output,
        raw_metadata: &json!({}),
        render,
        render_settings: &settings,
        c2pa_status: None,
        c2pa_embedded: false,
        software_version: "test",
        generated_at_utc: "2002-03-04T01:02:03Z",
    };
    let failure = || job.prepare(&config, None, Some(&staged)).err().unwrap();
    assert!(failure().contains("No existe TIFF final"));
    fs::write(&staged, b"synthetic").unwrap();
    assert!(failure().contains("No existe RAW fuente"));
    fs::write(&source, b"synthetic").unwrap();
    assert!(failure().contains("No existe clave privada"));
    assert!(!output.exists());
    assert!(!default_proof_sidecar_path(output).unwrap().exists());
}
