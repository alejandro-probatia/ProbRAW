//! Internal driver for rust/fixtures/proof_sign_verify.py. Input arrives
//! on stdin and is never echoed. Only the public result and settings leave.
use proof_rs::port::export::{Export, Render, SigningConfig};
use serde_json::{Value, json};
use std::{path::Path, process::ExitCode};

fn sign(mut request: Value) -> Option<Value> {
    let secret = request["passphrase"].take();
    let password = match secret {
        Value::String(s) => Some(zeroize::Zeroizing::new(s)),
        Value::Null => None,
        _ => return None,
    };
    let path = |key: &str| request[key].as_str().map(Path::new);
    let render = Render {
        recipe: &request["recipe"],
        profile_path: path("profile_path"),
        color_management_mode: request["color_management_mode"].as_str()?,
    };
    let settings = render
        .settings(
            request.get("detail_adjustments"),
            request.get("render_adjustments"),
            request.get("context"),
        )
        .ok()?;
    let config = SigningConfig {
        private_key_path: path("private_key")?,
        public_key_path: path("public_key"),
        key_passphrase: password.as_ref().map(|s| s.as_str()),
        signer_name: request["signer_name"].as_str()?,
        signer_id: request["signer_id"].as_str(),
    };
    let export = Export {
        source_raw: path("source_raw")?,
        output_tiff: path("output_tiff")?,
        raw_metadata: &request["raw_metadata"],
        render,
        render_settings: &settings,
        c2pa_status: request.get("c2pa_status"),
        c2pa_embedded: request["c2pa_status"]["embedded"] == true,
        software_version: request["software_version"].as_str()?,
        generated_at_utc: request["generated_at_utc"].as_str()?,
    };
    let sidecar = export
        .prepare(&config, path("proof_path"), path("staged_tiff"))
        .ok()?;
    let result = sidecar.write().ok()?;
    Some(json!({"result": result,"settings":settings}))
}

fn main() -> ExitCode {
    let input = serde_json::from_reader(std::io::stdin().lock()).ok();
    if let Some(result) = input.and_then(sign) {
        println!("{result}");
        ExitCode::SUCCESS
    } else {
        ExitCode::from(2)
    }
}
